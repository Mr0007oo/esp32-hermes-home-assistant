import base64
import hashlib
import hmac
import json
import time
from typing import Literal

from fastapi import HTTPException, Request, WebSocket

from .config import Settings

SESSION_COOKIE = "assistant_admin_session"
SESSION_TTL_SECONDS = 8 * 60 * 60


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def issue_admin_session(settings: Settings, now: int | None = None) -> str:
    expires_at = (int(time.time()) if now is None else now) + SESSION_TTL_SECONDS
    payload = _b64(json.dumps(
        {"sub": settings.admin_username, "exp": expires_at},
        separators=(",", ":"),
    ).encode())
    signature = _b64(hmac.new(
        settings.admin_session_secret.encode(), payload.encode(), hashlib.sha256
    ).digest())
    return f"{payload}.{signature}"


def verify_admin_session(
    token: str | None, settings: Settings, now: int | None = None
) -> bool:
    if not token or not settings.admin_auth_configured:
        return False
    try:
        payload, signature = token.split(".", 1)
        expected = _b64(hmac.new(
            settings.admin_session_secret.encode(), payload.encode(), hashlib.sha256
        ).digest())
        if not hmac.compare_digest(signature, expected):
            return False
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        claims = json.loads(raw)
        return (
            claims.get("sub") == settings.admin_username
            and int(claims.get("exp", 0)) > (int(time.time()) if now is None else now)
        )
    except (ValueError, TypeError, AttributeError, json.JSONDecodeError):
        return False


def _bearer(request: Request) -> str | None:
    authorization = request.headers.get("authorization", "")
    scheme, _, value = authorization.partition(" ")
    return value.strip() if scheme.lower() == "bearer" and value.strip() else None


def _valid_key(supplied: str | None, expected: str, configured: bool) -> bool:
    return bool(configured and supplied and hmac.compare_digest(supplied, expected))


def is_admin_request(request: Request, settings: Settings) -> bool:
    return verify_admin_session(request.cookies.get(SESSION_COOKIE), settings)


def request_identity(request: Request, settings: Settings) -> Literal["admin", "mcp", "esp32"] | None:
    if is_admin_request(request, settings):
        return "admin"
    bearer = _bearer(request)
    if _valid_key(request.headers.get("x-mcp-client-key"), settings.mcp_client_api_key, settings.mcp_auth_configured) \
            or _valid_key(bearer, settings.mcp_client_api_key, settings.mcp_auth_configured):
        return "mcp"
    if _valid_key(request.headers.get("x-esp32-key"), settings.esp32_api_key, settings.esp32_auth_configured) \
            or _valid_key(bearer, settings.esp32_api_key, settings.esp32_auth_configured):
        return "esp32"
    return None


def require_admin(request: Request, settings: Settings) -> str:
    if is_admin_request(request, settings):
        return "admin"
    raise HTTPException(status_code=401, detail="Admin login required")


def require_admin_or_mcp(request: Request, settings: Settings) -> str:
    identity = request_identity(request, settings)
    if identity in {"admin", "mcp"}:
        return identity
    raise HTTPException(status_code=401, detail="Admin session or MCP client API key required")


def require_admin_or_device(request: Request, settings: Settings) -> str:
    identity = request_identity(request, settings)
    if identity in {"admin", "esp32"}:
        return identity
    raise HTTPException(status_code=401, detail="Admin session or ESP32 API key required")


def require_admin_mcp_or_device(request: Request, settings: Settings) -> str:
    identity = request_identity(request, settings)
    if identity:
        return identity
    raise HTTPException(status_code=401, detail="Valid admin session or client API key required")


def websocket_is_admin(websocket: WebSocket, settings: Settings) -> bool:
    return verify_admin_session(websocket.cookies.get(SESSION_COOKIE), settings)
