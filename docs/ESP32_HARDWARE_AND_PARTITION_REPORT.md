# ESP32 Hardware and Partition Report

The repository selects PlatformIO board `esp32dev` and does not declare a board revision, PSRAM, flash mode, or custom partition table. Treat the exact installed module as unverified. It is unsafe to infer a 4 MB flash, PSRAM, or OTA capacity from the board alias alone.

## Existing wiring and firmware
- I2S microphone: BCLK 27, WS 32, DIN 33.
- I2S speaker: BCLK 14, WS 13, DOUT 23.
- Ultrasonic: TRIG 25, ECHO 26.
- Status LED: 18.
- Fan PWM: 19.
- PCA9685: SDA 21, SCL 22.

The current capture is 16 kHz and 2 seconds. It needs the exact chip flash partition and ESP32 partition table before OTA changes are approved.
