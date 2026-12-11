import asyncio
from dataclasses import replace
from unittest.mock import AsyncMock

from app.config import Settings
from app.home_assistant import HomeAssistantService
from app.router import BrainRouter
from app.state import RuntimeState
from app.tools import ToolHandlers
from app.activity import ActivityEventBus


def test_natural_language_home_assistant_request_uses_home_assistant(monkeypatch):
    settings = replace(
        Settings.from_env(),
        home_assistant_base_url="http://home-assistant",
        home_assistant_token="token",
    )
    state = RuntimeState()
    ha = HomeAssistantService(
        settings.home_assistant_base_url,
        settings.home_assistant_token,
        ActivityEventBus(),
        state,
    )
    ha.handle_command = AsyncMock(return_value={
        "reply": "Bedroom Light is now on.",
        "entity": {"entity_id": "light.bedroom", "state": "on"},
    })
    router = BrainRouter(settings, state, ToolHandlers(settings, state), home_assistant=ha)
    result = asyncio.run(router.chat("Turn on the bedroom light"))
    assert result["brain_mode"] == "home_assistant"
    assert result["reply"] == "Bedroom Light is now on."
    ha.handle_command.assert_awaited_once_with("Turn on the bedroom light")
