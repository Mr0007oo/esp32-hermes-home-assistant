import json
import httpx
from fastapi import HTTPException
from .capabilities import build_manifest, system_prompt
from .config import Settings
from .state import RuntimeState, utc_now
from .security import redact_secrets
from .tools import ToolHandlers, TOOLS
from .voice_commands import parse_voice_command


class BrainRouter:
    def __init__(self, settings: Settings, state: RuntimeState, tools: ToolHandlers):
        self.settings = settings
        self.state = state
        self.tools = tools

    async def chat(self, message: str) -> dict:
        voice_command = parse_voice_command(message, self.state.tts_language)
        if voice_command:
            selection = await self.tools.call("set_tts_language", voice_command)
            return {
                "reply": f"Speech voice updated to {selection['language']} ({selection['gender']}).",
                "brain_mode": self.settings.brain_mode,
                "tts": selection,
            }
        if self.settings.brain_mode == "hermes":
            return await self._hermes(message)
        if self.settings.brain_mode == "openai_compatible":
            return await self._openai(message)
        identity = self._simulation_identity_answer(message)
        if identity:
            return {"reply": identity, "brain_mode": "simulation"}
        return {
            "reply": f"{self.settings.assistant_name} is running in simulation mode. "
                     f"I can help with this request: {message}",
            "brain_mode": "simulation",
        }

    def _simulation_identity_answer(self, message: str) -> str | None:
        normalized = message.lower()
        manifest = build_manifest(self.settings, self.state)
        if "who built" in normalized or "who created" in normalized or "creator" in normalized:
            return (
                f"{manifest['assistant_name']} was created by {manifest['creator_name']} "
                f"({manifest['creator_details']})."
            )
        if "who are you" in normalized or "your name" in normalized:
            return f"I am {manifest['assistant_name']}. {manifest['project_description']}"
        if "what can you do" in normalized or "your capabilities" in normalized:
            status = manifest["esp32"]["hardware_state"]
            capabilities = ", ".join(manifest["allowed_capabilities"])
            hardware_tools = ", ".join(
                manifest["esp32"]["active_hardware_tools"]
                or manifest["esp32"]["simulated_hardware_tools"]
            )
            return (
                f"My {manifest['brain_mode']} capabilities are: {capabilities}. "
                f"Hardware tools: {hardware_tools}. The ESP32 is {status}."
            )
        return None

    async def _openai(self, message: str) -> dict:
        headers = {"Authorization": f"Bearer {self.settings.openai_api_key}"}
        payload = {
            "model": self.settings.openai_model,
            "messages": [
                {"role": "system", "content": system_prompt(self.settings, self.state)},
                {"role": "user", "content": message},
            ],
            "tools": [
                {"type": "function", "function": {
                    "name": tool["name"], "description": tool["description"], "parameters": tool["inputSchema"]
                }}
                for tool in TOOLS
            ],
            "tool_choice": "auto",
        }
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    f"{self.settings.openai_base_url}/chat/completions", headers=headers, json=payload
                )
                response.raise_for_status()
                data = response.json()
                choice = data["choices"][0]["message"]
                calls = choice.get("tool_calls", [])
                if calls:
                    payload["messages"].append(choice)
                    for call in calls:
                        result = await self.tools.call(
                            call["function"]["name"],
                            json.loads(call["function"]["arguments"] or "{}"),
                        )
                        payload["messages"].append({
                            "role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)
                        })
                    response = await client.post(
                        f"{self.settings.openai_base_url}/chat/completions", headers=headers, json=payload
                    )
                    response.raise_for_status()
                    data = response.json()
                    choice = data["choices"][0]["message"]
                return {"reply": choice["content"] or "", "brain_mode": "openai_compatible"}
        except (httpx.HTTPError, KeyError, ValueError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=502, detail=f"OpenAI-compatible request failed: {exc}") from exc

    async def _hermes(self, message: str) -> dict:
        headers = {"Authorization": f"Bearer {self.settings.hermes_api_key}"}
        payload = {
            "prompt": message,
            "system_prompt": system_prompt(self.settings, self.state),
            "capabilities": [
                "autonomous multi-step agent", "web page browsing", "research & report generation",
                "computer/tool orchestration", "ESP32 MCP hardware control",
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    f"{self.settings.hermes_base_url}/api/tasks", headers=headers, json=payload
                )
                response.raise_for_status()
                data = response.json()
            self.state.active_task = redact_secrets((
                {**data, "timestamp": data.get("timestamp", utc_now())}
                if isinstance(data, dict)
                else {"result": data, "timestamp": utc_now()}
            ), self.settings)
            task = self.state.active_task
            await self.state.publish({
                "type": "hermes_task", "task": task, "timestamp": task["timestamp"]
            })
            return {"reply": task.get("reply", task.get("result", str(task))),
                    "brain_mode": "hermes", "task": task}
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(status_code=502, detail=f"Hermes request failed: {exc}") from exc
