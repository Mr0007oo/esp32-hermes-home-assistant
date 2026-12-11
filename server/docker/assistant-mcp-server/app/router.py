from fastapi import HTTPException
from .capabilities import build_manifest
from .config import Settings
from .state import RuntimeState
from .tools import ToolHandlers
from .voice_commands import parse_voice_command
from .agent_zero import AgentZeroService
from .home_assistant import HomeAssistantService, HomeAssistantError, AmbiguousEntityError


AGENTIC_INTENT_MARKERS = (
    "research", "browse", "browser", "search the web", "look up", "compare",
    "write code", "code", "debug", "document", "report", "analyze this file",
    "create a plan", "find sources",
)


def _is_home_assistant_request(message: str) -> bool:
    normalized = message.lower()
    return any(
        marker in normalized
        for marker in (
            "turn on", "turn off", "toggle", "is the", "what is the",
            "what's the", "temperature", "humidity", "state of",
        )
    ) and any(
        marker in normalized
        for marker in ("light", "switch", "fan", "lock", "door", "cover",
                       "temperature", "humidity", "climate", "sensor")
    )


class BrainRouter:
    def __init__(
        self,
        settings: Settings,
        state: RuntimeState,
        tools: ToolHandlers,
        agent_zero: AgentZeroService | None = None,
        home_assistant: HomeAssistantService | None = None,
    ):
        self.settings = settings
        self.state = state
        self.tools = tools
        self.agent_zero = agent_zero
        self.home_assistant = home_assistant

    async def chat(self, message: str) -> dict:
        voice_command = parse_voice_command(message, self.state.tts_language)
        if voice_command:
            selection = await self.tools.call("set_tts_language", voice_command)
            return {
                "reply": f"Speech voice updated to {selection['language']} ({selection['gender']}).",
                "brain_mode": self.settings.brain_mode,
                "tts": selection,
            }
        if self.home_assistant is not None and _is_home_assistant_request(message):
            if not self.home_assistant.configured:
                raise HTTPException(
                    status_code=503,
                    detail="This request needs Home Assistant, but Home Assistant is unavailable",
                )
            try:
                result = await self.home_assistant.handle_command(message)
            except AmbiguousEntityError as exc:
                raise HTTPException(
                    status_code=409,
                    detail={"message": str(exc), "candidates": exc.candidates},
                ) from exc
            except HomeAssistantError as exc:
                raise HTTPException(status_code=502, detail=str(exc)) from exc
            if result is not None:
                return {"reply": result["reply"], "brain_mode": "home_assistant", **result}
        if self._is_agentic_request(message):
            return await self._agent_zero_chat(message)
        identity = self._simulation_identity_answer(message)
        if identity:
            return {"reply": identity, "brain_mode": "simulation"}
        return {
            "reply": f"{self.settings.assistant_name} is running in simulation mode. "
                     f"I can help with this request: {message}",
            "brain_mode": "simulation",
        }

    @staticmethod
    def _is_agentic_request(message: str) -> bool:
        normalized = message.lower()
        return any(marker in normalized for marker in AGENTIC_INTENT_MARKERS)

    async def _agent_zero_chat(self, message: str) -> dict:
        if self.agent_zero is None or not self.agent_zero.configured:
            raise HTTPException(
                status_code=503,
                detail="This request needs Agent Zero, but Agent Zero is unavailable",
            )
        task = await self.agent_zero.submit(message)
        task = await self.agent_zero.wait(task.task_id)
        if task.status != "completed":
            raise HTTPException(status_code=502, detail=task.error or "Agent Zero task failed")
        return {
            "reply": task.result,
            "brain_mode": "agent_zero",
            "task": task.as_dict(),
            "source_urls": task.source_urls,
            "artifacts": task.artifacts,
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
