# Mission 09 Resource Usage Report

## Observed resources

- Running containers: **0**.
- Running inference processes: **0**.
- Local model assets: **0** Kokoro/Faster-Whisper assets found.
- Firmware build artifacts: bootloader, partitions, and ESP32 firmware only.
- Container memory/CPU: unavailable because no target containers are running.

## Intended steady state

The Compose image launches one STT and one TTS inference process. Their model
volumes are separate by capability, and the backend calls them over loopback.
Agent Zero is not currently proven to provide either capability, so no
additional inference process is justified.

Real CPU, memory, model load time, transcription latency, synthesis latency,
and audio success measurements require a configured deployment and are
**BLOCKED**.
