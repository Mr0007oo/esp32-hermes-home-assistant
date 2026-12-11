# Mission 10 Test Regression Report

## Executed commands

| Command | Result |
|---|---|
| `pytest -q tests/agentic_research tests/agent_activity tests/voice tests/test_router.py tests/integration/test_voice_pipeline.py tests/integration/test_speech_models.py` | exit 0; 21 passed, 4 skipped, 1 warning |
| `pytest -q` | exit 0; 99 passed, 4 skipped, 1 warning |
| `pytest -q tests/e2e/test_browser_workflows.py` | exit 0; 7 passed |
| `cd firmware/esp32 && pio run -e esp32dev` | exit 0; ESP32 build successful |
| temporary-template `docker compose config --quiet` | exit 0 |
| plain `docker compose config --quiet` without `.env` | exit 1; required env file absent |
| `git diff --check` | exit 0 |

## Mission 07 versus Missions 08–10

The Mission 07 count of 111 passed and 5 skipped came from the pre-decommission
test inventory. Mission 08 intentionally removed Hermes and
OpenAI-compatible-provider tests, including the live OpenAI smoke test,
Hermes approval/task tests, provider-routing tests, and Hermes capability
tests. Those are not still-required functionality.

The browser suite changed from 8 to 7 tests because the Hermes/OpenAI
capability parameter case was removed; the remaining Agent Zero case covers
the supported engine. Voice and device coverage was retained, with assertions
updated for the consolidated API.

The current 99 passed and 4 skipped baseline therefore reflects intentional
engine decommissioning, not a claim of live-service coverage. The four skips
remain opt-in live/model tests.
