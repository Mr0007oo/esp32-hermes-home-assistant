# Home Assistant API contract

Reviewed 2026-12-10 against the official Home Assistant REST and WebSocket API
documentation.

## REST contract used by this project

- `GET /api/`: unauthenticated service probe at the HTTP layer; this service
  still sends the configured bearer token.
- `GET /api/states`: returns state objects for entities visible to the token.
- `GET /api/states/{entity_id}`: returns one state object or 404.
- `GET /api/services`: returns registered domains and services.
- `POST /api/services/{domain}/{service}`: accepts JSON action data, waits for
  the action to complete, and returns changed states. A successful response is
  not treated as proof that the final entity state is correct.

Every request uses `Authorization: Bearer <long-lived-access-token>`. The token
is server-side only. Home Assistant documents 400/401/404/405/500/503 errors;
the service normalizes these into safe backend errors.

## Verification semantics

The backend reads the entity before an operation, validates its domain/service
against the capability allowlist, invokes the action, then polls the entity
state until the expected state is observed or the verification budget expires.
State-changing operations return success only after verification. Temperature,
humidity, and other read-only queries retrieve the current state without
claiming a control operation.

The REST API does not expose entity/device registry metadata. `/api/states` is
therefore the discovery contract used here. Home Assistant's WebSocket API at
`/api/websocket` supports authenticated `get_states`, `get_services`,
`subscribe_entities`, and `call_service`; it is reserved for a future
subscription/reconnection enhancement.
