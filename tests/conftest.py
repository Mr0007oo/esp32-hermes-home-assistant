import sys
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server/docker/assistant-mcp-server"))
sys.path.append(str(ROOT / "server/docker/kokoro-onnx"))

os.environ.update({
    "UNIT_TEST_MODE": "true",
    "ADMIN_USERNAME": "test-admin",
    "ADMIN_PASSWORD": "test-admin-password",
    "ADMIN_SESSION_SECRET": "test-session-secret-key-that-is-at-least-32-bytes",
    "ESP32_API_KEY": "test-esp32-api-key-that-is-at-least-32-bytes-long",
    "MCP_CLIENT_API_KEY": "test-mcp-api-key-that-is-at-least-32-bytes-long",
    "REQUIRE_COMMAND_APPROVAL": "true",
    "ESP32_SIMULATION": "true",
    "ESP32_BASE_URL": "",
    "OPENAI_BASE_URL": "",
    "OPENAI_API_KEY": "",
    "OPENAI_MODEL": "",
    "HERMES_BASE_URL": "",
    "HERMES_API_KEY": "",
})


def pytest_collection_modifyitems(items):
    items.sort(key=lambda item: "e2e" in item.path.parts)
