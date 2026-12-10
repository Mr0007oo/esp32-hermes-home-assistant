import asyncio
import json
from dataclasses import replace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException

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


def openai_router():
    config = replace(
        Settings.from_env(),
        assistant_name="Configured Hermes",
        openai_base_url="https://provider.test/v1/",
        openai_api_key="short-token",
        openai_model="test-model",
        hermes_base_url="",
        hermes_api_key="",
    )
    state = RuntimeState()
    tools = ToolHandlers(config, state)
    return BrainRouter(config, state, tools), tools


def mock_provider(monkeypatch, handler):
    original_client = httpx.AsyncClient
    timeouts = []

    def client_factory(*, timeout=None, **kwargs):
        timeouts.append(timeout)
        return original_client(
            transport=httpx.MockTransport(handler), timeout=timeout, **kwargs
        )

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)
    return timeouts


def test_openai_text_request_uses_normalized_base_and_configured_identity(monkeypatch):
    observed = {}

    def provider(request):
        observed["url"] = str(request.url)
        observed["authorization"] = request.headers["authorization"]
        observed["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "Hello."}}]},
        )

    timeouts = mock_provider(monkeypatch, provider)
    router, _ = openai_router()
    result = asyncio.run(router.chat("Who are you?"))

    assert result == {"reply": "Hello.", "brain_mode": "openai_compatible"}
    assert observed["url"] == "https://provider.test/v1/chat/completions"
    assert observed["authorization"] == "Bearer short-token"
    assert observed["payload"]["model"] == "test-model"
    assert observed["payload"]["messages"][0]["role"] == "system"
    assert "Configured Hermes" in observed["payload"]["messages"][0]["content"]
    assert observed["payload"]["messages"][1] == {
        "role": "user",
        "content": "Who are you?",
    }
    assert timeouts == [60]


def test_openai_multiple_tool_calls_continue_with_results(monkeypatch):
    observed_requests = []

    def provider(request):
        payload = json.loads(request.content)
        observed_requests.append(payload)
        if len(observed_requests) == 1:
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call-distance",
                                        "type": "function",
                                        "function": {
                                            "name": "read_ultrasonic",
                                            "arguments": "{}",
                                        },
                                    },
                                    {
                                        "id": "call-status",
                                        "type": "function",
                                        "function": {
                                            "name": "get_status",
                                            "arguments": "{}",
                                        },
                                    },
                                ],
                            }
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "Distance is 42 cm."}}]},
        )

    mock_provider(monkeypatch, provider)
    router, tools = openai_router()
    tools.call = AsyncMock(side_effect=[
        {"distance_cm": 42, "simulated": True},
        {"online": False, "simulated": True},
    ])
    result = asyncio.run(router.chat("Check distance and status"))

    assert result["reply"] == "Distance is 42 cm."
    tools.call.assert_has_awaits(
        [
            (( "read_ultrasonic", {}),),
            (( "get_status", {}),),
        ]
    )
    messages = observed_requests[1]["messages"]
    assert [message["role"] for message in messages] == [
        "system",
        "user",
        "assistant",
        "tool",
        "tool",
    ]
    assert [message["tool_call_id"] for message in messages[-2:]] == [
        "call-distance",
        "call-status",
    ]
    assert json.loads(messages[-2]["content"])["simulated"] is True
    assert json.loads(messages[-1]["content"])["online"] is False


def test_openai_rejects_invalid_tool_arguments_without_invoking_a_tool(monkeypatch):
    def provider(request):
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": "call-invalid",
                                    "function": {
                                        "name": "read_ultrasonic",
                                        "arguments": "{not-json",
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
        )

    mock_provider(monkeypatch, provider)
    router, tools = openai_router()
    tools.call = AsyncMock()

    with pytest.raises(HTTPException) as error:
        asyncio.run(router.chat("Check distance"))

    assert error.value.status_code == 502
    assert "invalid JSON arguments" in error.value.detail
    tools.call.assert_not_awaited()


@pytest.mark.parametrize("status_code", [401, 429])
def test_openai_provider_authentication_and_rate_limit_errors(monkeypatch, status_code):
    mock_provider(
        monkeypatch,
        lambda request: httpx.Response(status_code, json={"error": {"message": "provider error"}}),
    )
    router, _ = openai_router()

    with pytest.raises(HTTPException) as error:
        asyncio.run(router.chat("hello"))

    assert error.value.status_code == 502
    assert "OpenAI-compatible request failed" in error.value.detail


def test_openai_provider_timeout_is_reported(monkeypatch):
    def provider(request):
        raise httpx.ReadTimeout("provider timed out", request=request)

    mock_provider(monkeypatch, provider)
    router, _ = openai_router()

    with pytest.raises(HTTPException) as error:
        asyncio.run(router.chat("hello"))

    assert error.value.status_code == 502
    assert "provider timed out" in error.value.detail


@pytest.mark.parametrize(
    ("response", "expected_detail"),
    [
        (httpx.Response(200, json={"choices": []}), "no chat choices"),
        (
            httpx.Response(200, json={"choices": [{"message": {"content": ""}}]}),
            "empty assistant response",
        ),
        (
            httpx.Response(200, content=b"not-json"),
            "invalid JSON",
        ),
    ],
)
def test_openai_malformed_and_empty_provider_responses(monkeypatch, response, expected_detail):
    mock_provider(monkeypatch, lambda request: response)
    router, _ = openai_router()

    with pytest.raises(HTTPException) as error:
        asyncio.run(router.chat("hello"))

    assert error.value.status_code == 502
    assert expected_detail in error.value.detail
