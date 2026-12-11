# Mission 12.1 readiness report

**Mission:** ARIN-VOICE-OP-012.1

## Readiness dimensions

The `/api/agent-zero/health` implementation now distinguishes:

- `process_available`: `/api/health` succeeds
- `authentication_valid`: authenticated `/api/model_config_get` call succeeds
- `provider_configured`: chat model resolves to provider `other` with name and base URL
- model execution: not claimed here; only a live authenticated model request can verify it
- model unavailable: `model_not_configured: true` is converted to a task failure

## Startup/readiness behavior

- The Agent Zero provisioner must complete successfully before Agent Zero starts.
- The assistant refuses to use a plain fallback key when `AGENT_ZERO_API_KEY_FILE` is configured.
- Missing key files leave `brain_mode` unconfigured rather than enabling a simulation success.
- HTTP 401/403 is authentication failure, not a successful result.

## Automated evidence

- Agent Zero 401 test passed.
- Agent Zero `model_not_configured` test passed.
- Timeout test passed.
- Provisioner missing-secret test passed.
- Secret-redaction test passed.
- Full Python and browser suites passed.

## Live not verified

Live process, authentication, provider, model-request, and SearXNG checks remain unexecuted because the required provider credentials and deployment target are absent.
