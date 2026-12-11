# Mission 12.1 Agent Zero API migration report

**Mission:** ARIN-VOICE-OP-012.1

## Kept synchronous contract

The existing `/api/message` implementation remains active:

- POST JSON: `text`, `context`, `message_id`
- `X-API-KEY` authentication
- context ID preservation
- public source URL extraction
- safe artifact references

## Native lifecycle status

Native async lifecycle is **explicitly deferred**, not claimed implemented:

- `/api/message_async`: deferred
- `/api/poll`: deferred
- `/api/stop`: deferred

Local cancellation remains local request cancellation. It does not call upstream `/api/stop`, and the adapter does not claim upstream cancellation.

## Failure mapping

- 401/403: authentication failure
- 400: rejected task request
- timeout: explicit timeout failure
- malformed response: explicit integration failure
- `model_not_configured: true`: explicit model unavailable failure

## Regression evidence

The synchronous contract, authentication rejection, timeout, cancellation, source extraction, and `model_not_configured` tests pass.

## Mission 12.2 live correction

Live testing of the pinned v2.16 runtime showed that `/api/message` redirects
to the UI login route even when `X-API-KEY` is supplied. The external
`/api/api_message` endpoint is the verified key-authenticated route. The
Assistant adapter now uses that endpoint, maps `context_id` to its conversation
ID, and retains synchronous task tracking. See
`MISSION_12_2_AUTONOMOUS_TEST_REPORT.md` for live evidence. Native async/poll/
stop remains deferred.
