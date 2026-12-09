import json
import httpx
from fastapi import HTTPException
from .capabilities import build_manifest, system_prompt
from .config import Settings
from .state import RuntimeState, utc_now
from .security import redact_secrets
from .tools import ToolHandlers, TOOLS
from .voice_commands import parse_voice_command


def _completion_message(response) -> dict:
    try:
        data = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502, detail="OpenAI-compatible provider returned invalid JSON"
        ) from exc
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=502, detail="OpenAI-compatible provider returned a malformed response"
        )
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise HTTPException(
            status_code=502, detail="OpenAI-compatible provider returned no chat choices"
        )
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise HTTPException(
            status_code=502, detail="OpenAI-compatible provider returned no assistant message"
        )
    if message.get("content") is not None and not isinstance(message["content"], str):
        raise HTTPException(
            status_code=502, detail="OpenAI-compatible provider returned invalid message content"
        )
    if not isinstance(message.get("tool_calls", []), list):
        raise HTTPException(
            status_code=502, detail="OpenAI-compatible provider returned invalid tool calls"
        )
    return message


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
        endpoint = f"{self.settings.openai_base_url.rstrip('/')}/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(endpoint, headers=headers, json=payload)
                response.raise_for_status()
                choice = _completion_message(response)
                calls = choice.get("tool_calls", [])
                if calls:
                    payload["messages"].append(choice)
                    for call in calls:
                        if not isinstance(call, dict) or not isinstance(call.get("function"), dict):
                            raise HTTPException(
                                status_code=502,
                                detail="OpenAI-compatible provider returned a malformed tool call",
                            )
                        call_id = call.get("id")
                        function = call["function"]
                        name = function.get("name")
                        arguments_text = function.get("arguments", "{}")
                        if not isinstance(call_id, str) or not call_id or not isinstance(name, str):
                            raise HTTPException(
                                status_code=502,
                                detail="OpenAI-compatible provider returned a malformed tool call",
                            )
                        if not isinstance(arguments_text, str):
                            raise HTTPException(
                                status_code=502,
                                detail="OpenAI-compatible tool arguments must be JSON text",
                            )
                        try:
                            arguments = json.loads(arguments_text or "{}")
                        except json.JSONDecodeError as exc:
                            raise HTTPException(
                                status_code=502,
                                detail="OpenAI-compatible tool call returned invalid JSON arguments",
                            ) from exc
                        if not isinstance(arguments, dict):
                            raise HTTPException(
                                status_code=502,
                                detail="OpenAI-compatible tool arguments must be a JSON object",
                            )
                        result = await self.tools.call(
                            name,
                            arguments,
                        )
                        payload["messages"].append({
                            "role": "tool", "tool_call_id": call_id, "content": json.dumps(result)
                        })
                    response = await client.post(endpoint, headers=headers, json=payload)
                    response.raise_for_status()
                    choice = _completion_message(response)
                reply = choice.get("content")
                if not isinstance(reply, str) or not reply.strip():
                    raise HTTPException(
                        status_code=502,
                        detail="OpenAI-compatible provider returned an empty assistant response",
                    )
                return {"reply": reply, "brain_mode": "openai_compatible"}
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"OpenAI-compatible request failed: {exc}") from exc
        except ValueError as exc:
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
