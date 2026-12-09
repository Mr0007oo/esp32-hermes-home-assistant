# Engineering Log

## 2026-12-09 — Voice services, integration coverage, and release evidence

### Orientation and baseline

- Started from a clean `main` checkout and created branch
  `mission/engineering-progress`.
- Baseline suite: 64 backend tests and six browser E2E tests passed.
- Recorded host Python 3.14.2/x86_64, Docker 29.9.2, Compose 5.6.1, and
  PlatformIO 6.2.0. The Docker target is Python 3.12.
- No local `.env`, configured OpenAI/Hermes base URL and key, speech-model
  installation, or external `freellm_0007-network` was available. No
  credential value was printed or requested.

### Root causes and fixes

1. Real STT failed after a successful image build because Faster-Whisper 1.2.1
   uses PyAV's `metadata_errors` decoder argument, which PyAV 19.0.2 rejects.
   Verified PyAV 16.0.1 supports the call; pinned it and repeated real WAV and
   WebM transcription successfully.
2. STT accepted unbounded/malformed input and did not report readiness or
   initialization failures clearly. Added request-size bounds, empty/invalid
   handling, initialization synchronization/status, timeout reporting, and
   worker-scoped temporary-file cleanup.
3. Provider API-key validation assumed a minimum key length/format. Removed
   that provider-specific restriction while keeping local admin/device/MCP
   secret requirements.
4. OpenAI-compatible response and tool-call shapes were insufficiently
   validated. Added explicit malformed/empty response handling and JSON object
   checks for tool arguments; tests cover harmless multiple-tool continuation,
   provider errors, and timeouts.
5. Browser E2E exposed a mobile device-card overflow and a brittle
   invalid-login expectation. Corrected the responsive layout and assertion;
   inspected desktop/mobile/login/error/voice/approval/device screenshots.

### Implemented

- Hardened STT/TTS model loading, readiness, downloads, timeouts, and audio
  bounds; pinned the validated runtime package set.
- Added real model-backed Kokoro/Faster-Whisper tests and a Chromium fake
  microphone end-to-end test that uses a local OpenAI-compatible mock and
  real browser TTS playback.
- Added secret-backed live LLM smoke coverage that skips without credentials
  and rejects tool execution.
- Added isolated Docker health/auth/simulation smoke coverage.
- Added CI jobs for backend, browser, speech/browser pipeline, firmware,
  container smoke, and optional live LLM. Added screenshot/trace/report artifact
  uploads.
- Simplified decorative dashboard styling and corrected mobile card overflow.
- Wrote dependency, LLM and voice-pipeline reports and this release checklist.

### Verification

- `docker build --no-cache --tag esp32-hermes-home-assistant:mission-verified -f server/docker/Dockerfile .` — **PASS**.
- Rebuilt runtime reported PyAV 16.0.1 and Faster-Whisper 1.2.1 — **PASS**.
- Real model and browser integration: **3 passed in 63.11s**. Exact standalone
  WAV/WebM transcript; browser pipeline transcript similarity 0.885; real
  Kokoro response played in Chromium.
- `python3 -m pytest -q tests/test_*.py` — **86 passed**, one deprecation
  warning.
- `python3 -m pytest -q` — **94 passed, 3 skipped**, one deprecation warning;
  the skips are opt-in speech/live-provider tests without their run settings.
- `PLAYWRIGHT_ARTIFACTS_DIR=/tmp/hermes-playwright-artifacts python3 -m pytest -q tests/e2e` — **8 passed**.
- Fresh image `tests/container_smoke.py` — **PASS**.
- `pio run` in `firmware/esp32/` — **PASS**, RAM 15.1%, flash 79.2%.
- `tests/integration/test_live_llm.py` — **skipped** because live provider
  configuration is absent.
- `compileall`, `git diff --check`, and CI YAML parse — **PASS**.
- Compose config attempt — **BLOCKED**: `server/docker/.env` absent; external
  network not present. No network or production deployment was created.

### Failed attempts retained in the record

- The first real STT integration on PyAV 19.0.2 failed with the decoder
  argument incompatibility described above; it was not hidden or weakened.
- The first browser run found the login assertion mismatch and mobile overflow;
  after fixes, all eight browser tests passed.
- Compose validation using `.env.example` still failed because Compose
  references the absent service-level `server/docker/.env`; this remains an
  explicit deployment blocker.

### Remaining work

- Live LLM request and provider-backed full voice run need configured secrets.
- Exact Compose startup and preview verification need an isolated `.env` and
  the intended external network.
- GitHub Actions have not been run remotely; inspect hosted results and
  artifacts when available.
- ARM64 inference has not been tested; no hardware or production deployment
  was performed.
- After blockers clear, rerun the release regression and commit any follow-on
  preview/deployment work on `mission/engineering-progress`.
