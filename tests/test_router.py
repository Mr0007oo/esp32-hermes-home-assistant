import asyncio
from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.agent_zero import AgentZeroTask
from app.config import Settings
from app.home_assistant import HomeAssistantService
from app.router import BrainRouter
from app.state import RuntimeState
from app.tools import ToolHandlers


def test_router_keeps_simple_conversation_lightweight():
    config = replace(Settings.from_env(), assistant_name="Assistant")
    router = BrainRouter(config, RuntimeState(), ToolHandlers(config, RuntimeState()))
    result = asyncio.run(router.chat("Who are you?"))
    assert result["brain_mode"] == "simulation"
    assert "Assistant" in result["reply"]


def test_router_routes_agentic_requests_to_agent_zero():
    config = Settings.from_env()
    agent_zero = AsyncMock()
    agent_zero.configured = True
    agent_zero.submit.return_value = AgentZeroTask("task-1", None, "research this")
    agent_zero.wait.return_value = AgentZeroTask(
        "task-1", None, "research this", status="completed", result="done"
    )
    router = BrainRouter(config, RuntimeState(), ToolHandlers(config, RuntimeState()), agent_zero)
    result = asyncio.run(router.chat("research this"))
    assert result["brain_mode"] == "agent_zero"
    agent_zero.submit.assert_awaited_once_with("research this")
    agent_zero.wait.assert_awaited_once_with("task-1")


def test_router_reports_agent_zero_unavailable():
    router = BrainRouter(
        Settings.from_env(), RuntimeState(), ToolHandlers(Settings.from_env(), RuntimeState())
    )
    with pytest.raises(HTTPException, match="Agent Zero"):
        asyncio.run(router.chat("research this"))


def test_router_handles_voice_change_before_agent_zero():
    state = RuntimeState()
    config = Settings.from_env()
    router = BrainRouter(config, state, ToolHandlers(config, state))
    result = asyncio.run(router.chat("Switch TTS voice to Hindi male"))
    assert result["tts"] == {"language": "hi", "gender": "male"}


def test_home_assistant_requests_are_not_sent_to_agent_zero():
    config = Settings.from_env()
    home_assistant = AsyncMock(spec=HomeAssistantService)
    home_assistant.configured = True
    home_assistant.handle_command.return_value = {
        "reply": "The light is on.",
        "entity_id": "light.bedroom",
    }
    agent_zero = AsyncMock()
    agent_zero.configured = True
    router = BrainRouter(
        config, RuntimeState(), ToolHandlers(config, RuntimeState()), agent_zero, home_assistant
    )
    result = asyncio.run(router.chat("is the bedroom light on"))
    assert result["brain_mode"] == "home_assistant"
    agent_zero.submit.assert_not_awaited()
