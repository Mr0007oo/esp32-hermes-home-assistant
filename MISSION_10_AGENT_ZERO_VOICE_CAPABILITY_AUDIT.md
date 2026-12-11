# Mission 10 Agent Zero Voice Capability Audit

**Classification: UNVERIFIED**

The Agent Zero image was not pulled or started, so its installed packages,
skills, running processes, model assets, internal endpoints, audio formats,
voice/language support, streaming behavior, and network accessibility could
not be inspected.

The repository contains no Agent Zero-owned Kokoro or Faster-Whisper service
contract. The only evidenced inference services are the assistant image's
local processes:

- `faster_whisper_app:app` on port 8001;
- `kokoro_app:app` on port 8002.

A package or skill inspection was not substituted for operational evidence.
