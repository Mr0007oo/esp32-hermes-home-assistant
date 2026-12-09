import asyncio
import os
from dataclasses import replace

import pytest

from app.config import Settings
from app.router import BrainRouter
from app.state import RuntimeState
from app.tools import ToolHandlers


LIVE_BASE_URL = os.getenv("LIVE_OPENAI_BASE_URL", "").strip()
LIVE_API_KEY = os.getenv("LIVE_OPENAI_API_KEY", "")
LIVE_MODEL = os.getenv("LIVE_OPENAI_MODEL", "").strip()

pytestmark = pytest.mark.skipif(
    not (LIVE_BASE_URL and LIVE_API_KEY and LIVE_MODEL),
    reason="Live OpenAI-compatible provider credentials are not configured.",
)


def test_live_openai_compatible_text_smoke_does_not_execute_tools():
    settings = replace(
        Settings.from_env(),
        openai_base_url=LIVE_BASE_URL.rstrip("/"),
        openai_api_key=LIVE_API_KEY,
        openai_model=LIVE_MODEL,
        hermes_base_url="",
        hermes_api_key="",
    )
    state = RuntimeState()
    tools = ToolHandlers(settings, state)

    async def reject_tool_call(_name, _arguments):
        raise AssertionError("Live smoke test must not execute tools.")

    tools.call = reject_tool_call
    result = asyncio.run(
        BrainRouter(settings, state, tools).chat(
            "Reply with a brief greeting. Do not call tools."
        )
    )

    assert result["brain_mode"] == "openai_compatible"
    assert isinstance(result["reply"], str)
    assert result["reply"].strip()
