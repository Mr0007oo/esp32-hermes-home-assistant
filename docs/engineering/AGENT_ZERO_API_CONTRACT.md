# Agent Zero API contract

Reviewed 2026-12-11 against upstream `agent0ai/agent-zero` tag `v2.16` at
`2b0b3a416d80638379dc575798a4174ab4d3e1d9` and the pinned linux/amd64 image
`sha256:28a9a19e3168d44d53c78fb1a6c7cf086c9e7d6d621d906660d5ec1170d065c1`.
The initialized runtime was tested in an isolated Compose project.

## Confirmed HTTP contract

The upstream source in `api/message.py` defines the synchronous UI endpoint:

- `POST /api/message`
- Authentication: browser login. In the initialized runtime, an `X-API-KEY`
  request is redirected to `/login`; this route is not the integration API.
- JSON request: `{"text": string, "context": string, "message_id": string}`.
- `context` is optional/empty for a new conversation and is reused for follow-up
  messages.
- Successful response: `{"message": string, "context": string}`.
- A configured-model failure is represented by `model_not_configured: true`.
- Invalid input and provider/runtime failures are returned as HTTP errors.

The upstream external endpoint `api/api_message.py` is the integration route
used by this project:

- `POST /api/api_message`
- Authentication: `X-API-KEY`, compared with Agent Zero's `mcp_server_token`.
- Request fields include `message`,
`context_id`, optional `attachments`, `project_name`, `agent_profile`, and
`lifetime_hours`.
- Success response: `{"context_id": string, "response": string}`.

Live acceptance verified valid-key success, invalid-key HTTP 401, a genuine
provider response, and context ID preservation through this route. The
Assistant adapter maps `context_id` back to its conversation ID.

For long-running work, the inspected source also provides:

- `POST /api/message_async` with the same message input; it returns
  `{"message": "Message received.", "context": string}` without waiting for
  the model result.
- `POST /api/poll` with `{"context": string, "log_from": number,
  "notifications_from": number, "timezone": string?}`; it returns the
  serialized Agent Zero state snapshot.
- `POST /api/stop` with `{"context": string}`; it stops the context and
  returns `stopped` plus the context ID.

`GET /api/health` is unauthenticated and reports Agent Zero health metadata.
Agent Zero's UI state is synchronized over its WebSocket handler
`ws_webui.py`; the HTTP API does not expose a documented task-status resource.
The adapter remains synchronous and sends one `/api/api_message` request per
task. Native async/poll/stop remains deferred.

## Security and lifecycle

The API key stays in the assistant backend and is never returned to browser
clients. The adapter uses bounded HTTP timeouts, maps 401/403, 400, timeout,
malformed-response, and transport failures to explicit task failures, and
preserves only public URLs and structured artifact references returned by the
upstream response. Cancellation stops the local request; the adapter does not
claim upstream cancellation because `/api/stop` is not implemented.

The API-key middleware reads `X-API-KEY` (or a JSON `api_key`) and compares it
with Agent Zero's `mcp_server_token`. In `v2.16`, that token is generated from
the persistent runtime ID plus `AUTH_LOGIN`/`AUTH_PASSWORD` and is not read
from the assistant's `AGENT_ZERO_API_KEY` variable. Agent Zero's `A0_SET_*`
settings mechanism does not override this generated token. Consequently,
setting `AGENT_ZERO_API_KEY` only in the assistant container does not
authorize the Agent Zero container.

Browser, search, terminal, skills, projects, and document work are Agent Zero
capabilities selected by the submitted prompt. Agent Zero does not expose a
stable HTTP event schema for those internal operations in the inspected source,
so this integration emits only reliable request-boundary events and documents
the limitation rather than fabricating tool progress.

The `other` custom provider is defined as LiteLLM `openai` with
`a0_api_mode: chat`. Its model preset stores `provider`, exact model `name`,
and optional `api_base`/`kwargs`; the provider key is persisted as
`API_KEY_OTHER` in Agent Zero's own `/a0/usr/.env`. These values are configured
through the isolated startup provisioner, not the assistant's
`AGENT_ZERO_API_KEY`. The provisioner writes `API_KEY_OTHER` and the model
preset into the Agent Zero persistent volume. Mission 12.2 used Codespaces
secrets for a live acceptance request; their values are not stored in this
repository.
