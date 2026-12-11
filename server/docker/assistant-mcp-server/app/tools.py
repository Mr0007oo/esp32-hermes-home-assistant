from typing import Any, Awaitable, Callable
import httpx
from .config import Settings
from .device_registry import default_device_registry, normalize_device
from .security import redact_secrets
from .state import RuntimeState, utc_now
from .home_assistant import HomeAssistantService

TOOLS = [
    {"name": "read_ultrasonic", "description": "Read the current ultrasonic distance in centimeters.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "set_led", "description": "Turn an LED on or off and optionally set PWM brightness from 0 to 255.",
     "inputSchema": {"type": "object", "properties": {
         "on": {"type": "boolean"}, "brightness": {"type": "integer", "minimum": 0, "maximum": 255}},
                     "required": ["on"], "additionalProperties": False}},
    {"name": "set_fan", "description": "Set DC fan state and PWM speed from 0 to 255.",
     "inputSchema": {"type": "object", "properties": {
         "on": {"type": "boolean"}, "speed": {"type": "integer", "minimum": 0, "maximum": 255}},
                     "required": ["on"], "additionalProperties": False}},
    {"name": "get_status", "description": "Get the ESP32 status, connectivity, distance, LED and fan state.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "list_devices", "description": "List named ESP32 devices, GPIO pins, and PCA9685 channels.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "control_device", "description": "Control a named GPIO device or PCA9685 servo. Servo actions are open, close, or angle; GPIO actions are on, off, or set.",
     "inputSchema": {"type": "object", "properties": {
         "name": {"type": "string"},
         "action": {"type": "string", "enum": ["open", "close", "angle", "on", "off", "set"]},
         "angle": {"type": "number", "minimum": 0, "maximum": 180},
         "value": {"type": "integer", "minimum": 0, "maximum": 255}},
                     "required": ["name", "action"], "additionalProperties": False}},
    {"name": "set_tts_language", "description": "Select the TTS language and voice gender.",
     "inputSchema": {"type": "object", "properties": {
         "language": {"type": "string", "enum": ["en-US", "en-GB", "hi", "es", "fr", "ja", "zh", "it", "pt"]},
         "gender": {"type": "string", "enum": ["male", "female"]}},
                     "required": ["language"], "additionalProperties": False}},
    {"name": "ha_list_entities", "description": "List Home Assistant entities visible to this assistant.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "ha_get_state", "description": "Read one Home Assistant entity state by entity ID.",
     "inputSchema": {"type": "object", "properties": {"entity_id": {"type": "string"}},
                     "required": ["entity_id"], "additionalProperties": False}},
    {"name": "ha_control", "description": "Perform an allowlisted Home Assistant operation and verify its resulting state.",
     "inputSchema": {"type": "object", "properties": {
         "entity_id": {"type": "string"}, "service": {"type": "string"},
         "data": {"type": "object"}},
                     "required": ["entity_id", "service"], "additionalProperties": False}},
]


class ToolHandlers:
    def __init__(
        self, settings: Settings, state: RuntimeState,
        home_assistant: HomeAssistantService | None = None,
    ):
        self.settings = settings
        self.state = state
        self.approval_requester: Callable[..., Awaitable[dict]] | None = None
        self.home_assistant = home_assistant

    def set_home_assistant(self, service: HomeAssistantService) -> None:
        self.home_assistant = service

    def set_approval_requester(self, requester: Callable[..., Awaitable[dict]]) -> None:
        self.approval_requester = requester

    async def _sensitive_action(
        self,
        command: str,
        action: Callable[[], Awaitable[dict]],
    ) -> dict:
        if not self.settings.require_command_approval or self.approval_requester is None:
            return await action()
        approval = await self.approval_requester(
            task_id="hardware-control",
            command=command,
            working_context="Hardware control request submitted through an assistant tool.",
            risk_level="medium",
            on_approved=action,
        )
        return {
            "status": "pending_approval",
            "approval_id": approval["approval_id"],
            "command": approval["command"],
        }

    async def _device_request(self, path: str, payload: dict | None = None) -> dict:
        if not self.settings.esp32_base_url:
            if not self.settings.simulation:
                raise RuntimeError("ESP32_BASE_URL is not configured and simulation is disabled")
            return await self._simulate(path, payload or {})
        if not self.settings.esp32_auth_configured:
            raise RuntimeError("ESP32_API_KEY must be configured before connecting hardware")
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.request(
                "GET" if payload is None else "POST",
                f"{self.settings.esp32_base_url}{path}",
                headers={
                    "X-ESP32-Key": self.settings.esp32_api_key,
                    "X-Device-ID": self.settings.device_id,
                },
                json=payload if payload is not None else None,
            )
            response.raise_for_status()
            result = redact_secrets(response.json(), self.settings)
            if not isinstance(result, dict):
                raise RuntimeError(f"ESP32 endpoint {path} returned a non-object response")
            self.state.last_heartbeat = utc_now()
            self.state.device_status.update(result)
            await self.state.publish({
                "type": "device_status",
                "status": self.state.device_status,
                "last_heartbeat": self.state.last_heartbeat,
            })
            return result

    async def _simulate(self, path: str, payload: dict) -> dict:
        async with self.state.lock:
            device = self.state.device_status
            if path == "/api/status":
                return {"simulated": True, **device, "distance_cm": device.get("distance_cm", 42.0)}
            if path == "/api/sensor/distance":
                return {"simulated": True, "distance_cm": device.get("distance_cm", 42.0)}
            if path == "/api/led":
                device["led_on"] = bool(payload["on"])
                device["led_brightness"] = payload.get(
                    "brightness", 255 if device["led_on"] else 0
                )
                return {
                    "simulated": True,
                    "led_on": device["led_on"],
                    "led_brightness": device["led_brightness"],
                }
            if path == "/api/fan":
                device.update(fan_on=bool(payload["on"]), fan_speed=payload.get("speed", 0))
                return {"simulated": True, "fan_on": device["fan_on"], "fan_speed": device["fan_speed"]}
            if path == "/api/devices":
                devices = device.setdefault("devices", default_device_registry())
                if payload:
                    normalized = normalize_device(payload, devices)
                    devices[:] = [
                        item
                        for item in devices
                        if item.get("name") != normalized["name"]
                        and not (
                            item.get("channel") == normalized.get("channel")
                            and normalized.get("channel") is not None
                        )
                    ]
                    normalized["present"] = False
                    normalized["simulated"] = True
                    devices.append(normalized)
                return {
                    "devices": devices,
                    "ultrasonic_present": False,
                    "pca9685_present": False,
                    "i2c_gpio_pins": [21, 22],
                    "simulation": True,
                }
            if path == "/api/devices/reattach":
                device["ultrasonic_present"] = False
                device["pca9685_present"] = False
                return {
                    "reattached": False,
                    "simulation": True,
                    "ultrasonic_present": False,
                    "pca9685_present": False,
                }
            if path == "/api/devices/control":
                devices = device.setdefault("devices", default_device_registry())
                target = next(
                    (item for item in devices if item.get("name") == payload.get("name")),
                    None,
                )
                if target is None:
                    raise ValueError(f"Unknown device: {payload.get('name')}")
                action = payload.get("action")
                if target.get("type") in {"door_servo", "servo"}:
                    target["current_angle"] = (
                        target["open_angle"]
                        if action == "open"
                        else target["close_angle"]
                        if action == "close"
                        else max(0, min(180, float(payload.get("angle", 0))))
                    )
                else:
                    default_value = 255 if action == "on" else 0
                    target["value"] = max(
                        0, min(255, int(payload.get("value", default_value)))
                    )
                    target["state"] = target["value"] > 0
                target["simulated"] = True
                return {"simulated": True, "device": target}
        raise ValueError(f"Unsupported simulated device operation: {path}")

    async def list_devices(self) -> dict:
        result = await self._device_request("/api/devices")
        if self.settings.esp32_base_url and not result.get("simulation", False):
            return result
        result["simulation"] = True
        for item in result.get("devices", []):
            item["present"] = False
            item["simulated"] = True
        return result

    async def upsert_device(self, payload: dict[str, Any]) -> dict:
        devices = (await self.list_devices()).get("devices", [])
        normalized = normalize_device(payload, devices)
        if self.settings.esp32_base_url:
            return await self._device_request("/api/devices", normalized)
        return await self._device_request("/api/devices", normalized)

    async def reattach_devices(self) -> dict:
        return await self._device_request("/api/devices/reattach", {})

    async def control_device(self, payload: dict[str, Any]) -> dict:
        return await self._device_request("/api/devices/control", payload)

    async def call(self, name: str, arguments: dict[str, Any]) -> dict:
        if name.startswith("ha_"):
            if self.home_assistant is None:
                raise RuntimeError("Home Assistant integration is unavailable")
            if name == "ha_list_entities":
                return {"entities": await self.home_assistant.list_entities()}
            if name == "ha_get_state":
                entity_id = arguments.get("entity_id")
                if not isinstance(entity_id, str):
                    raise ValueError("entity_id must be a string")
                return await self.home_assistant.get_state(entity_id)
            if name == "ha_control":
                entity_id = arguments.get("entity_id")
                service = arguments.get("service")
                data = arguments.get("data", {})
                if not isinstance(entity_id, str) or not isinstance(service, str):
                    raise ValueError("entity_id and service must be strings")
                if not isinstance(data, dict):
                    raise ValueError("data must be an object")
                return await self.home_assistant.operate(entity_id, service, data)
            raise ValueError(f"Unknown Home Assistant tool: {name}")
        if name == "read_ultrasonic":
            return await self._device_request("/api/sensor/distance")
        if name == "set_led":
            if not isinstance(arguments.get("on"), bool):
                raise ValueError("on must be a boolean")
            brightness = arguments.get("brightness", 255 if arguments["on"] else 0)
            if isinstance(brightness, bool) or not isinstance(brightness, int) or not 0 <= brightness <= 255:
                raise ValueError("brightness must be an integer from 0 to 255")

            async def set_led_action() -> dict:
                return await self._device_request(
                    "/api/led", {"on": arguments["on"], "brightness": brightness}
                )

            return await self._sensitive_action(
                f"set_led(on={str(arguments['on']).lower()}, brightness={brightness})",
                set_led_action,
            )
        if name == "set_fan":
            if not isinstance(arguments.get("on"), bool):
                raise ValueError("on must be a boolean")
            requested_speed = arguments.get("speed", 180)
            if isinstance(requested_speed, bool) or not isinstance(requested_speed, int) or not 0 <= requested_speed <= 255:
                raise ValueError("speed must be an integer from 0 to 255")
            speed = arguments.get("speed", 180) if arguments["on"] else 0

            async def set_fan_action() -> dict:
                return await self._device_request(
                    "/api/fan", {"on": arguments["on"], "speed": speed}
                )

            return await self._sensitive_action(
                f"set_fan(on={str(arguments['on']).lower()}, speed={speed})",
                set_fan_action,
            )
        if name == "get_status":
            status = await self._device_request("/api/status")
            from .capabilities import build_manifest

            connection = build_manifest(self.settings, self.state)["esp32"]
            status["connected"] = connection["connected"]
            status["simulation"] = connection["simulation"]
            return status
        if name == "list_devices":
            return await self.list_devices()
        if name == "control_device":
            device_name = arguments.get("name")
            action = arguments.get("action")
            if not isinstance(device_name, str) or not device_name.strip():
                raise ValueError("name must be a non-empty string")
            if action not in {"open", "close", "angle", "on", "off", "set"}:
                raise ValueError("action must be open, close, angle, on, off, or set")
            payload: dict[str, Any] = {"name": device_name.strip(), "action": action}
            if action == "angle":
                angle = arguments.get("angle")
                if isinstance(angle, bool) or not isinstance(angle, (int, float)):
                    raise ValueError("angle action requires a number from 0 to 180")
                if not 0 <= angle <= 180:
                    raise ValueError("angle must be between 0 and 180")
                payload["angle"] = float(angle)
            if action == "set":
                value = arguments.get("value")
                if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
                    raise ValueError("set action requires an integer from 0 to 255")
                payload["value"] = value
            if action == "on" and "value" in arguments:
                value = arguments["value"]
                if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
                    raise ValueError("value must be an integer from 0 to 255")
                payload["value"] = value

            async def control_action() -> dict:
                return await self.control_device(payload)

            return await self._sensitive_action(
                f"{action} device {device_name.strip()}",
                control_action,
            )
        if name == "set_tts_language":
            language = arguments["language"]
            gender = arguments.get("gender", self.state.tts_gender)
            from .voice_registry import supported_genders
            if not isinstance(language, str):
                raise ValueError("language must be a string")
            try:
                supported = supported_genders(language)
            except ValueError as exc:
                raise ValueError(str(exc)) from exc
            if not isinstance(gender, str) or gender not in supported:
                raise ValueError(
                    f"{language} only supports verified genders: {', '.join(supported)}"
                )
            from .capabilities import build_manifest

            if build_manifest(self.settings, self.state)["esp32"]["connected"]:
                await self._device_request(
                    "/api/voice", {"language": language, "gender": gender}
                )
            self.state.tts_language = language
            self.state.tts_gender = gender
            await self.state.publish(
                {"type": "tts_selection", "language": language, "gender": gender, "timestamp": utc_now()}
            )
            return {"language": language, "gender": gender}
        raise ValueError(f"Unknown tool: {name}")
