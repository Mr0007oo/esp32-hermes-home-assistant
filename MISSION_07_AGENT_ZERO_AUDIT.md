# Mission 07 Agent Zero Audit

## Verified implementation

`AgentZeroService` uses the inspected upstream contract: `POST /api/message`,
`X-API-KEY`, and `text`, `context`, and `message_id` request fields. `GET
/api/health` is used for health. `BrainRouter` routes explicit research,
browsing, coding, documentation, and analysis markers to this service.

The service records a local task ID, upstream context, result, source URLs, safe
artifact references, timeout, failure, and local cancellation states. It emits
request-boundary activity events and does not fabricate internal browser or
chain-of-thought events.

## Acceptance findings

- Contract tests passed, including authentication, payload, result, failure,
  timeout, cancellation, sources, and artifact sanitization.
- The normal `/api/chat` routing path reaches Agent Zero when configured.
- The HTTP request is synchronous upstream; the local background task does not
  prove native upstream asynchronous execution.
- Cancellation is local only. No documented upstream cancellation endpoint for
  `/api/message` was found.
- Browser/search execution is not live-verified. Returned URLs are preserved
  when present, but there is no stable upstream lifecycle event stream.

## Classification

**PARTIALLY_VERIFIED**, with live execution **BLOCKED** pending an Agent Zero
instance, API key, model provider, and an opt-in reversible task.
