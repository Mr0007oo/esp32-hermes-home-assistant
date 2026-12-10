# OpenAI-Compatible LLM Integration Report

**Report date:** 2026-12-09
**Status:** Mocked request-path coverage PASS; live-provider verification
BLOCKED because provider configuration is unavailable in this environment.

## Configuration and request path

`OPENAI_BASE_URL` is configured as the provider API base, with or without its
version component (for example, `https://provider.example/v1`). The router
removes trailing slashes and appends `/chat/completions`; it does not append a
second `/v1`. It sends the configured `OPENAI_MODEL` and a Bearer token from
`OPENAI_API_KEY`.

The OpenAI-compatible request timeout is 60 seconds. Responses are checked for
valid JSON, a nonempty `choices` array, an assistant message, valid content and
tool-call shapes. Empty assistant content, malformed provider payloads, and
invalid JSON tool arguments produce explicit upstream errors rather than
success-shaped fallbacks.

The local dashboard/device/MCP credentials retain their strong minimum-length
validation. Provider API keys are passed through as Bearer tokens without an
arbitrary length or provider-specific format requirement.

Hermes mode takes precedence only when both `HERMES_BASE_URL` and
`HERMES_API_KEY` are configured. Otherwise, fully configured OpenAI-compatible
credentials select OpenAI mode; without either provider, the application
reports simulation mode.

## Mocked test matrix

The focused router tests use local mocks and do not contact a provider or
change hardware.

| Case | Result |
| --- | --- |
| Simple text request, model selection, system identity instructions, endpoint and Bearer header | PASS |
| Trailing-slash/versioned base URL normalization | PASS |
| Hermes precedence when configured | PASS |
| Multiple function calls in one provider response | PASS |
| Tool results returned to the model and final assistant response | PASS |
| Invalid JSON tool arguments rejected without invoking a tool | PASS |
| Provider authentication failure (401) | PASS |
| Provider rate limiting (429) | PASS |
| Provider timeout | PASS |
| Invalid JSON, missing choices, and empty assistant response | PASS |

The tool-call cases replace tool handlers with harmless mocks. No
hardware-changing tool is executed by those tests.

The public chat endpoint accepts a single user message; it does not expose
arbitrary multi-message history. The router does support the provider's
assistant-tool-result continuation protocol within a single request.

## Live-provider smoke

`tests/integration/test_live_llm.py` provides an optional, credential-backed
text smoke test. It uses `LIVE_OPENAI_BASE_URL`, `LIVE_OPENAI_API_KEY`, and
`LIVE_OPENAI_MODEL`, rejects any attempted tool execution, and emits no
credential values. The dedicated `live-llm-smoke` GitHub Actions job maps the
corresponding repository secrets into those variables; when secrets are
unset, the test skips with a generic explanation.

In this environment, `OPENAI_BASE_URL` and `OPENAI_API_KEY` are not configured.
The smoke test was run and skipped; no live provider call was made. A configured
`OPENAI_MODEL` value alone is not sufficient. Consequently, authentication,
model availability, provider-specific tool-call behavior, actual provider
timeouts/rate limits, and live billing behavior remain unverified.

## Result

The request construction, response parsing, error mapping, and mocked tool
continuation are verified by tests. This report does **not** claim a successful
live-provider request. Configure the provider secrets in an isolated CI or
preview environment and inspect that job before treating the LLM phase as
complete.
