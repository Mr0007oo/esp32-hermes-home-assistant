import hmac
import os

import httpx
from mcp.server.fastmcp import FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

ASSISTANT_API_BASE_URL = os.getenv("ASSISTANT_API_BASE_URL", "http://localhost:8000").rstrip("/")
MCP_CLIENT_API_KEY = os.getenv("MCP_CLIENT_API_KEY", "")
mcp = FastMCP("ESP32 Home Assistant", host=os.getenv("MCP_HOST", "0.0.0.0"), port=8081)


class MCPKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if len(MCP_CLIENT_API_KEY.encode()) < 32:
            return JSONResponse(
                {"detail": "MCP_CLIENT_API_KEY must contain at least 32 characters"},
                status_code=503,
            )
        supplied = request.headers.get("x-mcp-client-key")
        authorization = request.headers.get("authorization", "")
        scheme, _, bearer = authorization.partition(" ")
        if not supplied and scheme.lower() == "bearer":
            supplied = bearer
        if not supplied or not hmac.compare_digest(supplied, MCP_CLIENT_API_KEY):
            return JSONResponse({"detail": "MCP client API key required"}, status_code=401)
        return await call_next(request)


async def invoke(name: str, arguments: dict) -> dict:
    if len(MCP_CLIENT_API_KEY.encode()) < 32:
        raise RuntimeError("MCP_CLIENT_API_KEY must contain at least 32 characters")
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(
            f"{ASSISTANT_API_BASE_URL}/api/tools/{name}",
            headers={"X-MCP-Client-Key": MCP_CLIENT_API_KEY},
            json={"arguments": arguments},
        )
        response.raise_for_status()
        return response.json()


@mcp.tool()
async def read_ultrasonic() -> dict:
    """Read the current ultrasonic distance in centimeters."""
    return await invoke("read_ultrasonic", {})


@mcp.tool()
async def set_led(on: bool) -> dict:
    """Turn an LED on or off."""
    return await invoke("set_led", {"on": on})


@mcp.tool()
async def set_fan(on: bool, speed: int = 180) -> dict:
    """Set fan power and PWM speed from 0 to 255."""
    if not 0 <= speed <= 255:
        raise ValueError("speed must be between 0 and 255")
    return await invoke("set_fan", {"on": on, "speed": speed})


@mcp.tool()
async def get_status() -> dict:
    """Get ESP32 connectivity and live sensor/actuator status."""
    return await invoke("get_status", {})


@mcp.tool()
async def set_tts_language(language: str, gender: str = "female") -> dict:
    """Select the assistant speech language and voice gender."""
    return await invoke("set_tts_language", {"language": language, "gender": gender})


if __name__ == "__main__":
    import uvicorn

    app = mcp.streamable_http_app()
    app.add_middleware(MCPKeyMiddleware)
    uvicorn.run(
        app,
        host=os.getenv("MCP_HOST", "0.0.0.0"),
        port=int(os.getenv("MCP_PORT", "8081")),
    )
