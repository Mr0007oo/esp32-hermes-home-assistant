import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app, runtime, settings
from app import main as main_module
from app.capabilities import build_manifest, system_prompt
from dataclasses import replace


@pytest.fixture
def admin_client():
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            json={"username": settings.admin_username, "password": settings.admin_password},
        )
        assert response.status_code == 200
        yield client


def test_capabilities_chat_and_mcp_tool_rest_api(admin_client):
    runtime.last_heartbeat = None
    runtime.device_status.clear()
    capabilities = admin_client.get("/api/capabilities").json()
    assert capabilities["creator_name"] == "Achin Sahu"
    assert capabilities["esp32"]["connected"] is False
    assert capabilities["esp32"]["hardware_state"] == "OFFLINE / SIMULATION MODE"
    assert admin_client.post("/api/chat", json={"message": "Who are you?"}).json()["brain_mode"] == "simulation"
    result = admin_client.post("/api/tools/set_led", json={"arguments": {"on": True}})
    assert result.status_code == 200
    assert result.json()["status"] == "pending_approval"
    approval_id = result.json()["approval_id"]
    assert admin_client.get("/api/approvals/pending").json()["approvals"][0]["command"] == "set_led(on=true, brightness=255)"
    resolved = admin_client.post(
        f"/api/approvals/{approval_id}/resolve", json={"decision": "approve"}
    )
    assert resolved.status_code == 200
    assert resolved.json()["approval"]["execution_status"] == "completed"
    assert runtime.device_status["led_on"] is True


def test_invalid_tool_input_is_reported(admin_client):
    response = admin_client.post(
        "/api/tools/set_tts_language", json={"arguments": {"language": "en-US", "gender": "other"}}
    )
    assert response.status_code == 422


def test_stt_proxy_rejects_oversized_and_empty_audio(admin_client, monkeypatch):
    monkeypatch.setattr(main_module, "MAX_STT_AUDIO_BYTES", 4)

    oversized = admin_client.post(
        "/api/audio/stt/raw",
        content=b"12345",
        headers={"Content-Type": "audio/wav"},
    )
    empty = admin_client.post(
        "/api/audio/stt/raw",
        content=b"",
        headers={"Content-Type": "audio/wav"},
    )

    assert oversized.status_code == 413
    assert empty.status_code == 400


def test_hermes_task_update_includes_timestamp_for_live_clients(admin_client):
    response = admin_client.post(
        "/api/hermes/task",
        json={"task": {"current_task": "Research", "current_step": "Searching"}, "timestamp": "2026-01-02T03:04:05Z"},
    )
    assert response.status_code == 200
    active = admin_client.get("/api/hermes/task").json()["task"]
    assert active["current_task"] == "Research"
    assert active["current_step"] == "Searching"
    assert active["timestamp"] == "2026-01-02T03:04:05Z"


def test_device_registry_and_reattach_endpoint_cover_all_pca_channels(admin_client):
    result = admin_client.get("/api/devices")
    assert result.status_code == 200
    devices = result.json()["devices"]
    servos = [device for device in devices if device.get("channel") is not None]
    assert len(servos) == 16
    assert [device["channel"] for device in servos] == list(range(16))
    assert all(
        device["pin_display"] == f"CH{device['channel']} / I2C GPIO 21/22"
        for device in servos
    )

    reattached = admin_client.post("/api/devices/reattach")
    assert reattached.status_code == 200
    assert reattached.json()["simulation"] is True
    assert reattached.json()["ultrasonic_present"] is False
    assert reattached.json()["pca9685_present"] is False


def test_pca9685_channel_can_be_renamed_by_device_registration(admin_client):
    response = admin_client.post(
        "/api/devices",
        json={"name": "Entry Door", "type": "door_servo", "channel": 0},
    )
    assert response.status_code == 200
    servos = [device for device in response.json()["devices"] if device.get("channel") == 0]
    assert len(servos) == 1
    assert servos[0]["name"] == "Entry Door"
    assert servos[0]["pin_display"] == "CH0 / I2C GPIO 21/22"


def test_dashboard_presence_gates_speaking_state(admin_client):
    presence = admin_client.post(
        "/api/dashboard/presence",
        json={"dashboard_id": "test-dashboard", "visible": True},
    )
    assert presence.status_code == 200
    speaking = admin_client.post(
        "/api/dashboard/speaking",
        json={
            "dashboard_id": "test-dashboard",
            "is_speaking": True,
            "energy": 0.7,
            "language": "ja",
            "voice_gender": "male",
        },
    )
    assert speaking.status_code == 200
    assert speaking.json()["is_speaking"] is True
    hidden = admin_client.post(
        "/api/dashboard/presence",
        json={"dashboard_id": "test-dashboard", "visible": False},
    )
    assert hidden.json()["speaking"]["is_speaking"] is False


def test_secrets_are_not_exposed_in_capabilities_or_status(admin_client):
    responses = [
        admin_client.get("/api/capabilities"),
        admin_client.get("/api/status"),
    ]
    serialized = "\n".join(response.text for response in responses)
    for secret in (
        settings.admin_password,
        settings.admin_session_secret,
        settings.esp32_api_key,
        settings.mcp_client_api_key,
    ):
        assert secret not in serialized


def test_login_and_sensitive_routes_require_authentication():
    client = TestClient(app)
    assert client.get("/api/status").status_code == 401
    assert client.post("/api/chat", json={"message": "hello"}).status_code == 401
    assert client.post(
        "/api/auth/login", json={"username": settings.admin_username, "password": "wrong"}
    ).status_code == 401
    assert client.post(
        "/api/auth/login",
        json={"username": settings.admin_username, "password": settings.admin_password},
    ).status_code == 200
    assert client.get("/api/auth/me").json()["authenticated"] is True
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").json()["authenticated"] is False


def test_cors_uses_only_configured_exact_origins():
    client = TestClient(app)
    allowed = client.options(
        "/api/status",
        headers={
            "Origin": "http://localhost:8000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:8000"
    rejected = client.options(
        "/api/status",
        headers={
            "Origin": "https://unconfigured.github.io",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in rejected.headers


def test_tts_preserves_curated_voice_fallback_headers(admin_client, monkeypatch):
    class FakeResponse:
        content = b"wav-data"
        headers = {
            "content-type": "audio/wav",
            "X-Voice-Id": "af_heart",
            "X-Voice-Fallback": "true",
        }

        def raise_for_status(self):
            return None

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr("app.main.httpx.AsyncClient", FakeAsyncClient)
    response = admin_client.post(
        "/api/audio/tts",
        json={"message": "Hello"},
        headers={"Origin": "http://localhost:8000"},
    )

    assert response.status_code == 200
    assert response.headers["x-voice-id"] == "af_heart"
    assert response.headers["x-voice-fallback"] == "true"
    assert "x-voice-id" in response.headers["access-control-expose-headers"].lower()


def test_websocket_events_require_admin_session_and_broadcast_task_updates(admin_client):
    with pytest.raises(WebSocketDisconnect) as disconnect:
        with TestClient(app).websocket_connect(
            "/ws/events", headers={"Origin": "http://localhost:8000"}
        ):
            pass
    assert disconnect.value.code == 4401
    with admin_client.websocket_connect(
        "/ws/events", headers={"Origin": "http://localhost:8000"}
    ) as websocket:
        assert websocket.receive_json()["type"] == "snapshot"
        response = admin_client.post(
            "/api/hermes/task",
            json={"task": {"current_task": "Approved task", "current_step": "Waiting"}},
        )
        assert response.status_code == 200
        event = websocket.receive_json()
        assert event["type"] == "hermes_task"
        assert event["task"]["current_task"] == "Approved task"


def test_esp32_heartbeat_rejects_missing_or_invalid_api_key():
    client = TestClient(app)
    payload = {"status": {"wifi_connected": True}}
    assert client.post("/api/device/heartbeat", json=payload).status_code == 401
    assert client.post(
        "/api/device/heartbeat", json=payload, headers={"X-ESP32-Key": "invalid"}
    ).status_code == 401
    response = client.post(
        "/api/device/heartbeat",
        json=payload,
        headers={"X-ESP32-Key": settings.esp32_api_key, "X-Device-ID": "test-device"},
    )
    assert response.status_code == 200
    assert runtime.device_status["wifi_connected"] is True


def test_approval_request_and_resolution_accept_only_admin_or_esp32_for_review():
    client = TestClient(app)
    requested = client.post(
        "/api/approvals/request",
        headers={"X-MCP-Client-Key": settings.mcp_client_api_key},
        json={
            "task_id": "task-42",
            "command": "run diagnostic",
            "working_context": "Device diagnostic task",
            "risk_level": "high",
        },
    )
    assert requested.status_code == 202
    approval_id = requested.json()["approval"]["approval_id"]
    assert client.get(
        "/api/approvals/pending",
        headers={"X-MCP-Client-Key": settings.mcp_client_api_key},
    ).status_code == 401
    device_headers = {"X-ESP32-Key": settings.esp32_api_key}
    pending = client.get("/api/approvals/pending", headers=device_headers)
    assert pending.status_code == 200
    approval = next(item for item in pending.json()["approvals"] if item["approval_id"] == approval_id)
    assert approval["command"] == "run diagnostic"
    assert approval["working_context"] == "Device diagnostic task"
    decision = client.post(
        f"/api/approvals/{approval_id}/resolve",
        headers=device_headers,
        json={"decision": "reject"},
    )
    assert decision.status_code == 200
    assert decision.json()["approval"]["decision"] == "reject"


def test_hermes_bearer_key_can_create_approval(monkeypatch):
    hermes_settings = replace(
        settings,
        hermes_base_url="https://hermes.example",
        hermes_api_key="test-hermes-agent-key",
    )
    monkeypatch.setattr("app.main.settings", hermes_settings)
    response = TestClient(app).post(
        "/api/approvals/request",
        headers={"Authorization": "Bearer test-hermes-agent-key"},
        json={
            "task_id": "hermes-task",
            "command": "sensitive operation",
            "working_context": "Hermes approval hook",
            "risk_level": "critical",
        },
    )
    assert response.status_code == 202


def test_capability_system_prompt_spells_out_openai_limits():
    runtime.last_heartbeat = None
    openai_settings = replace(
        settings,
        openai_base_url="https://example.invalid/v1",
        openai_api_key="test-key",
        openai_model="test-model",
    )
    manifest = build_manifest(openai_settings, runtime)
    prompt = system_prompt(openai_settings, runtime)
    assert manifest["brain_mode"] == "openai_compatible"
    assert "web browsing" in manifest["inactive_capabilities"]
    assert "computer-use agent tasks" in manifest["inactive_capabilities"]
    assert "OFFLINE / SIMULATION MODE" in prompt
