import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("deployment_preflight", ROOT / "server/docker/preflight.py")
preflight = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(preflight)


def valid_values():
    return {
        "ADMIN_USERNAME": "admin",
        "ADMIN_PASSWORD": "a" * 20,
        "ADMIN_SESSION_SECRET": "b" * 32,
        "ESP32_API_KEY": "c" * 32,
        "MCP_CLIENT_API_KEY": "d" * 32,
        "AGENT_ZERO_BASE_URL": "http://agent-zero:80",
        "AGENT_ZERO_API_KEY": "e" * 20,
        "AGENT_ZERO_AUTH_LOGIN": "agent-zero-admin",
        "AGENT_ZERO_AUTH_PASSWORD": "p" * 20,
        "AGENT_ZERO_OTHER_BASE_URL": "https://provider.example/v1",
        "AGENT_ZERO_OTHER_MODEL": "provider/model",
        "AGENT_ZERO_OTHER_API_KEY": "q" * 20,
        "HOME_ASSISTANT_BASE_URL": "http://home-assistant:8123",
        "HOME_ASSISTANT_TOKEN": "f" * 20,
        "ASSISTANT_API_BASE_URL": "http://127.0.0.1:8000",
        "SEARXNG_BASE_URL": "http://searxng:8080",
        "SEARXNG_SECRET": "s" * 32,
    }


def test_valid_configuration_has_no_errors():
    assert preflight.validate(valid_values(), True) == []


def test_placeholder_and_missing_values_are_reported_without_values():
    values = valid_values()
    values["ADMIN_PASSWORD"] = "replace-with-unique-admin-password"
    values["HOME_ASSISTANT_TOKEN"] = ""
    errors = preflight.validate(values, True)
    assert "ADMIN_PASSWORD: placeholder value" in errors
    assert "HOME_ASSISTANT_TOKEN: missing" in errors
    assert all("ffff" not in error for error in errors)


def test_invalid_urls_are_rejected():
    values = valid_values()
    values["AGENT_ZERO_BASE_URL"] = "not-a-url"
    assert "AGENT_ZERO_BASE_URL: invalid URL format" in preflight.validate(values, True)


def test_agentic_profile_does_not_require_home_assistant():
    values = valid_values()
    values["HOME_ASSISTANT_BASE_URL"] = ""
    values["HOME_ASSISTANT_TOKEN"] = ""
    assert preflight.validate(values, profile="agentic") == []


def test_agentic_profile_requires_provider_and_auth_values():
    values = valid_values()
    values["AGENT_ZERO_AUTH_PASSWORD"] = ""
    values["AGENT_ZERO_OTHER_API_KEY"] = ""
    errors = preflight.validate(values, profile="agentic")
    assert "AGENT_ZERO_AUTH_PASSWORD: missing" in errors
    assert "AGENT_ZERO_OTHER_API_KEY: missing" in errors


def test_smarthome_profile_requires_home_assistant():
    values = valid_values()
    values["HOME_ASSISTANT_TOKEN"] = ""
    assert "HOME_ASSISTANT_TOKEN: missing" in preflight.validate(
        values, profile="smarthome"
    )


def test_research_profile_requires_searxng_secret():
    values = valid_values()
    values["SEARXNG_SECRET"] = ""
    assert "SEARXNG_SECRET: missing" in preflight.validate(
        values, profile="research"
    )


def test_unconfigured_profile_does_not_require_optional_integrations():
    values = valid_values()
    values["AGENT_ZERO_BASE_URL"] = ""
    values["AGENT_ZERO_API_KEY"] = ""
    values["HOME_ASSISTANT_BASE_URL"] = ""
    values["HOME_ASSISTANT_TOKEN"] = ""
    assert preflight.validate(values, profile="none") == []
