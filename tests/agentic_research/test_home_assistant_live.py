import asyncio
import os

import pytest

from app.activity import ActivityEventBus
from app.home_assistant import HomeAssistantService
from app.state import RuntimeState


@pytest.mark.skipif(
    not os.getenv("HOME_ASSISTANT_BASE_URL") or not os.getenv("HOME_ASSISTANT_TOKEN"),
    reason="Set HOME_ASSISTANT_BASE_URL and HOME_ASSISTANT_TOKEN for live verification",
)
def test_live_home_assistant_discovery_and_health():
    async def verify():
        service = HomeAssistantService(
            os.environ["HOME_ASSISTANT_BASE_URL"],
            os.environ["HOME_ASSISTANT_TOKEN"],
            ActivityEventBus(),
            RuntimeState(),
        )
        health = await service.health()
        assert health["available"] is True
        entities = await service.list_entities()
        assert isinstance(entities, list)
        assert all(entity["entity_id"] for entity in entities)

    asyncio.run(verify())
