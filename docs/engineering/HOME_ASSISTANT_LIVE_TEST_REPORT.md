# Home Assistant live test report

Date: 2026-12-10

Status: **BLOCKED**.

No configured Home Assistant instance, long-lived access token, discoverable
entity, or physical smart-home device was available. No live operation is
claimed.

Opt-in verification:

```bash
HOME_ASSISTANT_BASE_URL=http://127.0.0.1:8123 \
HOME_ASSISTANT_TOKEN="$HOME_ASSISTANT_TOKEN" \
pytest -q tests/agentic_research/test_home_assistant_live.py
```

The live test must record health, discovered entity IDs, one reversible
allowlisted operation, and the post-operation verified state. Invalid-token,
offline, unavailable-entity, and state-mismatch cases must remain explicit
failures.
