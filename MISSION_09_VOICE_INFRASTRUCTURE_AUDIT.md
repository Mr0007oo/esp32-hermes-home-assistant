# Mission 09 Voice Infrastructure Audit

## Current ownership

| Capability | Current owner | Evidence |
|---|---|---|
| Faster-Whisper STT | Combined assistant image, one `faster_whisper_app:app` process | `start-services.py`, `Dockerfile` |
| Kokoro ONNX TTS | Combined assistant image, one `kokoro_app:app` process | `start-services.py`, `Dockerfile` |
| STT orchestration | Assistant backend `/api/audio/stt/raw` | `main.py` |
| TTS orchestration | Assistant backend `/api/audio/tts` | `main.py` |
| Voice configuration | Backend runtime plus persistent `voice-settings.json` | `voice_settings.py`, `voice_registry.py` |
| Audio delivery | Authenticated backend client or ESP32 request | auth dependencies and firmware |

## Agent Zero reuse decision

Agent Zero reuse is **UNVERIFIED/BLOCKED**. The selected image was not
available or running, so no operational Kokoro or Faster-Whisper endpoint,
model asset, voice configuration, streaming API, or authentication contract
could be inspected.

The safe decision is to retain exactly one existing combined STT/TTS runtime.
No second model server or duplicate model asset was created.
