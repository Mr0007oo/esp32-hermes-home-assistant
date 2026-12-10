# Dependency and Environment Audit

**Audit date:** 2026-12-09
**Target runtime:** Docker image, Python 3.12, Linux/amd64
**Current state:** Runtime dependencies build cleanly; Compose startup is blocked
by local deployment prerequisites. This is not a production deployment report.

## Environment inventory

| Component | Observed value |
| --- | --- |
| Development host | Linux, x86_64, Python 3.14.2 |
| Docker Engine | 29.9.2 |
| Docker Compose | v5.6.1 |
| Container Python | `python:3.12-slim` |
| Container native audio dependency | FFmpeg installed by the Dockerfile |
| PlatformIO Core | 6.2.0 |
| ESP32 platform | `espressif32@6.8.1`, `esp32dev`, Arduino |
| Frontend | Static HTML/CSS/JavaScript; no `package.json` or Node dependency install |

Use the Docker runtime as the reproducible Python environment. The host's
Python 3.14.2 is not the deployment target. FFmpeg was not available on the
host PATH; it is installed in the container and was used by the real WebM
integration test.

## Pinned container Python dependencies

The clean image build resolved the exact versions pinned in
`server/docker/requirements.txt`:

| Package | Version |
| --- | ---: |
| FastAPI | 0.166.0 |
| Uvicorn | 0.56.0 |
| HTTPX | 0.29.0 |
| Pydantic | 2.14.4 |
| MCP | 1.30.0 |
| python-multipart | 0.0.34 |
| Faster-Whisper | 1.2.1 |
| CTranslate2 | 4.9.2 |
| PyAV | 16.0.1 |
| Kokoro-ONNX | 0.6.1 |
| ONNX Runtime | 1.32.0 |
| soundfile | 0.14.0 |
| NumPy | 2.5.5 |

The Python test requirements use compatible-version ranges rather than a
fully locked test environment. PlatformIO libraries also use semver ranges.
The deployment image is pinned at the Python minor version, not by an
immutable base-image digest.

## Compatibility findings

### Faster-Whisper, CTranslate2, PyAV, and FFmpeg

The initial real audio run exposed a concrete dependency conflict:
Faster-Whisper 1.2.1 passes `metadata_errors="ignore"` to PyAV while decoding.
PyAV 19.0.2 rejected that argument, producing an STT HTTP 500 even though the
container built successfully. PyAV 16.0.1 accepts the call; pinning
`av==16.0.1` fixed the root cause.

Verification on the rebuilt Python 3.12 image:

- Faster-Whisper base model loaded and reported ready.
- The real Kokoro-generated WAV was transcribed exactly on first and repeated
  requests.
- FFmpeg converted the same recording to browser-compatible WebM/Opus; the
  decoder transcribed that recording exactly as well.
- In the latest recorded run, the first transcription took 10.71 seconds and
  the repeated request took 2.75 seconds.

This validates the Linux/amd64 runtime only. The repository has an ARM64 image
workflow, but ARM64 CTranslate2/ONNX execution was not exercised here.

### Kokoro ONNX and ONNX Runtime

The pinned Kokoro-ONNX/ONNX Runtime/NumPy/soundfile combination generated
actual, playable WAV audio. The official v1.1 model asset is 325,505,369 bytes
and its voice pack is 28,214,398 bytes. Assets are downloaded on first use and
persisted in the Compose model volume. The first synthesis includes download
and model initialization; the integration report records measured timings.

### Firmware and browser dependencies

PlatformIO uses `espressif32@6.8.1`, the `esp32dev` board, and Arduino. Its
ArduinoJson, Adafruit PWM Servo Driver, and WebSockets libraries are declared
with compatible-version ranges rather than a lock file. The firmware compiled
with PlatformIO Core 6.2.0.

The browser wrapper has no package manifest or frontend build dependencies.
Playwright and Chromium are test-only dependencies, installed by the browser
and real voice-pipeline CI jobs.

## Installation and startup verification

| Check | Result | Evidence |
| --- | --- | --- |
| Uncached Docker build and dependency install | PASS | `docker build --no-cache --tag esp32-hermes-home-assistant:mission-verified -f server/docker/Dockerfile .` |
| Runtime versions in rebuilt image | PASS | PyAV 16.0.1 and Faster-Whisper 1.2.1 |
| Combined-container health, assistant/STT/TTS liveness, isolated login and simulation capabilities | PASS | `HERMES_SMOKE_IMAGE=esp32-hermes-home-assistant:mission-verified python3 tests/container_smoke.py` |
| Actual model-backed STT/TTS and browser pipeline | PASS | `tests/integration/test_speech_models.py` and `tests/integration/test_voice_pipeline.py` |
| Compose configuration/startup | BLOCKED | `server/docker/.env` is absent and the external `freellm_0007-network` is not present |
| Host-native speech-service installation | NOT TARGETED | The host lacks FFmpeg and uses Python 3.14; the supported/tested runtime is the Python 3.12 container |

`docker compose --env-file server/docker/.env.example -f
server/docker/docker-compose.yml config -q` was attempted and fails because
Compose's service-level `env_file: .env` resolves to the missing
`server/docker/.env`. No `.env` was created, and no external network or
production resource was changed. The isolated image smoke test does not claim
to validate the external Compose network.

## Outstanding dependency/release risks

1. Supply an isolated deployment `.env` and the intended external Docker
   network, then verify the exact Compose topology and service health.
2. Exercise ARM64 builds and native inference on ARM64 before claiming
   cross-architecture speech compatibility.
3. Consider locking test and PlatformIO transitive dependencies if exact
   cross-run reproducibility is required.
4. Run the GitHub Actions workflows; local test results do not prove hosted CI
   configuration or artifact upload.
