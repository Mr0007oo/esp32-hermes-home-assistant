# Mission 07 Acceptance Matrix

| Capability | Classification | Evidence |
|---|---|---|
| Mission 01–02 baseline/architecture | PARTIALLY_VERIFIED | Existing audit and current regression suite; no complete live hardware acceptance |
| Mission 03 voice/ESP32 foundation | PARTIALLY_VERIFIED | ESP32 build succeeds; physical microphone, speaker, Wi-Fi, and audio loop are untested |
| Mission 04 dashboard/services | PARTIALLY_VERIFIED | Root dashboard and browser workflow tests pass; required multi-route dashboard is absent |
| Mission 05 Agent Zero | PARTIALLY_VERIFIED | Source-backed contract and mocked lifecycle tests pass; live service unavailable |
| Mission 06 Home Assistant | PARTIALLY_VERIFIED | Mocked REST/routing/state verification tests pass; live instance/token unavailable |
| Agent Zero real execution | BLOCKED | No configured upstream service or credentials |
| Home Assistant real operation | BLOCKED | No configured instance, token, or reversible test entity |
| Combined Agent Zero + Home Assistant coordination | NOT_IMPLEMENTED | Router selects a single path |
| Activity event delivery | PARTIALLY_VERIFIED | Bus/unit tests and WebSocket implementation exist; live authenticated browser event capture not performed |
| Priority TTS, sentence streaming, interruption | NOT_IMPLEMENTED | `/api/audio/tts` returns one final audio response |
| Dashboard required routes | NOT_IMPLEMENTED | Only `/`, `/wrapper.js`, and separate static files are present |
| ESP32 firmware compilation | VERIFIED | `pio run -d firmware/esp32`, exit 0; memory report emitted |
| ESP32 physical operation | BLOCKED | No board or hardware test |
| Compose configuration | VERIFIED | Profiled `docker compose config --quiet`, exit 0 |
| End-to-end user acceptance readiness | FAILED | Critical live and route/TTS gaps remain |
