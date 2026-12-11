import asyncio
import pytest

from app.config import Settings
from app.state import RuntimeState
from app.tools import ToolHandlers, TOOLS


def test_simulated_device_tools_share_state():
    state = RuntimeState()
    handler = ToolHandlers(Settings.from_env(), state)

    async def run():
        led = await handler.call("set_led", {"on": True})
        fan = await handler.call("set_fan", {"on": True, "speed": 127})
        status = await handler.call("get_status", {})
        return led, fan, status

    led, fan, status = asyncio.run(run())
    assert led["led_on"] is True
    assert fan["fan_speed"] == 127
    assert status["led_on"] is True
    assert status["fan_on"] is True
    assert {tool["name"] for tool in TOOLS} == {
        "read_ultrasonic", "set_led", "set_fan", "get_status", "list_devices",
        "control_device", "set_tts_language", "ha_list_entities",
        "ha_get_state", "ha_control",
    }


def test_tts_language_switch_updates_current_voice():
    state = RuntimeState()
    handler = ToolHandlers(Settings.from_env(), state)
    result = asyncio.run(handler.call(
        "set_tts_language", {"language": "hi", "gender": "male"}
    ))
    assert result == {"language": "hi", "gender": "male"}
    assert state.tts_language == "hi"
    assert state.tts_gender == "male"


def test_fan_speed_is_bounded():
    handler = ToolHandlers(Settings.from_env(), RuntimeState())
    with pytest.raises(ValueError, match="0 to 255"):
        asyncio.run(handler.call("set_fan", {"on": True, "speed": 256}))


def test_named_device_tools_list_and_control_pca9685_channels():
    handler = ToolHandlers(Settings.from_env(), RuntimeState())

    async def run():
        devices = await handler.call("list_devices", {})
        controlled = await handler.call(
            "control_device", {"name": "Door Servo CH15", "action": "open"}
        )
        return devices, controlled

    devices, controlled = asyncio.run(run())
    assert any(item.get("channel") == 15 for item in devices["devices"])
    assert controlled["device"]["channel"] == 15
    assert controlled["device"]["current_angle"] == 90


def test_simulated_gpio_device_on_action_uses_full_pwm_by_default():
    handler = ToolHandlers(Settings.from_env(), RuntimeState())
    result = asyncio.run(handler.call(
        "control_device", {"name": "Status LED", "action": "on"}
    ))

    assert result["device"]["value"] == 255
    assert result["device"]["state"] is True


def test_named_device_tool_rejects_out_of_range_servo_angle():
    handler = ToolHandlers(Settings.from_env(), RuntimeState())
    with pytest.raises(ValueError, match="between 0 and 180"):
        asyncio.run(handler.call(
            "control_device",
            {"name": "Door Servo CH0", "action": "angle", "angle": 181},
        ))
