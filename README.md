# ESP32 Hermes Home Assistant

A modular school smart-home voice assistant starter monorepo. It combines ESP32
sensor/actuator firmware, one combined container running Faster-Whisper,
Kokoro-ONNX, the assistant API, and MCP HTTP, a browser MCP wrapper, and a Web
Serial flasher. The backend runs in simulation mode until an ESP32 is online.

## Repository map

- `firmware/esp32/` — PlatformIO Arduino firmware and flash manifest.
- `server/docker/` — Docker Compose stack and Python API/speech services.
- `web/mcp-wrapper/` — browser dashboard, chat/voice controls, and task events.
- `web/flasher/` — browser-based Web Serial firmware flasher and console.
- `tests/` — backend tests and hardware test checklist.
- `.github/workflows/` — CI, firmware release build, Docker build, and Pages.

## Quick start

1. Copy `server/docker/.env.example` to `server/docker/.env`. Replace the
   example admin password, session secret, ESP32 API key, and MCP client API
   key with unique values (the session secret and API keys must be at least 32
   characters); production startup rejects missing or example secrets, and
   rejects short session secrets and API keys.
   Set `ADMIN_COOKIE_SECURE=true` when serving over HTTPS. Add
   the exact deployed web origin to `CORS_ALLOWED_ORIGINS` when hosting the
   wrapper separately.
2. Ensure the shared network exists:
   `docker network inspect freellm_0007-network >/dev/null 2>&1 || docker network create freellm_0007-network`.
   From `server/docker/`, run `docker compose up --build` to build locally, or
   `docker compose up -d` to use the configured versioned/published image.
3. Open `http://localhost:8000/docs` for the assistant API,
   `http://localhost:8000/` for the dashboard, and
   `http://localhost:8000/api/capabilities` for live identity/capabilities.
4. Open `web/mcp-wrapper/index.html` from a local web server to use the browser
   wrapper. Log in with `ADMIN_USERNAME` and `ADMIN_PASSWORD`; HTTPS or
   localhost is required for browser microphone access. For a separately
   hosted wrapper, set the API base URL on the login screen and enable
   credentialed CORS for that exact origin.
5. Build firmware from `firmware/esp32/` with PlatformIO. Review the pin map
   and motor-driver wiring before connecting hardware.

To serve a local firmware build with the browser flasher, copy the three
PlatformIO images (`bootloader.bin`, `partitions.bin`, `firmware.bin`) into
`web/flasher/firmware/`; the Pages workflow does this automatically.

The combined server exposes the assistant/dashboard REST API on port 8000 and
the MCP Streamable HTTP service at `http://localhost:8081/mcp/`. Faster-Whisper
and Kokoro run on internal loopback ports 8001 and 8002 and are not published
to the host.
The MCP transport and REST tool calls require `MCP_CLIENT_API_KEY`; send it as
`X-MCP-Client-Key` or a Bearer token. The wrapper uses the authenticated REST
API, which avoids requiring browser-side MCP transport support. Faster Whisper
downloads its selected model on first transcription.
Kokoro downloads the official v1.1 release assets on first synthesis by
default: the 325.5 MB ONNX model and 28.2 MB voice pack. Set
`KOKORO_MODEL_URL`/`KOKORO_VOICES_URL` to alternate sources, or clear them to
require local assets. First TTS use therefore includes a model download and
initialization delay. TTS voice IDs are preferences, not promises: the service
checks the selected ONNX pack and uses a compatible fallback voice when
necessary.

## Voice and assistant configuration

See `server/docker/.env.example` for every variable and mode selection. Hermes
is considered configured only when both `HERMES_BASE_URL` and `HERMES_API_KEY`
are set; it takes precedence over OpenAI-compatible mode. Set `ESP32_BASE_URL`
to the device's address, and set the firmware's `BACKEND_URL` constant to the
assistant host reachable from the ESP32. `WHISPER_BASE_URL` and
`KOKORO_BASE_URL` default to the combined container's loopback services; change
them only when overriding that topology. Hermes task progress may be
posted to `/api/hermes/task` for browser/device streaming;
`/api/hermes/event` forwards progress to the configured Hermes `/api/events`
endpoint before broadcasting it locally. Authenticate Hermes agent hooks with
`HERMES_API_KEY`.

For OpenAI-compatible providers, set `OPENAI_BASE_URL` to the API base, with or
without its version path (for example, `https://provider.example/v1`). The
assistant appends `/chat/completions`; it does not add another `/v1`. Provider
API keys are passed through as Bearer tokens without an assumed minimum length
or provider-specific format. Local dashboard/device/MCP secrets still require
at least 32 characters. STT accepts up to `WHISPER_MAX_AUDIO_BYTES` per audio
request (25 MiB by default) and reports a 504 after
`WHISPER_REQUEST_TIMEOUT_SECONDS` (120 seconds by default); `/health` reports
model readiness separately from service liveness.

Real speech-service integration tests can be run with
`RUN_REAL_SPEECH_INTEGRATION=1 python -m pytest -q tests/integration/test_speech_models.py`.
They download the pinned Kokoro and Faster-Whisper models, synthesize a spoken
fixture, and verify WAV, repeated transcription, and browser-compatible WebM
audio. For the complete browser microphone-to-playback run, also set
`RUN_REAL_VOICE_PIPELINE=1` and include
`tests/integration/test_voice_pipeline.py`; it uses a local OpenAI-compatible
mock and does not require provider credentials. The separate optional live
provider smoke test reads `LIVE_OPENAI_BASE_URL`, `LIVE_OPENAI_API_KEY`, and
`LIVE_OPENAI_MODEL` and never runs tools. The CI workflow keeps model-backed
tests and live-provider credentials separate from fast unit tests.

Engineering evidence and remaining release blockers are recorded in
[`PROJECT_STATUS.md`](./PROJECT_STATUS.md), [`ENGINEERING_LOG.md`](./ENGINEERING_LOG.md),
and [`docs/engineering/`](./docs/engineering/).

## Authentication, approvals, and device identity

- Admin dashboard sessions are signed, eight-hour, HTTP-only cookies. Use
  `/api/auth/login`, `/api/auth/logout`, and `/api/auth/me`; admin-only REST
  controls return `401` without a valid session.
- Configure the same `ESP32_API_KEY` in the server `.env` and device portal.
  The firmware saves it and `DEVICE_ID` in NVS and sends `X-ESP32-Key` and
  `X-Device-ID` on backend requests. Heartbeats require the device key; any
  device with that key is accepted, with no device-ID allowlist.
- Sensitive assistant-driven LED and fan actions create pending approvals when
  `REQUIRE_COMMAND_APPROVAL=true`. The server dashboard and ESP32 portal show
  the exact command/context and can approve or reject it. Entries time out
  after `APPROVAL_TIMEOUT_SEC`; a hardware action runs only after approval.
- `GET /api/approvals/pending` and `POST /api/approvals/{id}/resolve` accept
  either the admin session or ESP32 API key. Hermes hooks can create approval
  requests with its configured bearer key; decisions are forwarded to
  `POST {HERMES_BASE_URL}/api/approvals/{id}/resolve`.
- `GET /api/capabilities` provides the live identity/capability manifest.
  OpenAI-compatible mode explicitly reports browsing/computer-use tools as
  inactive; hardware status distinguishes online devices from offline
  simulation, while browser microphone/speaker testing remains available.
- The browser voice console records via Web Audio/MediaRecorder, submits audio
  to Faster-Whisper, and plays Kokoro TTS replies. Spoken requests such as
  “Switch to Hindi,” “Use male voice,” and “Speak in Japanese” update the
  current selection. Each supported Kokoro language has one curated male and
  one female voice, with fallback when the loaded voice pack lacks an ID.

## Firmware and flashing

The onboard portal starts as `Hermes-Setup` when stored Wi-Fi credentials are
missing or fail (AP password: `hermes1234`). Connect to the AP and visit
`http://192.168.4.1/` to scan and save a network, device ID, and the same
`ESP32_API_KEY` configured by the backend. The API key is stored in NVS and is
not displayed in status output. Device controls, live status, and pending
approval actions are also available on the configured Wi-Fi network. The
browser flasher requires Chrome or Edge, a serial port, and a manifest
containing all images/flash addresses; browser serial access is
restricted to secure contexts (HTTPS or localhost). Update the backend URL
constant in `firmware/esp32/src/main.cpp` to the assistant host reachable on
your Wi-Fi network.

The fixed board map uses ultrasonic TRIG/ECHO on GPIO 25/26, PCA9685 SDA/SCL
on GPIO 21/22, status LED on GPIO 18, fan PWM on GPIO 19, and dedicated I2S
microphone BCLK/WS/DIN on GPIO 27/32/33 and speaker BCLK/WS/DOUT on GPIO
14/13/23. The PCA9685 registry names all
16 servo outputs (`CH0`–`CH15`) and displays each channel with its I2C GPIO
pins. Dynamic GPIO outputs are restricted to safe, unassigned GPIO 4, 16, and
17; PCA9685 channel indices are clamped to 0–15, servo angles to 0–180 degrees,
and pulse values to 0–4095. Device names and settings persist in NVS.

Both dashboards list the configured device names and pin/channel assignment.
Use **Re-attach / Re-probe** to reinitialize the ultrasonic and PCA9685
connections after reconnecting a module. Dashboard presence is reported while
the UI is open; the JARVIS ring only animates while a dashboard is open and the
server reports active TTS playback.

Use the hardware checklist in `tests/HARDWARE_CHECKLIST.md` before connecting
the motor driver or powering the ESP32 from an external supply. Never connect a
motor directly to an ESP32 GPIO.

## Development

Run backend tests from the repository root:

```sh
python -m pip install -r tests/requirements.txt
python -m pytest -q
```

Run real Chromium browser workflows (admin login, credentialed cross-origin
API calls, browser microphone/STT/TTS, capability modes, device channels,
approvals, re-probing, and dashboard-presence speaking state):

```sh
python -m pip install -r tests/e2e/requirements.txt
python -m playwright install chromium
python -m pytest -q tests/e2e
```

The E2E fixture starts an isolated test API and static wrapper on temporary
local ports, uses fake browser media devices, and does not require Docker,
ESP32 hardware, or production credentials. CI installs Chromium and runs
these tests in a separate browser-E2E job.

## Versioned multi-architecture images and deployment bundles

The Docker workflow builds the combined server image for `linux/amd64` and
`linux/arm64` (64-bit ARM/aarch64) in parallel jobs. Each architecture is first
published with an `-amd64` or `-arm64` suffix, then the manifest job publishes
the unified tag. Pushes to `main` publish `latest`, branch, and commit-SHA tags;
version tags such as `v1.2.3` publish the release version and commit-SHA tags.
A workflow-dispatch run can add a custom image tag. Image names use the
lowercase namespace `ghcr.io/mr0007oo/esp32-hermes-home-assistant`.
Successful publish runs also upload separate amd64 and arm64 `docker save`
bundles as workflow artifacts.

Set `IMAGE_TAG` in `server/docker/.env` to pin a release, for example
`IMAGE_TAG=v1.2.3`; the default `latest` follows the main branch. For a local
build, use `docker compose up --build` as above. To create a ready-to-load
archive, first configure `server/docker/.env`, then run:

```sh
cd server/docker
./build-image-bundle.sh --pull --platform linux/amd64 ./bundle-amd64.tar.gz
# Or build the images locally for the current/selected Docker platform:
./build-image-bundle.sh --build ./bundle-local.tar.gz
```

Use `--platform linux/arm64` to create an ARM64 bundle. The archive contains
the Docker image tar, `docker-compose.yml`, `.env.example`, a resolved image
list, and `DEPLOY.md`. It deliberately excludes `.env` and all credentials.
Extract it on the target machine, load `images.tar`, create and configure
`.env` from `.env.example`, then run `docker compose up -d`. Model assets are
not bundled; model volumes persist independently of container upgrades.

The unified Docker build uses `server/docker/Dockerfile` and
`server/docker/requirements.txt`. Kokoro's curated voice registry is copied
into the image at `/app/voice_selector.py`, with `PYTHONPATH=/app`, so the
voice selector import works in the combined runtime. The process runner starts
all four servers, terminates the container if one exits, and its healthcheck
probes the assistant, STT, TTS, and MCP endpoints. Firmware builds use the
`espressif32` PlatformIO platform; the release workflow uploads
the bootloader, partition table, and application images as a flashable artifact.
GitHub Pages publishes the two static browser apps under separate paths.

## Limitations and safety

This repository is an educational starter, not a certified home-automation
product. Change all example credentials, use HTTPS for remote access, and do
not expose the unauthenticated onboard ESP32 portal beyond a trusted network.
Validate GPIO assignments and motor current requirements for the specific
board/driver. Some languages and voice IDs may be absent from a given Kokoro
ONNX pack; `/voices` reports availability and `/synthesize` applies fallback.
