import asyncio

from app import mcp_server
from fastapi import FastAPI
from fastapi.testclient import TestClient


def test_mcp_tool_bridge_forwards_to_assistant_api(monkeypatch):
    observed = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"led_on": True}

    class Client:
        def __init__(self, timeout):
            observed["timeout"] = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, headers, json):
            observed.update(url=url, headers=headers, json=json)
            return Response()

    monkeypatch.setattr(mcp_server.httpx, "AsyncClient", Client)
    monkeypatch.setattr(mcp_server, "ASSISTANT_API_BASE_URL", "http://assistant:8000")
    result = asyncio.run(mcp_server.invoke("set_led", {"on": True}))
    assert result == {"led_on": True}
    assert observed == {
        "timeout": 10,
        "url": "http://assistant:8000/api/tools/set_led",
        "headers": {"X-MCP-Client-Key": mcp_server.MCP_CLIENT_API_KEY},
        "json": {"arguments": {"on": True}},
    }


def test_mcp_transport_requires_client_api_key():
    app = FastAPI()
    app.add_middleware(mcp_server.MCPKeyMiddleware)

    @app.get("/private")
    async def private():
        return {"ok": True}

    client = TestClient(app)
    assert client.get("/private").status_code == 401
    response = client.get(
        "/private",
        headers={"X-MCP-Client-Key": mcp_server.MCP_CLIENT_API_KEY},
    )
    assert response.status_code == 200
