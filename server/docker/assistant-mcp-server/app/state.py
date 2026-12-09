import asyncio
import time
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RuntimeState:
    PRESENCE_TTL_SECONDS = 20
    SPEAKING_TTL_SECONDS = 15

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.last_heartbeat: str | None = None
        self.device_status: dict[str, Any] = {}
        self.tts_language = "en-US"
        self.tts_gender = "female"
        self.active_task: dict[str, Any] | None = None
        self.listeners: set[asyncio.Queue[dict[str, Any]]] = set()
        self.dashboard_presence: dict[str, dict[str, Any]] = {}
        self.speaking_state: dict[str, Any] = {
            "is_speaking": False,
            "energy": 0.0,
            "source": None,
            "language": self.tts_language,
            "voice_gender": self.tts_gender,
            "updated_at": utc_now(),
        }

    def _prune_presence(self) -> None:
        now = time.monotonic()
        self.dashboard_presence = {
            dashboard_id: presence
            for dashboard_id, presence in self.dashboard_presence.items()
            if now - presence["seen_at"] <= self.PRESENCE_TTL_SECONDS
        }

    async def register_dashboard(
        self, dashboard_id: str, source: str, visible: bool
    ) -> dict[str, Any]:
        stopped = False
        async with self.lock:
            self._prune_presence()
            if visible:
                self.dashboard_presence[dashboard_id] = {
                    "source": source,
                    "seen_at": time.monotonic(),
                }
            else:
                self.dashboard_presence.pop(dashboard_id, None)
            if not self.dashboard_presence and self.speaking_state["is_speaking"]:
                self._set_speaking_locked(False, 0.0, None, self.tts_language, self.tts_gender)
                stopped = True
            result = {
                "visible_dashboard_count": len(self.dashboard_presence),
                "speaking": self._speaking_locked(),
            }
        if stopped:
            await self.publish({"type": "speaking_state", **result["speaking"]})
        return result

    async def set_speaking(
        self,
        dashboard_id: str,
        is_speaking: bool,
        energy: float,
        source: str,
        language: str,
        voice_gender: str,
    ) -> dict[str, Any] | None:
        async with self.lock:
            self._prune_presence()
            presence = self.dashboard_presence.get(dashboard_id)
            if not presence:
                return None
            self.dashboard_presence[dashboard_id]["seen_at"] = time.monotonic()
            self._set_speaking_locked(
                is_speaking,
                energy if is_speaking else 0.0,
                source if is_speaking else None,
                language,
                voice_gender,
            )
            result = self._speaking_locked()
        await self.publish({"type": "speaking_state", **result})
        return result

    async def dashboard_snapshot(self) -> dict[str, Any]:
        stopped = False
        async with self.lock:
            self._prune_presence()
            if (
                not self.dashboard_presence
                or (
                    self.speaking_state["is_speaking"]
                    and time.monotonic() - self.speaking_state["seen_at"]
                    > self.SPEAKING_TTL_SECONDS
                )
            ) and self.speaking_state["is_speaking"]:
                self._set_speaking_locked(False, 0.0, None, self.tts_language, self.tts_gender)
                stopped = True
            result = {
                "visible_dashboard_count": len(self.dashboard_presence),
                "speaking": self._speaking_locked(),
            }
        if stopped:
            await self.publish({"type": "speaking_state", **result["speaking"]})
        return result

    def _set_speaking_locked(
        self, is_speaking: bool, energy: float, source: str | None,
        language: str, voice_gender: str,
    ) -> None:
        self.speaking_state = {
            "is_speaking": is_speaking,
            "energy": max(0.0, min(1.0, energy)),
            "source": source,
            "language": language,
            "voice_gender": voice_gender,
            "updated_at": utc_now(),
            "seen_at": time.monotonic(),
        }

    def _speaking_locked(self) -> dict[str, Any]:
        return {
            key: value
            for key, value in self.speaking_state.items()
            if key != "seen_at"
        }

    async def publish(self, event: dict[str, Any]) -> None:
        for queue in tuple(self.listeners):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                try:
                    queue.get_nowait()
                    queue.put_nowait(event)
                except asyncio.QueueEmpty:
                    pass


runtime = RuntimeState()
