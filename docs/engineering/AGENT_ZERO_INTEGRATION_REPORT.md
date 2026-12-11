# Agent Zero integration report

Date: 2026-12-10

## Completed

- Replaced the speculative `/api/tasks` and Bearer adapter with the source-backed
  `/api/message` and `X-API-KEY` contract.
- Connected Agent Zero to `BrainRouter` for explicit general-agent requests.
- Added one `AgentZeroService` for submission, local tracking, result retrieval,
  source URL extraction, artifact references, timeout, failure, and cancellation.
- Forwarded reliable task-boundary events to the normalized activity bus and
  existing WebSocket runtime.
- Added authenticated task submission/status/cancel and health endpoints.
- Removed the hard dependency on the external `freellm_0007-network`.

## Limitations

Upstream HTTP source does not expose a stable task-status or internal
browser/search event API. Consequently, lifecycle events are limited to
`task_started`, `task_completed`, `task_failed`, and `task_cancelled`; browser,
search, and artifact details are preserved only when returned in the result.
The upstream service must be configured with its own model/provider settings.

## Evidence

Contract tests use `httpx.MockTransport` and assert the exact endpoint,
authentication header, request payload, result/context shape, source URL, error,
timeout, and cancellation behavior. They are not live verification.
