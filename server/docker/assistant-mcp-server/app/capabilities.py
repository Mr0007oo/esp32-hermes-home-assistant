from datetime import datetime, timezone
from .config import Settings
from .state import RuntimeState

HERMES_CAPABILITIES = [
    "autonomous multi-step agent",
    "web page browsing",
    "research & report generation",
    "computer/tool orchestration",
    "ESP32 and PCA9685 smart-home control",
]
OPENAI_CAPABILITIES = [
    "generic Q&A chatbot",
    "conversational assistance",
    "TTS language switching",
    "direct ESP32 and PCA9685 device control",
]
OPENAI_INACTIVE_CAPABILITIES = [
    "web browsing",
    "computer-use agent tasks",
]
SIMULATION_CAPABILITIES = [
    "generic Q&A chatbot simulation",
    "conversational assistance simulation",
    "TTS language switching",
    "simulated ESP32 MCP hardware control, including PCA9685 devices",
]


def build_manifest(settings: Settings, state: RuntimeState) -> dict:
    connected = False
    if state.last_heartbeat:
        last = datetime.fromisoformat(state.last_heartbeat)
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        connected = (datetime.now(timezone.utc) - last).total_seconds() <= settings.heartbeat_timeout
    if settings.brain_mode == "hermes":
        allowed = HERMES_CAPABILITIES.copy()
    elif settings.brain_mode == "openai_compatible":
        allowed = OPENAI_CAPABILITIES.copy()
    else:
        allowed = SIMULATION_CAPABILITIES.copy()
    simulation_active = not connected and settings.simulation
    pca9685_present = bool(state.device_status.get("pca9685_present", False))
    hardware_state = (
        "ONLINE"
        if connected
        else "OFFLINE / SIMULATION MODE" if simulation_active else "OFFLINE"
    )
    return {
        "dashboard_title": settings.dashboard_title,
        "assistant_name": settings.assistant_name,
        "agent_persona_name": settings.agent_persona_name,
        "creator_name": settings.creator_name,
        "creator_details": settings.creator_details,
        "project_description": settings.project_description,
        "brain_mode": settings.brain_mode,
        "integrations": {
            "hermes_configured": settings.hermes_configured,
            "openai_compatible_configured": settings.openai_configured,
        },
        "allowed_capabilities": allowed,
        "inactive_capabilities": (
            OPENAI_INACTIVE_CAPABILITIES.copy()
            if settings.brain_mode == "openai_compatible"
            else []
        ),
        "esp32": {
            "connected": connected,
            "last_heartbeat": state.last_heartbeat,
            "simulation": simulation_active,
            "hardware_state": hardware_state,
            "browser_audio_available": True,
            "active_hardware_tools": (
                [
                    "ultrasonic sensor",
                    "LED lights",
                    "DC fan",
                    "I2S microphone",
                    "I2S speaker",
                    *(["PCA9685 16-channel servo driver"] if pca9685_present else []),
                ]
                if connected
                else []
            ),
            "hardware_presence": {
                "ultrasonic": connected and bool(state.device_status.get("ultrasonic_present", False)),
                "pca9685": pca9685_present,
            },
            "simulated_hardware_tools": (
                [
                    "ultrasonic sensor",
                    "LED lights",
                    "DC fan",
                    "PCA9685 16-channel door servos",
                ]
                if simulation_active
                else []
            ),
            "pin_map": {
                "ultrasonic": {"trig_gpio": 25, "echo_gpio": 26},
                "pca9685": {"sda_gpio": 21, "scl_gpio": 22, "channels": list(range(16))},
            },
        },
    }


def system_prompt(settings: Settings, state: RuntimeState) -> str:
    import json

    manifest = build_manifest(settings, state)
    return (
        f"You are {settings.agent_persona_name}, the {settings.assistant_name}. "
        f"{settings.agent_persona_prompt}\n"
        "You are additionally bound to the live capability manifest below. "
        "Always identify yourself using assistant_name and attribute creation to creator_name "
        "and creator_details. Answer capability questions only from this live manifest; "
        "never claim hardware is connected when esp32.connected is false. "
        "Only claim capabilities listed in allowed_capabilities. "
        "If a capability appears in inactive_capabilities, explicitly say it is not active. "
        "Treat hardware-control responses with status pending_approval as waiting, not completed; "
        "only report an action completed after its execution_status is completed. "
        "Describe hardware using esp32.hardware_state, and note browser audio availability "
        "when the ESP32 is offline. "
        "Live capability manifest:\n"
        + json.dumps(manifest, ensure_ascii=False, separators=(",", ":"))
    )
