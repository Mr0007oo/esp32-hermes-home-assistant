from dataclasses import replace

import pytest

from app.config import Settings
from app.security import redact_secrets


def test_secret_lengths_and_weak_example_values_are_rejected(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_MODE", "false")
    monkeypatch.setenv("ADMIN_PASSWORD", "p" * 40)
    monkeypatch.setenv("ESP32_API_KEY", "e" * 40)
    monkeypatch.setenv("MCP_CLIENT_API_KEY", "m" * 40)
    monkeypatch.setenv("ADMIN_SESSION_SECRET", "short")
    with pytest.raises(ValueError, match="ADMIN_SESSION_SECRET"):
        Settings.from_env()

    monkeypatch.setenv(
        "ADMIN_SESSION_SECRET",
        "replace-with-at-least-32-random-bytes-for-session-signing",
    )
    with pytest.raises(ValueError, match="weak example/default"):
        Settings.from_env()


def test_production_settings_require_admin_and_api_secrets(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_MODE", "false")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    with pytest.raises(ValueError, match="ADMIN_PASSWORD must be configured"):
        Settings.from_env()


def test_production_admin_password_has_no_minimum_length(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_MODE", "false")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "short")
    monkeypatch.setenv("ADMIN_SESSION_SECRET", "s" * 32)
    monkeypatch.setenv("ESP32_API_KEY", "e" * 32)
    monkeypatch.setenv("MCP_CLIENT_API_KEY", "m" * 32)

    settings = Settings.from_env()

    assert settings.admin_auth_configured

    monkeypatch.setenv("ADMIN_PASSWORD", "replace-with-weak-password")
    with pytest.raises(ValueError, match="ADMIN_PASSWORD contains a weak example/default"):
        Settings.from_env()


def test_provider_keys_do_not_use_local_secret_length_rules(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_MODE", "false")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "p" * 32)
    monkeypatch.setenv("ADMIN_SESSION_SECRET", "s" * 32)
    monkeypatch.setenv("ESP32_API_KEY", "e" * 32)
    monkeypatch.setenv("MCP_CLIENT_API_KEY", "m" * 32)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://provider.example/v1/")
    monkeypatch.setenv("OPENAI_API_KEY", "short-provider-token")
    monkeypatch.setenv("OPENAI_MODEL", "model")
    monkeypatch.setenv("HERMES_BASE_URL", "https://hermes.example")
    monkeypatch.setenv("HERMES_API_KEY", "short-hermes-token")

    settings = Settings.from_env()

    assert settings.openai_configured
    assert settings.hermes_configured
    assert settings.openai_base_url == "https://provider.example/v1"


def test_secret_redaction_removes_keys_and_secret_values():
    settings = replace(
        Settings.from_env(),
        admin_password="admin-secret-value",
        esp32_api_key="esp32-secret-value",
        mcp_client_api_key="mcp-secret-value",
        hermes_api_key="hermes-secret-value",
    )
    output = redact_secrets(
        {
            "ESP32_API_KEY": settings.esp32_api_key,
            "nested": {
                "mcp_client_api_key": settings.mcp_client_api_key,
                "message": f"unsafe token {settings.hermes_api_key}",
                "status": "online",
            },
        },
        settings,
    )
    serialized = str(output)
    for secret in (
        settings.admin_password,
        settings.esp32_api_key,
        settings.mcp_client_api_key,
        settings.hermes_api_key,
    ):
        assert secret not in serialized
    assert "ESP32_API_KEY" not in serialized
    assert output["nested"]["status"] == "online"
