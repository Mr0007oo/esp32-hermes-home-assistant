import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable

import httpx

from .state import RuntimeState, utc_now

logger = logging.getLogger(__name__)
ResolutionNotifier = Callable[[dict[str, Any]], Awaitable[None]]
ApprovedAction = Callable[[], Awaitable[dict[str, Any]]]


class ApprovalExecutionError(RuntimeError):
    pass


class ApprovalManager:
    def __init__(
        self, state: RuntimeState, timeout_seconds: int, notifier: ResolutionNotifier | None = None
    ):
        self.state = state
        self.timeout_seconds = timeout_seconds
        self.notifier = notifier
        self.lock = asyncio.Lock()
        self.pending_approvals: dict[str, dict[str, Any]] = {}
        self._wakeups: dict[str, asyncio.Event] = {}
        self._actions: dict[str, ApprovedAction] = {}

    async def request(
        self,
        task_id: str,
        command: str,
        working_context: str,
        risk_level: str,
        on_approved: ApprovedAction | None = None,
    ) -> dict[str, Any]:
        approval_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        item = {
            "approval_id": approval_id,
            "task_id": task_id,
            "command": command,
            "working_context": working_context,
            "risk_level": risk_level,
            "status": "pending",
            "decision": None,
            "created_at": now.isoformat(),
            "expires_at": (now + timedelta(seconds=self.timeout_seconds)).isoformat(),
        }
        async with self.lock:
            self.pending_approvals[approval_id] = item
            wakeup = asyncio.Event()
            self._wakeups[approval_id] = wakeup
            if on_approved:
                self._actions[approval_id] = on_approved
        await self.state.publish({"type": "approval_requested", "approval": item})
        asyncio.create_task(self._expire_after(approval_id, wakeup))
        return item.copy()

    async def list_pending(self) -> list[dict[str, Any]]:
        async with self.lock:
            return [
                item.copy()
                for item in self.pending_approvals.values()
                if item["status"] == "pending"
            ]

    async def resolve(self, approval_id: str, decision: str, resolved_by: str) -> dict[str, Any]:
        if decision not in {"approve", "reject"}:
            raise ValueError("decision must be 'approve' or 'reject'")
        async with self.lock:
            item = self.pending_approvals.get(approval_id)
            if item is None:
                raise KeyError(approval_id)
            if item["status"] != "pending":
                if item["status"] == "timed_out":
                    raise TimeoutError("Approval has expired")
                raise RuntimeError(f"Approval is already {item['status']}")
            if datetime.fromisoformat(item["expires_at"]) <= datetime.now(timezone.utc):
                item["status"] = "timed_out"
                item["decision"] = "timed_out"
                item["resolved_at"] = utc_now()
                wakeup = self._wakeups.get(approval_id)
            else:
                item["status"] = "approved" if decision == "approve" else "rejected"
                item["decision"] = decision
                item["resolved_by"] = resolved_by
                item["resolved_at"] = utc_now()
                wakeup = self._wakeups.get(approval_id)
            result = item.copy()
            action = self._actions.pop(approval_id, None)
            self._wakeups.pop(approval_id, None)
            if result["status"] != "approved":
                action = None
            if result["status"] == "timed_out":
                self._actions.pop(approval_id, None)
            if wakeup:
                wakeup.set()
        await self.state.publish({"type": "approval_resolved", "approval": result})
        if result["status"] == "timed_out":
            await self._notify(result, background=False)
            raise TimeoutError("Approval has expired")
        execution_error = None
        if action:
            try:
                result["execution_result"] = await action()
                result["execution_status"] = "completed"
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                result["execution_status"] = "failed"
                result["execution_error"] = str(exc)
                execution_error = exc
            async with self.lock:
                self.pending_approvals[approval_id].update(result)
            await self.state.publish({
                "type": "approval_action_failed" if execution_error else "approval_action_completed",
                "approval": result,
            })
        await self._notify(result, background=False)
        if execution_error:
            raise ApprovalExecutionError(str(execution_error)) from execution_error
        return result

    async def _expire_after(self, approval_id: str, wakeup: asyncio.Event) -> None:
        try:
            await asyncio.wait_for(wakeup.wait(), timeout=self.timeout_seconds)
            return
        except asyncio.TimeoutError:
            pass
        async with self.lock:
            item = self.pending_approvals.get(approval_id)
            if item is None or item["status"] != "pending":
                return
            item["status"] = "timed_out"
            item["decision"] = "timed_out"
            item["resolved_at"] = utc_now()
            self._actions.pop(approval_id, None)
            self._wakeups.pop(approval_id, None)
            result = item.copy()
        await self.state.publish({"type": "approval_resolved", "approval": result})
        await self._notify(result, background=True)

    async def _notify(self, item: dict[str, Any], background: bool) -> None:
        if not self.notifier:
            return
        try:
            await self.notifier(item)
        except httpx.HTTPError as exc:
            if not background:
                raise
            logger.error("Hermes approval notification failed for %s: %s", item["approval_id"], exc)
