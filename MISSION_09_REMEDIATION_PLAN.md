# Mission 09 Remediation Plan

## P0: provide live acceptance prerequisites

1. Configure an Agent Zero instance, API key, model provider, and persistent
   workspace.
2. Configure Home Assistant with a token and a reversible test entity.
3. Pull/build the assistant, Agent Zero, and Home Assistant images.
4. Provision the shared model volumes or explicitly configure approved model
   URLs.
5. Run live research, smart-home, STT, TTS, and end-to-end voice tests.

## P1: deployment reliability

1. Exercise independent Agent Zero and Home Assistant restarts.
2. Verify backend restart behavior and decide whether task/session persistence
   must move from memory to durable storage.
3. Capture container CPU, memory, startup, transcription, and synthesis
   metrics.
4. Validate authenticated WebSocket delivery and background task behavior after
   dashboard disconnect.

## P2: voice capability improvements

1. Inspect the live Agent Zero image for operational Kokoro/Faster-Whisper
   services before changing ownership.
2. If compatible services exist, migrate one capability at a time and retain
   the current fallback until acceptance passes.
3. Keep single-response WAV behavior explicitly separate from future streaming,
   priority, and interruption work.

Do not disable the current voice runtime or delete model volumes until P0 live
acceptance succeeds.
