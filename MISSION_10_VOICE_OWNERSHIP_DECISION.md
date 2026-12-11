# Mission 10 Voice Ownership Decision

| Capability | Decision | Classification |
|---|---|---|
| Kokoro TTS | Retain existing combined assistant runtime | PARTIALLY_VERIFIED |
| Faster-Whisper STT | Retain existing combined assistant runtime | PARTIALLY_VERIFIED |
| TTS/STT orchestration | Assistant backend | VERIFIED_STATIC |
| Browser/ESP32 audio delivery | Assistant backend clients | PARTIALLY_VERIFIED |
| Agent Zero-owned TTS/STT | No migration | UNVERIFIED |

The fallback is retained because Agent Zero ownership could not be proven
operationally. No redundant process was intentionally introduced and no
fallback was disabled.

Final ownership must be revisited after a live Agent Zero image is inspected
and both capabilities pass direct and backend-network inference tests.
