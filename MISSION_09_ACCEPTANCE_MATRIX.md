# Mission 09 Acceptance Matrix

| Requirement | Classification | Evidence |
|---|---|---|
| Agent Zero real task | BLOCKED | No running image, URL, or key |
| Home Assistant real operation | BLOCKED | No running instance, token, or test entity |
| Correct backend routing | VERIFIED by tests | Agent Zero/HA router tests |
| One Kokoro runtime | PARTIALLY_VERIFIED | One process in combined image; not running live |
| One Faster-Whisper runtime | PARTIALLY_VERIFIED | One process in combined image; not running live |
| Voice request contracts | VERIFIED by tests | STT/TTS contract tests |
| Real model inference | BLOCKED | Assets unavailable |
| Browser voice playback | PARTIALLY_VERIFIED | Browser tests |
| Physical ESP32 voice | BLOCKED | No hardware |
| Agent Zero voice reuse | BLOCKED | Agent Zero image unavailable |
| Optional-service isolation | PARTIALLY_VERIFIED | Routing/error tests and Compose topology |
| Backend restart persistence | BLOCKED | Local task state remains in-memory |
| Compose startup/health | BLOCKED | Images absent locally |
| Regression suite | VERIFIED | 99 passed, 4 skipped |
| End-to-end acceptance | BLOCKED | Live services, models, and hardware unavailable |
