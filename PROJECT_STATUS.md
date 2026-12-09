# Project Status

**Updated:** 2026-12-09
**Branch:** `mission/engineering-progress`
**Overall mission:** **BLOCKED / NOT COMPLETE** — verified software paths are
working, but required live-provider, Compose/preview-deployment and hosted-CI
evidence is unavailable. No production deployment was performed.

## Phase checklist

| Phase | State | Evidence / remaining blocker |
| --- | --- | --- |
| A — Environment and dependency audit | **BLOCKED** | Audit documented and uncached Docker build plus isolated container smoke passed. Exact Compose startup cannot be verified without `server/docker/.env` and external `freellm_0007-network`. See [DEPENDENCY_AUDIT.md](docs/engineering/DEPENDENCY_AUDIT.md). |
| B — Faster-Whisper STT | **PASS** | Real base model readiness, WAV, repeated WAV, and browser-compatible WebM/Opus transcription passed. Empty/invalid/oversize/error paths have regression tests. |
| C — Kokoro TTS | **PASS** | Real Kokoro generated a valid WAV; model/voice loaded, response content type and duration were checked, and browser playback was verified. |
| D — OpenAI-compatible LLM | **BLOCKED** | Mocked request, auth header, model, tools, continuation, provider errors and malformed responses passed. Live smoke skipped because `OPENAI_BASE_URL` and `OPENAI_API_KEY` are not configured. See [LLM_INTEGRATION_REPORT.md](docs/engineering/LLM_INTEGRATION_REPORT.md). |
| E — End-to-end voice pipeline | **BLOCKED** | Real microphone input, STT, application API, real TTS and browser playback passed through a local mocked LLM. A live provider is still required for the full acceptance criterion. See [VOICE_PIPELINE_REPORT.md](docs/engineering/VOICE_PIPELINE_REPORT.md). |
| F — Application and firmware | **PASS** | 86 backend tests, eight browser E2E tests, firmware build, and fresh-image health/auth/simulation smoke passed. Hardware behavior was exercised in simulation; no physical device was available or needed for software tests. |
| G — UI redesign | **PASS** | Responsive overflow and decorative styling issues were corrected; desktop/mobile and voice-pipeline screenshots were inspected. |
| H — Playwright browser verification | **PASS** | Eight local Chromium tests passed. Screenshot/trace capture and CI artifact upload are configured. GitHub-hosted workflow execution is not yet evidenced. |
| I — CI and deployment | **BLOCKED** | Workflow jobs are configured, but hosted Actions and preview deployment have not been run. Local Compose prerequisites are absent; no production resources were changed. |
| J — Continuous verification/reporting | **IN PROGRESS** | Audit, LLM and voice reports plus this status/log are maintained on the engineering branch. Changes remain subject to final review and commit. |

## Verified commands and outcomes

- `python3 -m pytest -q` — **94 passed, 3 skipped**, one Starlette/httpx
  deprecation warning. The skips are the two opt-in real-model modules and the
  live LLM smoke when their required environment variables are absent.
- `python3 -m pytest -q tests/test_*.py` — **86 passed**, one Starlette/httpx deprecation warning.
- `PLAYWRIGHT_ARTIFACTS_DIR=/tmp/hermes-playwright-artifacts python3 -m pytest -q tests/e2e` — **8 passed**.
- Real speech and browser pipeline in a fresh Docker image — **3 passed in 63.11s**.
- `HERMES_SMOKE_IMAGE=esp32-hermes-home-assistant:mission-verified python3 tests/container_smoke.py` — **passed**.
- `pio run` from `firmware/esp32/` — **passed** (RAM 15.1%, flash 79.2%).
- `python3 -m pytest -q -rs tests/integration/test_live_llm.py` — **1 skipped**, expected because live provider credentials are absent.
- Python compilation, `git diff --check`, and CI YAML parsing — **passed**.
- Docker Compose configuration — **blocked** by missing `server/docker/.env`; required external network is also absent.

## Release blockers and next actions

1. Provide isolated provider settings as GitHub secrets or in an authorized
   preview environment; rerun the live LLM smoke and full voice path without
   exposing credential values.
2. Provide the intended Compose `.env` and external network, then verify all
   services through the actual Compose topology.
3. Run GitHub Actions and inspect the speech/browser/firmware/container
   artifacts and results.
4. Deploy to a preview environment and verify authentication, browser behavior,
   health and logs before considering any production release.
5. After blockers clear, rerun regression tests and continue the
   verify/report/commit cycle for follow-on release work. Do not mark the
   mission complete before then.
