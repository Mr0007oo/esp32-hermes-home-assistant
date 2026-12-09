from dataclasses import replace
from datetime import datetime, timedelta, timezone

from app.capabilities import HERMES_CAPABILITIES, OPENAI_CAPABILITIES, build_manifest, system_prompt
from app.config import Settings
from app.state import RuntimeState


def settings(**overrides):
    base = Settings.from_env()
    return replace(base, **overrides)


def test_hermes_manifest_exposes_hermes_only_capabilities():
    config = settings(hermes_base_url="http://hermes", hermes_api_key="secret")
    manifest = build_manifest(config, RuntimeState())
    assert manifest["brain_mode"] == "hermes"
    assert manifest["allowed_capabilities"] == HERMES_CAPABILITIES
    assert "web page browsing" in manifest["allowed_capabilities"]


def test_openai_manifest_excludes_agent_browsing_capabilities():
    config = settings(openai_base_url="http://llm", openai_api_key="key", openai_model="model")
    manifest = build_manifest(config, RuntimeState())
    assert manifest["brain_mode"] == "openai_compatible"
    assert manifest["allowed_capabilities"] == OPENAI_CAPABILITIES
    assert "web page browsing" not in manifest["allowed_capabilities"]


def test_connection_heartbeat_expires_and_is_injected_into_prompt():
    state = RuntimeState()
    state.last_heartbeat = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
    config = settings(heartbeat_timeout=5)
    manifest = build_manifest(config, state)
    prompt = system_prompt(config, state)
    assert manifest["esp32"]["connected"] is False
    assert '"connected":false' in prompt
    assert manifest["creator_name"] == "Achin Sahu"
    assert "JARVIS" in prompt
    assert manifest["dashboard_title"] == "Smart Home Command Center"


def test_online_manifest_includes_i2s_hardware_and_real_offline_state():
    state = RuntimeState()
    state.last_heartbeat = datetime.now(timezone.utc).isoformat()
    online = build_manifest(settings(), state)
    assert online["esp32"]["hardware_state"] == "ONLINE"
    assert "I2S microphone" in online["esp32"]["active_hardware_tools"]
    assert "I2S speaker" in online["esp32"]["active_hardware_tools"]

    offline = build_manifest(settings(simulation=False), RuntimeState())
    assert offline["esp32"]["hardware_state"] == "OFFLINE"
    assert offline["esp32"]["simulated_hardware_tools"] == []
