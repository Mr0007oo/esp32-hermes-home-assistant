from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from .activity import ActivityEvent, ActivityEventBus
from .state import RuntimeState, utc_now


URL_PATTERN = re.compile(r"https?://[^\s<>\"]+")


class AgentZeroError(RuntimeError):
    """A safe, user-facing Agent Zero integration error."""


@dataclass
class AgentZeroTask:
    task_id: str
    conversation_id: str | None
    prompt: str
    status: str = "queued"
    result: str | None = None
    error: str | None = None
    source_urls: list[str] = field(default_factory=list)
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)
    completed_at: str | None = None
    native_lifecycle: bool = False
    cancellation_scope: str | None = None
    log_from: int = 0
    notifications_from: int = 0
    last_response: str | None = field(default=None, repr=False)
    started_monotonic: float = field(default_factory=time.monotonic, repr=False)

    def as_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "conversation_id": self.conversation_id,
            "prompt": self.prompt,
            "status": self.status,
            "result": self.result,
            "error": self.error,
            "source_urls": self.source_urls,
            "artifacts": self.artifacts,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "native_lifecycle": self.native_lifecycle,
            "cancellation_scope": self.cancellation_scope,
        }


class AgentZeroService:
    """Owns the complete boundary between the assistant and Agent Zero."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        activity_bus: ActivityEventBus,
        runtime: RuntimeState,
        timeout_seconds: float = 300,
        api_path: str = "/api/api_message",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.activity_bus = activity_bus
        self.runtime = runtime
        self.timeout_seconds = timeout_seconds
        self.api_path = "/" + api_path.strip("/")
        self.provider_config_path = Path(
            "/a0/usr/.mission12-provider.json"
        )
        self.auth_env_path = Path("/a0/usr/.env")
        self.tasks: dict[str, AgentZeroTask] = {}
        self._running: dict[str, asyncio.Task[None]] = {}

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.api_key)

    def _headers(self) -> dict[str, str]:
        return {"X-API-KEY": self.api_key}

    def _read_auth_credentials(self) -> tuple[str, str] | None:
        try:
            values = {}
            for raw_line in self.auth_env_path.read_text(encoding="utf-8").splitlines():
                if "=" not in raw_line or raw_line.lstrip().startswith("#"):
                    continue
                name, value = raw_line.split("=", 1)
                values[name.strip()] = value.strip().strip('"').strip("'")
        except OSError:
            return None
        login = values.get("AUTH_LOGIN", "")
        password = values.get("AUTH_PASSWORD", "")
        return (login, password) if login and password else None

    async def _native_post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        credentials = self._read_auth_credentials()
        if credentials is None:
            raise AgentZeroError("Agent Zero native lifecycle credentials are unavailable")
        login, password = credentials
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            follow_redirects=False,
        ) as client:
            await client.get(f"{self.base_url}/login")
            login_response = await client.post(
                f"{self.base_url}/login",
                data={"username": login, "password": password, "next": "/"},
            )
            if login_response.status_code not in {301, 302, 303}:
                raise AgentZeroError("Agent Zero native lifecycle authentication failed")
            csrf_response = await client.get(f"{self.base_url}/api/csrf_token")
            if csrf_response.status_code in {401, 403, 302}:
                raise AgentZeroError("Agent Zero native lifecycle authentication failed")
            csrf_response.raise_for_status()
            csrf_data = csrf_response.json()
            csrf_token = csrf_data.get("token") if isinstance(csrf_data, dict) else None
            if not isinstance(csrf_token, str) or not csrf_token:
                raise AgentZeroError("Agent Zero did not provide a CSRF token")
            response = await client.post(
                f"{self.base_url}{path}",
                headers={"X-CSRF-Token": csrf_token},
                json=payload,
            )
            if response.status_code in {401, 403, 302}:
                raise AgentZeroError("Agent Zero rejected native lifecycle authentication")
            if response.status_code == 404:
                raise AgentZeroError("Agent Zero context or lifecycle endpoint was not found")
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, dict):
            raise AgentZeroError("Agent Zero returned a malformed lifecycle response")
        return data

    async def health(self) -> dict[str, Any]:
        if not self.base_url:
            return {
                "configured": False,
                "process_available": False,
                "authentication_valid": False,
                "provider_configured": False,
            }
        if not self.api_key:
            return {
                "configured": False,
                "process_available": False,
                "authentication_valid": False,
                "provider_configured": False,
                "error": "Agent Zero authentication is not configured",
            }
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                health = await client.get(f"{self.base_url}/api/health")
                health.raise_for_status()
                auth = await client.post(
                    f"{self.base_url}/api/api_message",
                    headers=self._headers(),
                    json={"message": ""},
                )
                if auth.status_code in {401, 403}:
                    return {
                        "configured": True,
                        "process_available": True,
                        "authentication_valid": False,
                        "provider_configured": False,
                        "error": "Agent Zero authentication failed",
                    }
                auth_body = auth.text
            authentication_valid = (
                auth.status_code == 400 and "Message is required" in auth_body
            )
            provider_configured = self._provider_configured()
            return {
                "configured": True,
                "process_available": True,
                "authentication_valid": authentication_valid,
                "provider_configured": provider_configured,
            }
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "configured": bool(self.api_key),
                "process_available": False,
                "authentication_valid": False,
                "provider_configured": False,
                "error": str(exc),
            }

    def _provider_configured(self) -> bool:
        try:
            config = json.loads(self.provider_config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        base_url = config.get("api_base", "") if isinstance(config, dict) else ""
        parsed = urlparse(base_url)
        return bool(
            isinstance(config, dict)
            and config.get("provider") == "other"
            and config.get("litellm_provider") == "openai"
            and config.get("mode") == "chat"
            and isinstance(config.get("model"), str)
            and config["model"].strip()
            and parsed.scheme in {"http", "https"}
            and parsed.netloc
        )

    async def submit(
        self, prompt: str, conversation_id: str | None = None
    ) -> AgentZeroTask:
        if not self.base_url:
            raise AgentZeroError("Agent Zero is not configured")
        if not self.api_key:
            raise AgentZeroError("Agent Zero authentication is not configured")
        task = AgentZeroTask(
            task_id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            prompt=prompt,
        )
        self.tasks[task.task_id] = task
        runner = asyncio.create_task(self._run(task))
        self._running[task.task_id] = runner
        return task

    async def wait(self, task_id: str) -> AgentZeroTask:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(task_id)
        runner = self._running.get(task_id)
        if runner is not None:
            await runner
        return task

    async def cancel(self, task_id: str) -> AgentZeroTask:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(task_id)
        runner = self._running.get(task_id)
        if runner is not None and not runner.done():
            runner.cancel()
            try:
                await runner
            except asyncio.CancelledError:
                pass
        if task.status not in {"completed", "failed"}:
            task.status = "cancelled"
            task.completed_at = utc_now()
            await self._emit(task, "task_cancelled", "Agent Zero task cancelled", False)
        return task

    async def _run(self, task: AgentZeroTask) -> None:
        task.status = "running"
        await self._emit(task, "task_started", "Agent Zero task started")
        if self.api_path == "/api/message":
            payload = {
                "text": task.prompt,
                "context": task.conversation_id or "",
                "message_id": task.task_id,
            }
        else:
            payload = {
                "message": task.prompt,
                "context_id": task.conversation_id or "",
                "lifetime_hours": 24,
            }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(
                    f"{self.base_url}{self.api_path}",
                    headers=self._headers(),
                    json=payload,
                )
                if response.status_code in {401, 403}:
                    raise AgentZeroError("Agent Zero rejected authentication")
                if response.status_code == 400:
                    raise AgentZeroError("Agent Zero rejected the task request")
                response.raise_for_status()
                data = response.json()
            if not isinstance(data, dict):
                raise AgentZeroError("Agent Zero returned a malformed response")
            task.conversation_id = (
                _string_or_none(data.get("context_id"))
                or _string_or_none(data.get("context"))
                or task.conversation_id
            )
            if data.get("model_not_configured") is True:
                raise AgentZeroError("Agent Zero model is not configured")
            task.result = _result_text(data)
            task.source_urls = _urls(task.result)
            task.artifacts = _artifacts(data)
            task.status = "completed"
            task.completed_at = utc_now()
            await self._emit(task, "task_completed", "Agent Zero task completed", True)
        except asyncio.CancelledError:
            raise
        except (httpx.TimeoutException, TimeoutError) as exc:
            task.status = "failed"
            task.error = "Agent Zero task timed out"
            task.completed_at = utc_now()
            await self._emit(task, "task_failed", task.error, False, {"error": str(exc)})
        except (httpx.HTTPError, ValueError, AgentZeroError) as exc:
            task.status = "failed"
            task.error = str(exc)
            task.completed_at = utc_now()
            await self._emit(task, "task_failed", task.error, False)
        finally:
            self._running.pop(task.task_id, None)

    async def _emit(
        self,
        task: AgentZeroTask,
        event_type: str,
        status_text: str,
        success: bool | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        await self.activity_bus.emit(ActivityEvent(
            event_type=event_type,
            task_id=task.task_id,
            conversation_id=task.conversation_id or "",
            status_text=status_text,
            timestamp=utc_now(),
            success=success,
            metadata=metadata,
        ))
        self.runtime.active_task = task.as_dict()
        await self.runtime.publish({
            "type": "agent_zero_task",
            "task": task.as_dict(),
            "timestamp": utc_now(),
        })


def _string_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _result_text(data: dict[str, Any]) -> str:
    for key in ("message", "response", "result", "reply"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value
    raise AgentZeroError("Agent Zero returned no task result")


def _urls(text: str | None) -> list[str]:
    return sorted({url.rstrip(").,;!?]") for url in URL_PATTERN.findall(text or "")})


def _artifacts(data: dict[str, Any]) -> list[dict[str, Any]]:
    artifacts = data.get("artifacts", data.get("files", []))
    if not isinstance(artifacts, list):
        return []
    safe: list[dict[str, Any]] = []
    for item in artifacts:
        if not isinstance(item, dict):
            continue
        reference = {
            key: item[key]
            for key in ("id", "name", "type", "url", "download_url")
            if isinstance(item.get(key), (str, int, float))
        }
        if reference:
            safe.append(reference)
    return safe
