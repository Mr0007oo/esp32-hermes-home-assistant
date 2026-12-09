import asyncio

import pytest

from app.approvals import ApprovalManager
from app.state import RuntimeState


def test_approval_times_out_without_running_sensitive_action():
    async def run():
        called = False

        async def action():
            nonlocal called
            called = True
            return {"ok": True}

        manager = ApprovalManager(RuntimeState(), timeout_seconds=0.01)
        approval = await manager.request(
            task_id="timeout-test",
            command="sensitive action",
            working_context="test",
            risk_level="high",
            on_approved=action,
        )
        await asyncio.sleep(0.03)
        assert await manager.list_pending() == []
        with pytest.raises(TimeoutError):
            await manager.resolve(approval["approval_id"], "approve", "admin")
        assert not called

    asyncio.run(run())
