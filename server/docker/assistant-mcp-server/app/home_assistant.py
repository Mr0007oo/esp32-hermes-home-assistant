from __future__ import annotations

import asyncio
import re
import uuid
from typing import Any

import httpx

from .activity import ActivityEvent, ActivityEventBus
from .state import RuntimeState, utc_now


class HomeAssistantError(RuntimeError):
    """Safe error raised for an unavailable or rejected Home Assistant operation."""


class EntityNotFoundError(HomeAssistantError):
    pass


class AmbiguousEntityError(HomeAssistantError):
    def __init__(self, candidates: list[dict[str, Any]]) -> None:
        self.candidates = candidates
        super().__init__("More than one Home Assistant entity matches that target")


ALLOWED_SERVICES = {
    "light": {"turn_on", "turn_off", "toggle"},
    "switch": {"turn_on", "turn_off", "toggle"},
    "fan": {"turn_on", "turn_off", "toggle", "set_percentage"},
    "input_boolean": {"turn_on", "turn_off", "toggle"},
    "lock": {"lock", "unlock"},
    "cover": {"open_cover", "close_cover", "stop_cover"},
    "climate": {"set_temperature", "set_hvac_mode"},
}
STATEFUL_DOMAINS = set(ALLOWED_SERVICES)
TARGET_WORDS = re.compile(r"\b(?:the|my|a|an)\b", re.IGNORECASE)


class HomeAssistantService:
    def __init__(
        self,
        base_url: str,
        token: str,
        activity_bus: ActivityEventBus,
        runtime: RuntimeState,
        timeout_seconds: float = 20,
        verify_attempts: int = 5,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.activity_bus = activity_bus
        self.runtime = runtime
        self.timeout_seconds = timeout_seconds
        self.verify_attempts = max(1, verify_attempts)

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.token)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        if not self.configured:
            raise HomeAssistantError(
                "Home Assistant is not configured; set HOME_ASSISTANT_BASE_URL and HOME_ASSISTANT_TOKEN"
            )
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.request(
                    method, f"{self.base_url}{path}", headers=self._headers(), **kwargs
                )
                if response.status_code in {401, 403}:
                    raise HomeAssistantError("Home Assistant rejected authentication")
                if response.status_code == 404:
                    raise EntityNotFoundError("Home Assistant entity or endpoint was not found")
                response.raise_for_status()
                return response.json()
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise HomeAssistantError("Home Assistant request timed out") from exc
        except httpx.HTTPError as exc:
            raise HomeAssistantError("Home Assistant is unavailable") from exc
        except ValueError as exc:
            raise HomeAssistantError("Home Assistant returned invalid JSON") from exc

    async def health(self) -> dict[str, Any]:
        if not self.configured:
            return {"configured": False, "available": False}
        try:
            data = await self._request("GET", "/api/")
            if not isinstance(data, dict):
                raise HomeAssistantError("Home Assistant returned invalid health data")
            return {"configured": True, "available": True, "message": data.get("message")}
        except HomeAssistantError as exc:
            return {"configured": True, "available": False, "error": str(exc)}

    async def list_entities(self) -> list[dict[str, Any]]:
        data = await self._request("GET", "/api/states")
        if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
            raise HomeAssistantError("Home Assistant returned invalid entity discovery data")
        return [self._public_entity(item) for item in data]

    async def get_state(self, entity_id: str) -> dict[str, Any]:
        _validate_entity_id(entity_id)
        data = await self._request("GET", f"/api/states/{entity_id}")
        if not isinstance(data, dict):
            raise HomeAssistantError("Home Assistant returned an invalid entity state")
        return self._public_entity(data)

    async def list_services(self) -> dict[str, Any]:
        data = await self._request("GET", "/api/services")
        if not isinstance(data, list):
            raise HomeAssistantError("Home Assistant returned invalid service data")
        return {
            str(item.get("domain")): list(item.get("services", {}).keys())
            if isinstance(item.get("services"), dict)
            else []
            for item in data
            if isinstance(item, dict) and isinstance(item.get("domain"), str)
        }

    async def resolve_entity(self, target: str) -> dict[str, Any]:
        normalized = _normalize_target(target)
        entities = await self.list_entities()
        exact = [item for item in entities if item["entity_id"].lower() == normalized]
        if exact:
            return exact[0]
        matches = [
            item for item in entities
            if normalized in item["friendly_name"].lower()
            or normalized in item["entity_id"].lower()
        ]
        if not matches:
            raise EntityNotFoundError(f"No Home Assistant entity matches '{target.strip()}'")
        if len(matches) > 1:
            raise AmbiguousEntityError(matches[:5])
        return matches[0]

    async def operate(
        self,
        entity_id: str,
        service: str,
        data: dict[str, Any] | None = None,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        entity = await self.get_state(entity_id)
        if not entity["available"]:
            raise HomeAssistantError(f"Home Assistant entity '{entity_id}' is unavailable")
        domain = entity_id.split(".", 1)[0]
        if service not in ALLOWED_SERVICES.get(domain, set()):
            raise HomeAssistantError(
                f"Home Assistant operation '{domain}.{service}' is not allowed"
            )
        operation_data = data or {}
        _validate_service_data(service, operation_data)
        task_id = task_id or str(uuid.uuid4())
        await self._emit(task_id, "device_command_received", "Home Assistant command received", entity)
        await self._emit(task_id, "entity_resolved", "Home Assistant entity resolved", entity)
        await self._emit(task_id, "device_operation_started", f"Starting {domain}.{service}", entity)
        payload = {"entity_id": entity_id, **operation_data}
        try:
            response = await self._request(
                "POST", f"/api/services/{domain}/{service}", json=payload
            )
        except HomeAssistantError as exc:
            await self._emit(task_id, "device_operation_failed", str(exc), entity, False)
            raise
        verified = await self._verify_state(entity_id, service, entity["state"], operation_data)
        if not verified["verified"]:
            await self._emit(
                task_id, "device_operation_failed", "Home Assistant state verification failed",
                verified["state"], False,
            )
            raise HomeAssistantError("Home Assistant accepted the operation but state did not verify")
        await self._emit(task_id, "device_operation_completed", "Home Assistant operation completed", verified["state"], True)
        await self._emit(task_id, "device_state_verified", "Home Assistant state verified", verified["state"], True)
        return {"entity": verified["state"], "service": service, "response": response, "verified": True}

    async def _verify_state(
        self, entity_id: str, service: str, before: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        expected = {
            "turn_on": "on", "turn_off": "off", "lock": "locked",
            "unlock": "unlocked", "open_cover": "open", "close_cover": "closed",
        }.get(service)
        attribute_name = {
            "set_temperature": "temperature",
            "set_hvac_mode": "hvac_mode",
            "set_percentage": "percentage",
        }.get(service)
        expected_attribute = data.get(
            "temperature" if service == "set_temperature"
            else "hvac_mode" if service == "set_hvac_mode"
            else "percentage"
        )
        if expected is None and attribute_name is None:
            state = await self.get_state(entity_id)
            return {"verified": True, "state": state}
        if service == "toggle":
            expected = "off" if before == "on" else "on"
        last_state: dict[str, Any] = {}
        for attempt in range(self.verify_attempts):
            last_state = await self.get_state(entity_id)
            if (
                expected is not None and last_state["state"] == expected
            ) or (
                attribute_name is not None
                and expected_attribute is not None
                and last_state["attributes"].get(attribute_name) == expected_attribute
            ):
                return {"verified": True, "state": last_state}
            if attempt + 1 < self.verify_attempts:
                await asyncio.sleep(min(0.1 * (attempt + 1), 0.5))
        return {"verified": False, "state": last_state}

    async def handle_command(self, message: str, task_id: str | None = None) -> dict[str, Any] | None:
        parsed = _parse_command(message)
        if parsed is None:
            return None
        entity = await self.resolve_entity(parsed["target"])
        if parsed["kind"] == "state":
            return {"reply": f"{entity['friendly_name']} is {entity['state']}.", "entity": entity}
        result = await self.operate(
            entity["entity_id"], parsed["service"], parsed.get("data"), task_id
        )
        state = result["entity"]
        return {
            "reply": f"{entity['friendly_name']} is now {state['state']}.",
            "entity": state,
            "operation": result,
        }

    async def _emit(
        self, task_id: str, event_type: str, status: str, entity: dict[str, Any],
        success: bool | None = None,
    ) -> None:
        event = await self.activity_bus.emit(ActivityEvent(
            event_type=event_type,
            task_id=task_id,
            conversation_id="",
            status_text=status,
            timestamp=utc_now(),
            success=success,
            metadata={"entity_id": entity.get("entity_id"), "domain": entity.get("domain")},
        ))
        await self.runtime.publish({
            "type": "home_assistant_activity",
            "event": event,
        })

    @staticmethod
    def _public_entity(entity: dict[str, Any]) -> dict[str, Any]:
        entity_id = entity.get("entity_id")
        attributes = entity.get("attributes", {})
        if not isinstance(entity_id, str) or not isinstance(attributes, dict):
            raise HomeAssistantError("Home Assistant returned malformed entity data")
        return {
            "entity_id": entity_id,
            "domain": entity_id.split(".", 1)[0] if "." in entity_id else "",
            "state": entity.get("state"),
            "friendly_name": str(attributes.get("friendly_name") or entity_id),
            "attributes": attributes,
            "supported_services": sorted(ALLOWED_SERVICES.get(
                entity_id.split(".", 1)[0], set()
            )),
            "available": entity.get("state") not in {"unavailable", "unknown"},
            "last_changed": entity.get("last_changed"),
            "last_updated": entity.get("last_updated"),
        }


def _validate_entity_id(entity_id: str) -> None:
    if not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", entity_id):
        raise HomeAssistantError("Invalid Home Assistant entity ID")


def _validate_service_data(service: str, data: dict[str, Any]) -> None:
    allowed = {
        "turn_on": {"brightness", "brightness_pct", "color_temp"},
        "turn_off": set(),
        "toggle": set(),
        "set_percentage": {"percentage"},
        "set_temperature": {"temperature"},
        "set_hvac_mode": {"hvac_mode"},
        "lock": set(),
        "unlock": set(),
        "open_cover": set(),
        "close_cover": set(),
        "stop_cover": set(),
    }.get(service)
    if allowed is None or any(key not in allowed for key in data):
        raise HomeAssistantError(f"Unsupported data for Home Assistant operation '{service}'")
    if "brightness_pct" in data and (
        isinstance(data["brightness_pct"], bool)
        or not isinstance(data["brightness_pct"], (int, float))
        or not 0 <= data["brightness_pct"] <= 100
    ):
        raise HomeAssistantError("brightness_pct must be between 0 and 100")
    if "percentage" in data and (
        isinstance(data["percentage"], bool)
        or not isinstance(data["percentage"], (int, float))
        or not 0 <= data["percentage"] <= 100
    ):
        raise HomeAssistantError("percentage must be between 0 and 100")
    if "temperature" in data and (
        isinstance(data["temperature"], bool)
        or not isinstance(data["temperature"], (int, float))
        or not -50 <= data["temperature"] <= 100
    ):
        raise HomeAssistantError("temperature must be between -50 and 100")
    if "hvac_mode" in data and (
        not isinstance(data["hvac_mode"], str)
        or data["hvac_mode"] not in {"off", "heat", "cool", "auto", "fan_only", "dry"}
    ):
        raise HomeAssistantError("Unsupported HVAC mode")


def _normalize_target(target: str) -> str:
    return TARGET_WORDS.sub(" ", target.strip().lower()).strip()


def _parse_command(message: str) -> dict[str, Any] | None:
    text = message.strip()
    lowered = text.lower()
    match = re.match(r"^(?:please\s+)?turn\s+(on|off)\s+(.+)$", lowered)
    if match:
        return {"kind": "operation", "service": f"turn_{match.group(1)}", "target": match.group(2)}
    match = re.match(r"^(?:please\s+)?toggle\s+(.+)$", lowered)
    if match:
        return {"kind": "operation", "service": "toggle", "target": match.group(1)}
    match = re.match(r"^(?:is|what(?:'s| is))\s+(.+?)\s+(?:on|off|open|closed|locked|unlocked)\??$", lowered)
    if match:
        return {"kind": "state", "target": match.group(1)}
    match = re.match(r"^(?:is|what(?:'s| is))\s+(?:the\s+)?state\s+of\s+(.+)\??$", lowered)
    if match:
        return {"kind": "state", "target": match.group(1)}
    if "temperature" in lowered or "humidity" in lowered:
        measurement = "temperature" if "temperature" in lowered else "humidity"
        target_match = re.search(
            rf"(?:\bin\b|\bfor\b)\s+(?:the\s+)?(.+?)\??$", lowered
        )
        target = target_match.group(1) if target_match else ""
        return {"kind": "state", "target": f"{target} {measurement}".strip()}
    return None
