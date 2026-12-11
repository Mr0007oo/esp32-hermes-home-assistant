# Mission 10 Acceptance Matrix

| Capability | Classification | Evidence |
|---|---|---|
| Deployment baseline | VERIFIED_STATIC | Host/Docker inspection |
| Credential preflight | BLOCKED | No `.env`; placeholders/empty service credentials |
| Agent Zero deployment | BLOCKED | No image/container/key |
| Agent Zero live task | BLOCKED | No live instance |
| Home Assistant deployment | BLOCKED | No image/container/token |
| Home Assistant live operation | BLOCKED | No test entity |
| Backend routing | VERIFIED_STATIC | Router and focused tests |
| Agent Zero voice ownership | UNVERIFIED | Image not deployed |
| Kokoro fallback ownership | PARTIALLY_VERIFIED | Static process topology/tests |
| Faster-Whisper fallback ownership | PARTIALLY_VERIFIED | Static process topology/tests |
| Live STT/TTS inference | BLOCKED | No model assets/runtime |
| End-to-end voice | BLOCKED | Live services and hardware absent |
| Dashboard root console | PARTIALLY_VERIFIED | 7 browser tests |
| Required standalone dashboard routes | FAILED | Routes/pages absent |
| ESP32 firmware compilation | VERIFIED_STATIC | PlatformIO exit 0 |
| Physical ESP32 behavior | BLOCKED | No hardware |
| Regression suite | VERIFIED_STATIC | 99 passed, 4 skipped |
| Compose startup/health | BLOCKED | No deployment credentials/images |
| Service resilience | BLOCKED | No running services |
| Mission 10 acceptance | BLOCKED | Live acceptance gate not met |
