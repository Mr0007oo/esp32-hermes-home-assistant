# Mission 07 Home Assistant Audit

## Verified implementation

`HomeAssistantService` centralizes health, `/api/states` discovery, state reads,
`/api/services` discovery, allowlisted service calls, input validation, entity
resolution, and post-operation state polling. `BrainRouter` recognizes the
implemented natural-language smart-home patterns and returns honest errors for
missing configuration, ambiguity, and service failure.

Allowlisted operations cover the documented light, switch, input_boolean, fan,
lock, cover, and climate capabilities. ESP32 named devices remain a separate
registry and are not treated as Home Assistant entities.

## Acceptance findings

- Mocked connection, invalid token, discovery, missing entity, unsupported
  service, operation, verification, mismatch, timeout, reconnection, and
  activity tests passed.
- A successful Home Assistant HTTP service response is not treated as proof of
  final state; the adapter polls and reports verification failure.
- Entity/device registry metadata, renaming, and continuous WebSocket state
  subscriptions are not implemented.
- No live Home Assistant instance, token, entity, or physical device was
  available.

## Classification

**PARTIALLY_VERIFIED**; live operation is **BLOCKED**.
