import asyncio
import json

import httpx
import pytest

from app.activity import ActivityEventBus
from app.agent_zero import AgentZeroService
from app.state import RuntimeState


def run(coro):
    return asyncio.run(coro)


def service(monkeypatch, handler, timeout=30):
    original_client = httpx.AsyncClient

    def factory(*, timeout=None, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original_client(timeout=timeout, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    return AgentZeroService(
        "http://agent-zero",
        "secret",
        ActivityEventBus(),
        RuntimeState(),
        timeout_seconds=timeout,
    )


def test_agent_zero_uses_native_message_contract_and_preserves_sources(monkeypatch):
    observed = {}

    def handler(request):
        observed["path"] = request.url.path
        observed["key"] = request.headers["x-api-key"]
        observed["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "context_id": "ctx-1",
                "response": "Read [source](https://example.com/source).",
                "files": [{"name": "report.md", "path": "/a0/usr/work_dir/report.md"}],
            },
        )

    agent = service(monkeypatch, handler)
    task = run(agent.submit("Research this topic"))
    result = run(agent.wait(task.task_id))

    assert observed == {
        "path": "/api/api_message",
        "key": "secret",
        "payload": {
            "message": "Research this topic",
            "context_id": "",
            "lifetime_hours": 24,
        },
    }
    assert result.status == "completed"
    assert result.conversation_id == "ctx-1"
    assert result.source_urls == ["https://example.com/source"]
    assert result.artifacts[0]["name"] == "report.md"


def test_agent_zero_rejects_authentication(monkeypatch):
    def handler(_):
        return httpx.Response(401, json={"error": "unauthorized"})

    agent = service(monkeypatch, handler)
    result = run(agent.wait(run(agent.submit("hello")).task_id))
    assert result.status == "failed"
    assert result.error == "Agent Zero rejected authentication"


def test_agent_zero_health_separates_process_auth_and_provider(monkeypatch, tmp_path):
    def handler(request):
        if request.method == "GET" and request.url.path == "/api/health":
            return httpx.Response(200, json={"ok": True})
        if request.url.path == "/api/api_message":
            if request.headers.get("x-api-key") != "secret":
                return httpx.Response(401)
            return httpx.Response(400, text='{"error":"Message is required"}')
        return httpx.Response(404)

    agent = service(monkeypatch, handler)
    agent.provider_config_path = tmp_path / "provider.json"
    agent.provider_config_path.write_text(
        '{"provider":"other","litellm_provider":"openai","mode":"chat",'
        '"model":"test/model","api_base":"https://provider.example/v1"}'
    )
    status = run(agent.health())
    assert status["process_available"] is True
    assert status["authentication_valid"] is True
    assert status["provider_configured"] is True


def test_agent_zero_timeout_is_explicit(monkeypatch):
    def handler(_):
        raise httpx.ReadTimeout("slow", request=httpx.Request("POST", "http://agent-zero"))

    agent = service(monkeypatch, handler, timeout=1)
    result = run(agent.wait(run(agent.submit("hello")).task_id))
    assert result.status == "failed"
    assert result.error == "Agent Zero task timed out"


def test_agent_zero_rejects_model_not_configured(monkeypatch):
    def handler(_):
        return httpx.Response(
            200,
            json={"message": "Model not configured.", "model_not_configured": True, "context": "ctx-1"},
        )

    agent = service(monkeypatch, handler)
    result = run(agent.wait(run(agent.submit("hello")).task_id))
    assert result.status == "failed"
    assert result.error == "Agent Zero model is not configured"


def test_agent_zero_cancellation_is_reported(monkeypatch):
    async def never_returns(*args, **kwargs):
        await asyncio.sleep(10)

    monkeypatch.setattr(httpx.AsyncClient, "post", never_returns)
    agent = AgentZeroService(
        "http://agent-zero", "secret", ActivityEventBus(), RuntimeState()
    )
    task = run(agent.submit("hello"))
    result = run(agent.cancel(task.task_id))
    assert result.status == "cancelled"
