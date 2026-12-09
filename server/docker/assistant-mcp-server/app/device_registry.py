from typing import Any

DEVICE_TYPES = {
    "door_servo",
    "servo",
    "led_pwm",
    "relay_switch",
    "dc_motor_pwm",
}
SAFE_DYNAMIC_GPIO_PINS = {4, 16, 17}
I2C_GPIO_PINS = (21, 22)
PCA9685_CHANNELS = tuple(range(16))
STATIC_DEVICE_PINS = {
    "ultrasonic_trig": 25,
    "ultrasonic_echo": 26,
    "status_led": 18,
    "dc_fan": 19,
    "microphone_bclk": 27,
    "microphone_ws": 32,
    "microphone_data": 33,
    "speaker_bclk": 14,
    "speaker_ws": 13,
    "speaker_data": 23,
    "pca9685_sda": 21,
    "pca9685_scl": 22,
}


def default_device_registry() -> list[dict[str, Any]]:
    devices = [
        {
            "name": "Ultrasonic Sensor",
            "type": "ultrasonic_sensor",
            "gpio_pin_numbers": [25, 26],
            "pin_display": "TRIG GPIO 25 / ECHO GPIO 26",
            "present": False,
        },
        {
            "name": "Status LED",
            "type": "led_pwm",
            "gpio_pin": 18,
            "gpio_pin_numbers": [18],
            "pin_display": "GPIO 18",
            "present": True,
            "value": 0,
        },
        {
            "name": "DC Fan",
            "type": "dc_motor_pwm",
            "gpio_pin": 19,
            "gpio_pin_numbers": [19],
            "pin_display": "GPIO 19",
            "present": True,
            "value": 0,
        },
        {
            "name": "I2S Microphone",
            "type": "i2s_microphone",
            "gpio_pin_numbers": [27, 32, 33],
            "pin_display": "BCLK GPIO 27 / WS GPIO 32 / DIN GPIO 33",
            "present": False,
        },
        {
            "name": "I2S Speaker",
            "type": "i2s_speaker",
            "gpio_pin_numbers": [14, 13, 23],
            "pin_display": "BCLK GPIO 14 / WS GPIO 13 / DOUT GPIO 23",
            "present": False,
        },
    ]
    for channel in PCA9685_CHANNELS:
        devices.append(
            {
                "name": f"Door Servo CH{channel}",
                "type": "door_servo",
                "channel": channel,
                "channel_label": f"CH{channel}",
                "gpio_pin_numbers": list(I2C_GPIO_PINS),
                "pin_display": f"CH{channel} / I2C GPIO 21/22",
                "open_angle": 90,
                "close_angle": 0,
                "current_angle": 0,
                "min_pulse": 110,
                "max_pulse": 510,
                "present": False,
            }
        )
    return devices


def normalize_device(
    payload: dict[str, Any], existing: list[dict[str, Any]]
) -> dict[str, Any]:
    name = payload.get("name")
    device_type = payload.get("type")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 40:
        raise ValueError("name must contain 1 to 40 characters")
    if device_type not in DEVICE_TYPES:
        raise ValueError(f"type must be one of {', '.join(sorted(DEVICE_TYPES))}")

    device: dict[str, Any] = {"name": name.strip(), "type": device_type}
    if device_type in {"door_servo", "servo"}:
        channel = payload.get("channel")
        if isinstance(channel, bool) or not isinstance(channel, int):
            raise ValueError("channel must be an integer")
        channel = max(0, min(15, channel))
        pulse_min = _clamped_int(payload.get("min_pulse", 110), "min_pulse", 0, 4095)
        pulse_max = _clamped_int(payload.get("max_pulse", 510), "max_pulse", 1, 4095)
        if pulse_min >= pulse_max:
            raise ValueError("min_pulse must be lower than max_pulse")
        device.update(
            channel=channel,
            channel_label=f"CH{channel}",
            gpio_pin_numbers=list(I2C_GPIO_PINS),
            pin_display=f"CH{channel} / I2C GPIO 21/22",
            open_angle=_clamped_number(payload.get("open_angle", 90), "open_angle", 0, 180),
            close_angle=_clamped_number(payload.get("close_angle", 0), "close_angle", 0, 180),
            current_angle=_clamped_number(payload.get("current_angle", 0), "current_angle", 0, 180),
            min_pulse=pulse_min,
            max_pulse=pulse_max,
            present=any(
                item.get("type") == "pca9685_state" and item.get("present")
                for item in existing
            ),
        )
        return device

    pin = payload.get("gpio_pin")
    if isinstance(pin, bool) or not isinstance(pin, int) or pin not in SAFE_DYNAMIC_GPIO_PINS:
        raise ValueError("gpio_pin must be an available safe output GPIO (4, 16, or 17)")
    if any(
        item.get("gpio_pin") == pin and item.get("name") != device["name"]
        for item in existing
    ):
        raise ValueError(f"GPIO {pin} is already assigned")
    device.update(
        gpio_pin=pin,
        gpio_pin_numbers=[pin],
        pin_display=f"GPIO {pin}",
        present=True,
        value=max(0, min(255, int(payload.get("value", 0)))),
    )
    return device


def _clamped_int(value: Any, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    return max(minimum, min(maximum, value))


def _clamped_number(value: Any, name: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    return max(minimum, min(maximum, float(value)))

