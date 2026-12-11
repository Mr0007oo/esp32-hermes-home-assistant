# Mission 07 Test Report

Audit date: 2026-12-10

| Command | Result |
|---|---|
| `pytest -q tests/agentic_research/test_agent_zero_service.py tests/agentic_research/test_agent_zero_live.py tests/agentic_research/test_home_assistant_service.py tests/agentic_research/test_home_assistant_routing.py tests/agentic_research/test_home_assistant_live.py tests/test_router.py tests/agent_activity tests/voice` | exit 0; 28 passed, 2 skipped |
| `pytest -q tests/e2e/test_browser_workflows.py` | exit 0; 8 passed |
| `pio run -d firmware/esp32` | exit 0; ESP32 build succeeded |
| `docker compose --profile agentic --profile smarthome --profile research -f server/docker/docker-compose.yml config --quiet` | exit 0 |
| `pytest -q` | exit 0; 111 passed, 5 skipped, 1 warning |

The skipped tests are opt-in live Agent Zero/Home Assistant cases. They are
mocked or unavailable-service contract coverage, not live acceptance evidence.
No browser test proved the requested multi-route dashboard, no physical board
test was run, and no live upstream service was configured.
