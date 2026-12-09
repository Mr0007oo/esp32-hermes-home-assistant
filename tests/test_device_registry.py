import asyncio

import pytest

from app.device_registry import (
    I2C_GPIO_PINS,
    PCA9685_CHANNELS,
    default_device_registry,
    normalize_device,
)
from app.state import RuntimeState
from app.tools import ToolHandlers
from app.config import Settings


def test_default_registry_has_all_pca9685_channels_and_pin_labels():
    devices = default_device_registry()
    channels = [device for device in devices if device.get("channel") is not None]

    assert tuple(device["channel"] for device in channels) == PCA9685_CHANNELS
    assert len(channels) == 16
    for channel, device in enumerate(channels):
        assert device["name"] == f"Door Servo CH{channel}"
        assert device["channel_label"] == f"CH{channel}"
        assert device["gpio_pin_numbers"] == list(I2C_GPIO_PINS)
        assert device["pin_display"] == f"CH{channel} / I2C GPIO 21/22"


def test_device_normalization_clamps_servo_channel_angles_and_pulses():
    device = normalize_device(
        {
            "name": "East Door",
            "type": "door_servo",
            "channel": 99,
            "open_angle": 200,
            "close_angle": -10,
            "current_angle": 181,
            "min_pulse": -1,
            "max_pulse": 6000,
        },
        [],
    )

    assert device["channel"] == 15
    assert device["open_angle"] == 180
    assert device["close_angle"] == 0
    assert device["current_angle"] == 180
    assert device["min_pulse"] == 0
    assert device["max_pulse"] == 4095
    assert device["pin_display"] == "CH15 / I2C GPIO 21/22"


@pytest.mark.parametrize("pin", [0, 2, 5, 12, 15, 18, 19, 21, 22, 25, 26, 34])
def test_device_normalization_rejects_reserved_or_unsafe_gpio(pin):
    with pytest.raises(ValueError, match="safe output GPIO"):
        normalize_device(
            {"name": "Unsafe", "type": "led_pwm", "gpio_pin": pin},
            [],
        )


def test_reattach_reports_simulation_probe_state():
    handler = ToolHandlers(Settings.from_env(), RuntimeState())
    result = asyncio.run(handler.reattach_devices())

    assert result["reattached"] is False
    assert result["simulation"] is True
    assert result["ultrasonic_present"] is False
    assert result["pca9685_present"] is False
