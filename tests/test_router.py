import asyncio
from dataclasses import replace
from unittest.mock import AsyncMock

from app.config import Settings
from app.router import BrainRouter
from app.state import RuntimeState
from app.tools import ToolHandlers


def test_router_selects_hermes_when_configured():
    config = replace(Settings.from_env(), hermes_base_url="http://hermes", hermes_api_key="key",
                     openai_base_url="http://llm", openai_api_key="key", openai_model="model")
    router = BrainRouter(config, RuntimeState(), ToolHandlers(config, RuntimeState()))
    router._hermes = AsyncMock(return_value={"brain_mode": "hermes"})
    router._openai = AsyncMock(return_value={"brain_mode": "openai_compatible"})
    response = asyncio.run(router.chat("hello"))
    assert response["brain_mode"] == "hermes"
    router._hermes.assert_awaited_once_with("hello")
    router._openai.assert_not_awaited()


def test_router_returns_explicit_simulation_without_llm_credentials():
    config = replace(Settings.from_env(), openai_base_url="", openai_api_key="", openai_model="",
                     hermes_base_url="", hermes_api_key="")
    router = BrainRouter(config, RuntimeState(), ToolHandlers(config, RuntimeState()))
    result = asyncio.run(router.chat("Who are you?"))
    assert result["brain_mode"] == "simulation"
    assert "Hermes Home Assistant" in result["reply"]


def test_simulation_identity_answers_use_live_capabilities():
    config = replace(Settings.from_env(), openai_base_url="", openai_api_key="", openai_model="",
                     hermes_base_url="", hermes_api_key="")
    state = RuntimeState()
    router = BrainRouter(config, state, ToolHandlers(config, state))
    creator = asyncio.run(router.chat("Who built you?"))["reply"]
    capabilities = asyncio.run(router.chat("What can you do?"))["reply"]
    assert "Achin Sahu" in creator
    assert "ultrasonic sensor" in capabilities
    assert "simulated ESP32 MCP hardware control" in capabilities


def test_router_handles_voice_change_commands_before_llm():
    state = RuntimeState()
    config = replace(Settings.from_env(), openai_base_url="", openai_api_key="", openai_model="",
                     hermes_base_url="", hermes_api_key="")
    router = BrainRouter(config, state, ToolHandlers(config, state))
    result = asyncio.run(router.chat("Switch TTS voice to Hindi male"))
    assert result["tts"] == {"language": "hi", "gender": "male"}
    assert state.tts_language == "hi"
    assert state.tts_gender == "male"
