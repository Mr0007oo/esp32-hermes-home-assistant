# Agent Zero task routing

Simple conversation and smart-home operations remain in the existing lightweight
router and Home Assistant/ESP32 tool boundary. Requests containing explicit
general-agent markers such as research, browser/search, coding, debugging,
document/report generation, source comparison, or planning are routed to the
single `AgentZeroService`.

The service owns:

1. API authentication and the upstream `/api/message` contract.
2. Local task IDs, status, result, context ID, sources, and artifacts.
3. Background execution so submission does not block the server event loop.
4. Timeout, authentication, malformed-response, failure, and cancellation
   handling.
5. Normalized activity events and dashboard WebSocket notifications.

The chat path waits for the selected task so the existing assistant UI receives
a final answer. The task endpoints also expose `202` submission, status, and
local cancellation for long-running dashboard clients. Agent Zero being
unconfigured or unavailable produces an honest 503/502 response; it is never
replaced with a fabricated success.

The classifier is deliberately conservative and is not the Mission 06
Home Assistant intent router. Device control remains owned by this application.
