# Agent Zero live test report

Date: 2026-12-10

Status: **BLOCKED**.

No Agent Zero instance, API key, configured model provider, or live browser
session was available in this environment. Therefore this mission does not
claim live task, browser, search, source, artifact, or independent-restart
verification.

To run the opt-in check:

```bash
AGENT_ZERO_BASE_URL=http://127.0.0.1:5080 \
AGENT_ZERO_API_KEY="$MCP_SERVER_TOKEN" \
pytest -q tests/agentic_research/test_agent_zero_live.py
```

The live check must record the returned context ID, completed response, at least
one source URL from a research prompt, and the health response. Mocked contract
tests must never be reported as live evidence.
