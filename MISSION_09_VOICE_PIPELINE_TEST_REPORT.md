# Mission 09 Voice Pipeline Test Report

## Automated evidence

- Full Python suite: **99 passed, 4 skipped, 1 warning**, exit 0.
- Browser workflow suite: **7 passed**, exit 0.
- ESP32 firmware build: successful, exit 0.
- Focused voice/STT/TTS tests were included in the full suite and passed.
- Opt-in real speech-model tests were not run because model assets are absent.

## Pipeline classification

| Stage | Classification |
|---|---|
| Browser/ESP32 microphone transport | PARTIALLY_VERIFIED |
| Faster-Whisper request contract | VERIFIED by mocked/contract tests |
| Backend routing | VERIFIED by automated tests |
| Kokoro request contract | VERIFIED by mocked/contract tests |
| Browser WAV playback | PARTIALLY_VERIFIED by browser workflow tests |
| Physical ESP32 microphone/speaker | BLOCKED |
| Real model inference | BLOCKED |
| Sentence streaming | NOT_IMPLEMENTED |
| Priority narration/interruption/stale-audio prevention | NOT_IMPLEMENTED |

The current implementation generates a single response WAV. It does not claim
sentence streaming or priority scheduling.
