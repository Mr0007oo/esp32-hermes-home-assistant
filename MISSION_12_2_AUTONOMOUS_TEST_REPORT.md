# Mission 12.2 autonomous test report

**Mission:** ARIN-VOICE-OP-012.2  
**Review date:** 2026-12-11

## Acceptance classifications

- **Live OpenAI-compatible inference:** `VERIFIED_LIVE`
- **Agent Zero and Assistant integration:** `VERIFIED_LIVE`
- **SearXNG connectivity and results:** `VERIFIED_LIVE_TEMP_CONFIG`
- **Mock provider integration:** `NOT_RUN_REAL_CREDENTIALS_AVAILABLE`
- **Native async/poll/stop:** `DEFERRED_NOT_IMPLEMENTED`
- **Full deployment readiness:** `NO-GO_PENDING_PERSISTENT_SEARXNG_JSON_CONFIGURATION`

The live model acceptance is successful. This report does not claim that the temporary test configuration is a production deployment or that Agent Zero's native async lifecycle is implemented.

## Temporary credentials

Generated uniquely for this run; names only:

- Agent Zero `AGENT_ZERO_AUTH_LOGIN` and `AGENT_ZERO_AUTH_PASSWORD`
- Agent Zero `A0_PERSISTENT_RUNTIME_ID` and source-derived `mcp_server_token`
- Assistant `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and `ADMIN_SESSION_SECRET`
- Temporary device and MCP secrets `ESP32_API_KEY` and `MCP_CLIENT_API_KEY`

The supplied Codespaces `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL` were present and used without printing their values. No fake provider key or local mock endpoint was created.

## Agent Zero startup and authentication

- Pinned v2.16 Agent Zero started and reached Docker `healthy`.
- The Assistant reached Docker `healthy` after fixing its in-container MCP port to `8081`; host port mapping remains configurable.
- Independently recomputing the v2.16 SHA-256/Base64 token from persistent runtime ID, login, and password matched the provisioned outbound key.
- Valid `X-API-KEY` on `/api/api_message` was accepted; an incorrect key returned `401`.
- An incorrect Assistant MCP key returned `401`.
- Live inspection showed `/api/message` redirects to UI login (`302`) even when given `X-API-KEY`. The adapter now uses the verified key-authenticated `/api/api_message` route and maps its `context_id` into the backend conversation ID.
- Assistant process environment did not contain Agent Zero login or provider key/model values. The provisioned outbound key file was readable but mounted read-only; a write attempt was blocked.
- Readiness reported process available, authentication valid, and provider configured.

## Live provider request

A real request passed through Agent Zero to the supplied OpenAI-compatible endpoint and returned the requested unique test marker. Agent Zero returned a context ID and did not return `model_not_configured`. A second real request passed through the Assistant task API and completed with the expected marker, a preserved context ID, and no task error.

This is live inference, not mock integration. No response body or secret value is included in this report.

## Failure handling

- Invalid Agent Zero API key: `401`.
- Invalid Assistant MCP key: `401`.
- Adapter timeout and `model_not_configured: true` failure paths: covered by regression tests.
- The integration does not treat `model_not_configured` as a completed task.
- `/api/message_async`, `/api/poll`, and `/api/stop` remain deferred; no upstream cancellation claim is made.

## SearXNG and network

- Assistant, Agent Zero, and SearXNG shared the isolated Compose network.
- Assistant resolved `agent-zero` and `searxng`; Agent Zero resolved `searxng`.
- Agent Zero's own container obtained 20 SearXNG JSON results.
- The Assistant search route returned results tagged `searxng`.

The stock SearXNG container initially returned `403` for JSON because JSON was not enabled and bot protection rejected the direct test request. For acceptance, a temporary, container-local settings file enabled JSON and disabled the limiter only in the isolated test instance. That configuration was removed at cleanup. **Persist equivalent SearXNG JSON settings (and an appropriate limiter/network policy) before relying on search in a deployment.**

## Automated verification

- Full Python suite: `116 passed, 4 skipped`.
- Browser suite: `13 passed`.
- Focused Agent Zero/provisioning/preflight suite: `15 passed`.
- Compose `config --quiet`: passed.
- Agentic preflight: passed without Home Assistant credentials.
- Combined Assistant healthcheck: exit code `0` after the MCP port correction.
- `git diff --check`: passed.

## Cleanup

- Stopped and removed all Mission 12.2 containers and its Compose network.
- Removed only the Mission 12.2 Agent Zero credential/preset volume and the two anonymous SearXNG volumes created by this run.
- Removed the temporary env files and SearXNG settings file from `/tmp`.
- Preserved the isolated Whisper, Kokoro, and voice volumes; no shared or pre-existing Agent Zero volume was removed.
- Verified no Mission 12.2 containers, credential volumes, or temporary env files remain.
- No temporary credential file was staged or committed. No commit was created.

## Final result

The supplied real provider credentials enabled successful `VERIFIED_LIVE` model inference through both Agent Zero and the Assistant backend. Mock testing was unnecessary and was not performed. Full deployment readiness remains **NO-GO** until SearXNG's JSON/limiter configuration is persisted for normal Compose startup. Native async lifecycle remains explicitly deferred.
