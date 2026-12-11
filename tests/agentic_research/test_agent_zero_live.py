import os

import httpx
import pytest

from app.activity import ActivityEventBus
from app.agent_zero import AgentZeroService
from app.state import RuntimeState


@pytest.mark.skipif(
    not os.getenv("AGENT_ZERO_BASE_URL") or not os.getenv("AGENT_ZERO_API_KEY"),
    reason="Set AGENT_ZERO_BASE_URL and AGENT_ZERO_API_KEY for live Agent Zero verification",
)
def test_live_agent_zero_message_and_health():
    async def verify():
        service = AgentZeroService(
            os.environ["AGENT_ZERO_BASE_URL"],
            os.environ["AGENT_ZERO_API_KEY"],
            ActivityEventBus(),
            RuntimeState(),
        )
        health = await service.health()
        assert health["available"] is True
        task = await service.submit(
            "Search the web for the official Agent Zero GitHub repository and include its URL."
        )
        result = await service.wait(task.task_id)
        assert result.status == "completed", result.error
        assert result.conversation_id
        assert result.result
        assert result.source_urls

    import asyncio

    asyncio.run(verify())
