# Mission 07 ESP32 Audit

## Build evidence

Command:

```text
pio run -d firmware/esp32
```

Exit code: 0. Target `esp32dev`, Arduino framework, Espressif 32 platform
6.8.1. Reported usage was 49,368/327,680 bytes RAM (15.1%) and
1,038,629/1,310,720 bytes application flash (79.2%).

## Source evidence

The firmware configures I2S microphone pins 27/32/33 and speaker pins
14/13/23, captures 16 kHz audio, posts STT audio to the backend, posts chat
requests, and retrieves TTS audio. It has Wi-Fi connection attempts,
heartbeat/task polling, device identity/preferences, and a local WebServer and
WebSocket server.

## Limits

The build does not prove a selected physical board, microphone capture,
speaker playback, push-to-talk behavior, Wi-Fi recovery, backend
authentication, registration, OTA, or partition behavior on hardware. No OTA
implementation was found in the inspected source.

## Classification

Compilation is **VERIFIED**. Operational firmware and physical audio are
**BLOCKED** pending hardware validation.
