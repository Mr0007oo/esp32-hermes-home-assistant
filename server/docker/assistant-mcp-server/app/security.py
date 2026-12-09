import re
from typing import Any

from .config import Settings

_SECRET_FIELDS = {
    "password",
    "adminpassword",
    "adminsessionsecret",
    "esp32apikey",
    "mcpclientapikey",
    "hermesapikey",
    "openaiapikey",
    "apikey",
    "authorization",
    "token",
    "accesstoken",
    "refreshtoken",
}


def redact_secrets(value: Any, settings: Settings) -> Any:
    secrets = tuple(
        secret
        for secret in (
            settings.admin_password,
            settings.admin_session_secret,
            settings.esp32_api_key,
            settings.mcp_client_api_key,
            settings.hermes_api_key,
            settings.openai_api_key,
        )
        if secret
    )

    def scrub(item: Any) -> Any:
        if isinstance(item, dict):
            result = {}
            for key, child in item.items():
                normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
                if normalized in _SECRET_FIELDS or normalized.endswith(("password", "apikey", "secret", "token")):
                    continue
                result[key] = scrub(child)
            return result
        if isinstance(item, list):
            return [scrub(child) for child in item]
        if isinstance(item, tuple):
            return tuple(scrub(child) for child in item)
        if isinstance(item, str):
            for secret in secrets:
                item = item.replace(secret, "[REDACTED]")
            return item
        return item

    return scrub(value)
