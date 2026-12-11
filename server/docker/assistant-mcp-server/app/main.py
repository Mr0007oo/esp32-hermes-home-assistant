import asyncio
import hmac
import json
import os
import time
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .approvals import ApprovalExecutionError, ApprovalManager
from .auth import (
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    issue_admin_session,
    is_admin_request,
    request_identity,
    require_admin,
    require_admin_mcp_or_device,
    require_admin_or_device,
    require_admin_or_mcp,
    websocket_is_admin,
)
from .capabilities import build_manifest
from .config import Settings
from .state import runtime, utc_now
from .tools import TOOLS, ToolHandlers
from .router import BrainRouter
from .security import redact_secrets
from .activity import ActivityEventBus
from .agent_zero import AgentZeroError, AgentZeroService
from .home_assistant import (
    AmbiguousEntityError,
    HomeAssistantError,
    HomeAssistantService,
)
from .voice_settings import VoiceSettingsStore
from .search import SearchProviderManager, fetch_page_text
from .voice_registry import voice_registry

settings = Settings.from_env()
MAX_STT_AUDIO_BYTES = int(os.getenv("WHISPER_MAX_AUDIO_BYTES", str(25 * 1024 * 1024)))
if MAX_STT_AUDIO_BYTES < 1:
    raise ValueError("WHISPER_MAX_AUDIO_BYTES must be positive")
runtime.tts_language = settings.tts_language
runtime.tts_gender = settings.tts_gender
tools = ToolHandlers(settings, runtime)
activity_bus = ActivityEventBus()
agent_zero = AgentZeroService(
    settings.agent_zero_base_url,
    settings.agent_zero_api_key,
    activity_bus,
    runtime,
    settings.agent_zero_timeout_sec,
    settings.agent_zero_api_path,
)
home_assistant = HomeAssistantService(
    settings.home_assistant_base_url,
    settings.home_assistant_token,
    activity_bus,
    runtime,
    settings.home_assistant_timeout_sec,
    settings.home_assistant_verify_attempts,
)
tools.set_home_assistant(home_assistant)
brain = BrainRouter(settings, runtime, tools, agent_zero, home_assistant)
voice_settings = VoiceSettingsStore()
app = FastAPI(title=settings.dashboard_title, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_allowed_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=[
        "Authorization", "Content-Type", "X-ESP32-Key", "X-MCP-Client-Key",
        "X-Device-ID", "X-Dashboard-ID", "X-Requested-With",
    ],
    expose_headers=["X-Voice-Id", "X-Voice-Fallback"],
)


async def _read_limited_audio(request: Request) -> bytes:
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            declared_length = int(content_length)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header") from exc
        if declared_length < 0:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header")
        if declared_length > MAX_STT_AUDIO_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Audio exceeds {MAX_STT_AUDIO_BYTES} byte limit",
            )

    chunks = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_STT_AUDIO_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Audio exceeds {MAX_STT_AUDIO_BYTES} byte limit",
            )
        chunks.append(chunk)
    if not total:
        raise HTTPException(status_code=400, detail="Audio body is empty")
    return b"".join(chunks)
CONTAINER_WEB_DIR = Path("/app/web/mcp-wrapper")
if CONTAINER_WEB_DIR.is_dir():
    WEB_DIR = CONTAINER_WEB_DIR
    STATIC_DIR = Path("/app/static")
else:
    WEB_DIR = Path(__file__).resolve().parents[4] / "web/mcp-wrapper"
    STATIC_DIR = Path(__file__).parent.parent / "static"


approval_manager = ApprovalManager(
    runtime, settings.approval_timeout_sec
)


async def request_hardware_approval(**details: Any) -> dict[str, Any]:
    return await approval_manager.request(**details)


tools.set_approval_requester(request_hardware_approval)


def _origin_allowed(origin: str | None) -> bool:
    return bool(
        origin
        and origin in settings.cors_allowed_origins
    )


def admin_required(request: Request) -> str:
    return require_admin(request, settings)


def admin_or_mcp_required(request: Request) -> str:
    return require_admin_or_mcp(request, settings)


def admin_or_device_required(request: Request) -> str:
    return require_admin_or_device(request, settings)


def any_client_required(request: Request) -> str:
    return require_admin_mcp_or_device(request, settings)


def esp32_required(request: Request) -> str:
    if request_identity(request, settings) == "esp32":
        return "esp32"
    raise HTTPException(status_code=401, detail="ESP32 API key required")

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ToolRequest(BaseModel):
    arguments: dict[str, Any] = Field(default_factory=dict)


class HeartbeatRequest(BaseModel):
    status: dict[str, Any] = Field(default_factory=dict)


class VoiceRequest(BaseModel):
    language: str = Field(min_length=2, max_length=20)
    gender: str = "female"
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class VoiceSettingsRequest(BaseModel):
    default_language: str | None = None
    default_gender: Literal["male", "female"] | None = None
    selected_voice: str | None = None
    per_language_preferred_voice: dict[str, str] | None = None
    speech_speed: float | None = Field(default=None, ge=0.5, le=2.0)
    progress_narration: bool | None = None
    final_tts: bool | None = None


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=5, ge=1, le=10)


class AgentZeroTaskRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=256)


class HomeAssistantControlRequest(BaseModel):
    entity_id: str = Field(min_length=3, max_length=128)
    service: str = Field(min_length=1, max_length=64)
    data: dict[str, Any] = Field(default_factory=dict)


class HomeAssistantEntityRequest(BaseModel):
    entity_id: str = Field(min_length=3, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024)


class ApprovalRequest(BaseModel):
    task_id: str = Field(min_length=1, max_length=256)
    command: str = Field(min_length=1, max_length=4000)
    working_context: str = Field(default="", max_length=8000)
    risk_level: Literal["low", "medium", "high", "critical"]


class ApprovalDecision(BaseModel):
    decision: Literal["approve", "reject"]


class DashboardPresenceRequest(BaseModel):
    dashboard_id: str = Field(default="dashboard", min_length=1, max_length=128)
    visible: bool


class SpeakingStateRequest(BaseModel):
    dashboard_id: str = Field(default="dashboard", min_length=1, max_length=128)
    is_speaking: bool
    energy: float = Field(default=0.0, ge=0.0, le=1.0)
    language: str = Field(default="en-US", min_length=2, max_length=20)
    voice_gender: Literal["male", "female"] = "female"


class DeviceRegistrationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    type: Literal["door_servo", "servo", "led_pwm", "relay_switch", "dc_motor_pwm"]
    gpio_pin: int | None = None
    channel: int | None = None
    open_angle: float = 90
    close_angle: float = 0
    current_angle: float = 0
    min_pulse: int = 110
    max_pulse: int = 510


class DeviceControlRequest(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    action: Literal["open", "close", "angle", "on", "off", "set"]
    angle: float | None = None
    value: int | None = None


login_failures: dict[str, list[float]] = {}


def dashboard_file() -> Path:
    index = WEB_DIR / "index.html"
    if not index.is_file():
        index = STATIC_DIR / "index.html"
    return index


@app.get("/", include_in_schema=False)
async def dashboard():
    return FileResponse(dashboard_file())


@app.get("/home", include_in_schema=False)
@app.get("/devices", include_in_schema=False)
@app.get("/connect", include_in_schema=False)
@app.get("/flasher", include_in_schema=False)
@app.get("/secrets", include_in_schema=False)
async def dashboard_route():
    return FileResponse(dashboard_file())


@app.get("/wrapper.js", include_in_schema=False)
async def wrapper_script():
    return FileResponse(WEB_DIR / "wrapper.js", media_type="text/javascript")


@app.post("/api/auth/login")
async def login(request: Request, credentials: LoginRequest):
    if not settings.admin_auth_configured:
        raise HTTPException(status_code=503, detail="Admin authentication is not configured")
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts = [attempt for attempt in login_failures.get(client_ip, []) if now - attempt < 60]
    if len(attempts) >= 5:
        login_failures[client_ip] = attempts
        raise HTTPException(status_code=429, detail="Too many login attempts; try again in one minute")
    username_matches = hmac.compare_digest(
        credentials.username.encode(), settings.admin_username.encode()
    )
    password_matches = hmac.compare_digest(
        credentials.password.encode(), settings.admin_password.encode()
    )
    if not (username_matches and password_matches):
        attempts.append(now)
        login_failures[client_ip] = attempts
        raise HTTPException(status_code=401, detail="Invalid username or password")
    login_failures.pop(client_ip, None)
    response = Response(
        content=json.dumps({"authenticated": True, "username": settings.admin_username}),
        media_type="application/json",
    )
    response.set_cookie(
        SESSION_COOKIE,
        issue_admin_session(settings),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=settings.admin_cookie_secure,
        samesite="none" if settings.admin_cookie_secure else "lax",
        path="/",
    )
    return response


@app.post("/api/auth/logout")
async def logout():
    response = Response(content='{"authenticated":false}', media_type="application/json")
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=settings.admin_cookie_secure,
        httponly=True,
        samesite="none" if settings.admin_cookie_secure else "lax",
    )
    return response


@app.get("/api/auth/me")
async def auth_me(request: Request):
    authenticated = is_admin_request(request, settings)
    return {
        "authenticated": authenticated,
        "username": settings.admin_username if authenticated else None,
    }


@app.get("/api/health")
async def health():
    return {"ok": True, "brain_mode": settings.brain_mode}


@app.get("/api/capabilities")
async def capabilities():
    return build_manifest(settings, runtime)


@app.get("/api/status")
async def status(_: str = Depends(admin_required)):
    dashboard = await runtime.dashboard_snapshot()
    return {
        **build_manifest(settings, runtime),
        "device_status": redact_secrets(runtime.device_status, settings),
        "tts": {"language": runtime.tts_language, "gender": runtime.tts_gender},
        "active_task": redact_secrets(runtime.active_task, settings),
        **dashboard,
    }


@app.get("/api/configuration/status")
async def configuration_status(_: str = Depends(admin_required)):
    return {
        "admin_authentication": settings.admin_auth_configured,
        "agent_zero": {
            "configured": agent_zero.configured,
            "base_url_configured": bool(settings.agent_zero_base_url),
            "api_key_configured": bool(settings.agent_zero_api_key),
        },
        "home_assistant": {
            "configured": home_assistant.configured,
            "base_url_configured": bool(settings.home_assistant_base_url),
            "token_configured": bool(settings.home_assistant_token),
        },
        "esp32": {
            "api_key_configured": settings.esp32_auth_configured,
            "base_url_configured": bool(settings.esp32_base_url),
            "simulation": settings.simulation,
        },
        "voice": {
            "whisper_url_configured": bool(settings.whisper_base_url),
            "kokoro_url_configured": bool(settings.kokoro_base_url),
            "settings_path_configured": bool(settings.tts_language and settings.tts_gender),
        },
        "storage": "local environment configuration",
        "secret_values_exposed": False,
    }


@app.get("/api/devices")
async def list_devices(_: str = Depends(admin_required)):
    try:
        return redact_secrets(await tools.list_devices(), settings)
    except (httpx.HTTPError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Device listing failed: {exc}") from exc


@app.post("/api/devices")
async def register_device(
    request: DeviceRegistrationRequest,
    _: str = Depends(admin_required),
):
    try:
        return redact_secrets(
            await tools.upsert_device(request.model_dump(exclude_none=True)), settings
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (httpx.HTTPError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=f"Device registration failed: {exc}") from exc


@app.post("/api/devices/reattach")
async def reattach_devices(_: str = Depends(admin_required)):
    try:
        result = await tools.reattach_devices()
        await runtime.publish({"type": "device_reattached", "result": result})
        return redact_secrets(result, settings)
    except (httpx.HTTPError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Hardware re-probe failed: {exc}") from exc


@app.post("/api/devices/control")
async def control_device(
    request: DeviceControlRequest,
    _: str = Depends(admin_required),
):
    args = request.model_dump(exclude_none=True)
    if settings.require_command_approval:
        approval = await approval_manager.request(
            task_id="dynamic-device-control",
            command=f"{request.action} device {request.name}",
            working_context=json.dumps(args, separators=(",", ":")),
            risk_level="high" if request.action in {"open", "close"} else "medium",
            on_approved=lambda: tools.control_device(args),
        )
        return {"status": "pending_approval", "approval_id": approval["approval_id"]}
    try:
        return redact_secrets(await tools.control_device(args), settings)
    except (httpx.HTTPError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Device control failed: {exc}") from exc


@app.get("/api/home-assistant/health")
async def home_assistant_health(_: str = Depends(admin_required)):
    return await home_assistant.health()


@app.get("/api/home-assistant/entities")
async def home_assistant_entities(
    domain: str | None = None,
    available: bool | None = None,
    _: str = Depends(admin_required),
):
    try:
        entities = await home_assistant.list_entities()
        if domain:
            entities = [entity for entity in entities if entity["domain"] == domain]
        if available is not None:
            entities = [entity for entity in entities if entity["available"] is available]
        return {"entities": entities}
    except HomeAssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/home-assistant/services")
async def home_assistant_services(_: str = Depends(admin_required)):
    try:
        return {"services": await home_assistant.list_services()}
    except HomeAssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/home-assistant/state")
async def home_assistant_state(
    request: HomeAssistantEntityRequest, _: str = Depends(admin_required)
):
    try:
        return await home_assistant.get_state(request.entity_id)
    except HomeAssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/home-assistant/entities/{entity_id:path}")
async def home_assistant_entity_state(
    entity_id: str, _: str = Depends(admin_required)
):
    try:
        return await home_assistant.get_state(entity_id)
    except HomeAssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/home-assistant/control")
async def home_assistant_control(
    request: HomeAssistantControlRequest, _: str = Depends(admin_required)
):
    try:
        return await home_assistant.operate(
            request.entity_id, request.service, request.data
        )
    except AmbiguousEntityError as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": str(exc), "candidates": exc.candidates},
        ) from exc
    except HomeAssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/tools")
async def list_tools(_: str = Depends(admin_or_mcp_required)):
    return {"tools": TOOLS}


@app.post("/api/tools/{name}")
async def invoke_tool(
    name: str, request: ToolRequest, _: str = Depends(admin_or_mcp_required)
):
    try:
        return redact_secrets(await tools.call(name, request.arguments), settings)
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"Missing tool argument: {exc.args[0]}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (httpx.HTTPError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=f"Hardware tool failed: {exc}") from exc


@app.post("/api/chat")
async def chat(request: ChatRequest, _: str = Depends(any_client_required)):
    return await brain.chat(request.message)


@app.get("/api/agent-zero/health")
async def agent_zero_health(_: str = Depends(admin_or_mcp_required)):
    return await agent_zero.health()


@app.post("/api/agent-zero/tasks", status_code=202)
async def submit_agent_zero_task(
    request: AgentZeroTaskRequest, _: str = Depends(any_client_required)
):
    try:
        task = await agent_zero.submit(request.prompt, request.conversation_id)
    except AgentZeroError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"task": task.as_dict()}


@app.get("/api/agent-zero/tasks/{task_id}")
async def get_agent_zero_task(task_id: str, _: str = Depends(any_client_required)):
    try:
        task = agent_zero.tasks[task_id]
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Agent Zero task not found") from exc
    return {"task": task.as_dict()}


@app.post("/api/agent-zero/tasks/{task_id}/cancel")
async def cancel_agent_zero_task(task_id: str, _: str = Depends(any_client_required)):
    try:
        task = await agent_zero.cancel(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Agent Zero task not found") from exc
    return {"task": task.as_dict()}


@app.get("/api/voice")
async def get_voice(_: str = Depends(admin_or_mcp_required)):
    return {
        "language": runtime.tts_language,
        "gender": runtime.tts_gender,
        "registry": voice_registry(),
        "settings": voice_settings.data,
    }


@app.post("/api/voice")
async def set_voice(request: VoiceRequest, _: str = Depends(admin_or_mcp_required)):
    try:
        result = await tools.call(
            "set_tts_language", {"language": request.language, "gender": request.gender}
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result


@app.patch("/api/voice/settings")
async def update_voice_settings(
    request: VoiceSettingsRequest, _: str = Depends(admin_required)
):
    patch = request.model_dump(exclude_none=True)
    try:
        settings_data = voice_settings.update(patch)
        if "default_language" in patch or "default_gender" in patch:
            language = settings_data["default_language"]
            gender = settings_data["default_gender"]
            await tools.call("set_tts_language", {"language": language, "gender": gender})
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"settings": settings_data, "registry": voice_registry()}


@app.get("/api/voice/registry")
async def get_voice_registry(_: str = Depends(admin_or_mcp_required)):
    return {"registry": voice_registry()}


@app.post("/api/research/search")
async def search_web(request: SearchRequest, _: str = Depends(admin_or_mcp_required)):
    manager = SearchProviderManager(settings.searxng_base_url)
    try:
        results = await manager.search(request.query, request.limit)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Web search failed: {exc}") from exc
    return {"query": request.query, "results": results}


@app.post("/api/research/page")
async def browse_page(request: SearchRequest, _: str = Depends(admin_or_mcp_required)):
    url = request.query
    try:
        page = await fetch_page_text(url)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Page retrieval failed: {exc}") from exc
    return page


@app.get("/api/activity")
async def get_activity(_: str = Depends(admin_or_mcp_required)):
    return {"events": list(activity_bus.history), "configured": True}


@app.post("/api/device/heartbeat")
async def device_heartbeat(
    payload: HeartbeatRequest,
    device_id: str | None = Header(default=None, alias="X-Device-ID"),
    _: str = Depends(esp32_required),
):
    runtime.last_heartbeat = utc_now()
    runtime.device_status = redact_secrets(payload.status, settings)
    await runtime.publish({
        "type": "device_status",
        "status": runtime.device_status,
        "device_id": device_id,
        "last_heartbeat": runtime.last_heartbeat,
    })
    return {"ok": True, "last_heartbeat": runtime.last_heartbeat}


def _dashboard_presence_key(
    identity: str, dashboard_id: str, device_id: str | None
) -> str:
    if identity == "esp32":
        return f"esp32:{device_id or settings.device_id}"
    return f"admin:{dashboard_id}"


@app.post("/api/dashboard/presence")
async def dashboard_presence(
    request: DashboardPresenceRequest,
    client_identity: str = Depends(any_client_required),
    device_id: str | None = Header(default=None, alias="X-Device-ID"),
):
    if client_identity not in {"admin", "esp32"}:
        raise HTTPException(status_code=401, detail="Admin or ESP32 authentication required")
    key = _dashboard_presence_key(client_identity, request.dashboard_id, device_id)
    result = await runtime.register_dashboard(key, client_identity, request.visible)
    return redact_secrets(result, settings)


@app.post("/api/dashboard/speaking")
async def dashboard_speaking(
    request: SpeakingStateRequest,
    client_identity: str = Depends(any_client_required),
    device_id: str | None = Header(default=None, alias="X-Device-ID"),
):
    if client_identity not in {"admin", "esp32"}:
        raise HTTPException(status_code=401, detail="Admin or ESP32 authentication required")
    key = _dashboard_presence_key(client_identity, request.dashboard_id, device_id)
    source = "esp32_speaker" if client_identity == "esp32" else "browser_tts"
    result = await runtime.set_speaking(
        key,
        request.is_speaking,
        request.energy,
        source,
        request.language,
        request.voice_gender,
    )
    if result is None:
        raise HTTPException(status_code=409, detail="Dashboard is not currently visible")
    return redact_secrets(result, settings)


@app.post("/api/approvals/request", status_code=202)
async def request_approval(
    request: ApprovalRequest, _: str = Depends(admin_or_mcp_required)
):
    if not settings.require_command_approval:
        raise HTTPException(status_code=409, detail="Command approval is disabled")
    approval = await approval_manager.request(
        task_id=request.task_id,
        command=redact_secrets(request.command, settings),
        working_context=redact_secrets(request.working_context, settings),
        risk_level=request.risk_level,
    )
    return {"approval": approval}


@app.get("/api/approvals/pending")
async def list_pending_approvals(_: str = Depends(admin_or_device_required)):
    return {"approvals": await approval_manager.list_pending()}


@app.post("/api/approvals/{approval_id}/resolve")
async def resolve_approval(
    approval_id: str,
    request: ApprovalDecision,
    identity: str = Depends(admin_or_device_required),
):
    try:
        approval = await approval_manager.resolve(
            approval_id, request.decision, resolved_by=identity
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Approval not found") from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ApprovalExecutionError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Approval was recorded, but the hardware action failed: {exc}",
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Decision was recorded locally, but notification failed: {exc}",
        ) from exc
    return {"approval": approval}


@app.websocket("/ws/events")
async def events(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    if not _origin_allowed(origin):
        await websocket.close(code=4403)
        return
    if not websocket_is_admin(websocket, settings):
        await websocket.close(code=4401)
        return
    await websocket.accept()
    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)
    runtime.listeners.add(queue)
    try:
        await websocket.send_json({
            "type": "snapshot",
            "capabilities": build_manifest(settings, runtime),
            "status": redact_secrets(runtime.device_status, settings),
            "task": redact_secrets(runtime.active_task, settings),
            **await runtime.dashboard_snapshot(),
        })
        while True:
            await websocket.send_json(await queue.get())
    except WebSocketDisconnect:
        pass
    finally:
        runtime.listeners.discard(queue)


@app.post("/api/audio/stt/raw")
async def transcribe_audio(request: Request, _: str = Depends(any_client_required)):
    audio = await _read_limited_audio(request)
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(
                f"{settings.whisper_base_url}/transcribe",
                content=audio,
                headers={"Content-Type": request.headers.get("content-type", "audio/wav")},
            )
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"STT service request failed: {exc}") from exc


@app.post("/api/audio/tts")
async def synthesize_speech(
    request: ChatRequest,
    http_request: Request,
    _: str = Depends(any_client_required),
):
    identity = request_identity(http_request, settings)
    device_id = http_request.headers.get("x-device-id")
    dashboard_id = http_request.headers.get("x-dashboard-id", "dashboard")
    presence_id = (
        _dashboard_presence_key(identity, dashboard_id, device_id)
        if identity in {"admin", "esp32"}
        else None
    )
    synthesis_started = False
    if presence_id:
        synthesis_started = await runtime.set_speaking(
            presence_id,
            True,
            0.35,
            "kokoro_synthesis",
            runtime.tts_language,
            runtime.tts_gender,
        ) is not None
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(
                f"{settings.kokoro_base_url}/synthesize",
                json={
                    "text": request.message,
                    "language": runtime.tts_language,
                    "gender": runtime.tts_gender,
                },
            )
            response.raise_for_status()
            return Response(
                content=response.content,
                media_type=response.headers.get("content-type", "audio/wav"),
                headers={
                    key: response.headers[key]
                    for key in ("X-Voice-Id", "X-Voice-Fallback")
                    if key in response.headers
                },
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"TTS service request failed: {exc}") from exc
    finally:
        if synthesis_started and presence_id:
            await runtime.set_speaking(
                presence_id,
                False,
                0.0,
                "kokoro_synthesis",
                runtime.tts_language,
                runtime.tts_gender,
            )
