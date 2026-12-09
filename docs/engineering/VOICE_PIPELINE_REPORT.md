# Voice Pipeline Integration Report

**Run date:** 2026-12-09
**Overall result:** Model-backed browser pipeline PASS with a local mocked LLM;
live LLM and deployment remain blocked.

## Test path and evidence

The integration test synthesized speech with the real Kokoro model, supplied
the WAV to Chromium's fake microphone, recorded it through the dashboard,
transcribed it with the real Faster-Whisper base model, routed the transcript
through the authenticated application API to a local OpenAI-compatible mock,
generated a real Kokoro response, and verified browser audio playback.
No prompt was typed into the chat box. The ESP32 remained in simulation mode;
no physical device or hardware-changing tool was used.

This path is repeatable with:

```sh
RUN_REAL_SPEECH_INTEGRATION=1 \
RUN_REAL_VOICE_PIPELINE=1 \
python -m pytest -q -s \
  tests/integration/test_speech_models.py \
  tests/integration/test_voice_pipeline.py
```

The Docker image used for this run was freshly rebuilt with PyAV 16.0.1. All
three model-backed tests passed in 63.11 seconds.

## Results

### Standalone speech-model verification

- Kokoro generated a nonempty 2.70-second WAV using voice `af_heart`.
- Cold synthesis request: 6.33 seconds.
- Faster-Whisper base transcribed the fixture
  “Hello Hermes, turn on the living room light.” exactly as spoken.
- First transcription request: 10.71 seconds; repeated request: 2.75 seconds.
- FFmpeg encoded the browser-compatible `audio/webm;codecs=opus` fixture, which
  Faster-Whisper also transcribed exactly.
- The test checked readiness before model initialization and after loading.

### Browser voice pipeline

| Stage | Observed result |
| --- | --- |
| Input speech | Kokoro-generated WAV supplied to Chromium fake microphone; no typed prompt |
| Expected input | “Hello Hermes, tell me your name and what you can do.” |
| STT transcript | “Hello Hermes. Tell me your name and what you can do. Hello Hermes.” |
| Normalized transcript similarity | 0.885 |
| Selected brain mode | `openai_compatible` |
| LLM | Local OpenAI-compatible mock, not a live provider |
| Assistant response | “I am Hermes, your home assistant. I can answer questions and describe device status; hardware actions remain subject to approval.” |
| TTS | Real Kokoro WAV, `audio/wav`, voice `af_heart`, 8.44 seconds |
| Browser playback | Started; media ready state 4; 0.48 seconds elapsed at assertion |
| Measured pipeline interval | 18.47 seconds |

The trailing repeated “Hello Hermes” reflects the continuous fake-microphone
input in Chromium. The transcript passed the similarity threshold; it was not
silently replaced with typed text.

## Artifacts and limitations

The local run produced:

- `/tmp/hermes-speech-results-o9vgaiue/voice-pipeline-input.wav`
- `/tmp/hermes-speech-results-o9vgaiue/voice-pipeline-response.wav`
- `/tmp/hermes-speech-results-o9vgaiue/voice-pipeline-browser.png`
- `/tmp/hermes-speech-results-o9vgaiue/voice-pipeline-report.json`
- `/tmp/hermes-speech-results-o9vgaiue/speech-integration-report.json`

The screenshot was opened and visually inspected. It showed the authenticated
dashboard, explicit offline/simulation hardware state, live transcript,
assistant response, and active audio player. These files are local test
artifacts and are not committed. CI is configured to upload speech reports and
browser evidence as workflow artifacts.

The end-to-end request used a local mock because live OpenAI-compatible
credentials were not available. This proves the microphone/STT/API/TTS/browser
path, not that a real provider accepted the request. Live-provider verification
and preview deployment remain blockers.
