# Mission 09 Deployment Inventory

Audit date: 2026-12-10

## Environment evidence

| Item | Evidence | Classification |
|---|---|---|
| Docker daemon | `docker info` succeeds | AVAILABLE |
| Running containers | `docker ps -a` shows none | BLOCKED for live service tests |
| Local Agent Zero image | `agent0ai/agent-zero:latest` absent | BLOCKED |
| Local Home Assistant image | `ghcr.io/home-assistant/home-assistant:stable` absent | BLOCKED |
| Local assistant image | Current release image absent; only historical `esp32-hermes-mission04-review` exists | BLOCKED |
| Remote Agent Zero manifest | `docker manifest inspect` exit 0 | Image metadata only, not runtime evidence |
| Remote Home Assistant manifest | `docker manifest inspect` exit 0 | Image metadata only, not runtime evidence |
| Model assets in workspace | No Kokoro or Faster-Whisper model assets; only firmware binaries | BLOCKED |
| Agent Zero credentials | Empty in `.env.example`; no configured `.env` | BLOCKED |
| Home Assistant token | Empty in `.env.example`; no configured `.env` | BLOCKED |
| ESP32 hardware | No physical device evidence | BLOCKED |

## Compose topology

The assistant image contains one `start-services.py` supervisor launching:

1. one Faster-Whisper HTTP process on port 8001;
2. one Kokoro ONNX HTTP process on port 8002;
3. one assistant API on port 8000;
4. one MCP HTTP process on port 8081.

Agent Zero, Home Assistant, and SearXNG are independent optional profiles.
There are no Compose `depends_on` edges that make the assistant require either
Agent Zero or Home Assistant.

## Persistent resources

Compose declares `whisper-models`, `kokoro-models`, `voice-settings`,
`agent-zero-data`, and `home-assistant-config`. No volumes existed in the
local Docker daemon during this audit. None were removed.
