# Mission 12 pre-deployment gate

**Mission:** ARIN-VOICE-OP-012  
**Review date:** 2026-12-10  
**Decision:** **NO-GO**

This gate is a contract and configuration-readiness review. No deployment,
credentialed live request, Agent Zero task, provider request, or Home Assistant
request was performed.

## 1. Selected image and version

Compose currently selects:

```text
agent0ai/agent-zero:latest
```

The tag is mutable and is not pinned to the inspected upstream source tag.
Registry metadata was inspected without downloading the layers:

- observed linux/amd64 manifest digest:
  `sha256:28a9a19e3168d44d53c78fb1a6c7cf086c9e7d6d621d906660d5ec1170d065c1`
- observed image config digest:
  `sha256:59b1a995f5626cbb5805d74632ff22372752c759e98f88b2292aba7043f74a58`
- image config command: `/exe/initialize.sh $BRANCH`
- image config default: `BRANCH=main`

These observations do not prove that the mutable `latest` image contains
upstream tag `v2.16`. The image was not successfully pulled or run, and the
image digest has not been matched to a source commit. **Image verification:
BLOCKED.**

The source contract used for this review is upstream tag `v2.16`,
commit `2b0b3a416d80638379dc575798a4174ab4d3e1d9`.

## 2. Verified upstream HTTP contract

The `v2.16` source defines these handlers:

### Synchronous message

`POST /api/message`

Request JSON:

```json
{
  "text": "prompt",
  "context": "optional-existing-context-id",
  "message_id": "optional-client-message-id"
}
```

Success response:

```json
{
  "message": "agent result",
  "context": "agent-context-id"
}
```

When no model is configured, the response is success-shaped but includes
`"model_not_configured": true`; the assistant must treat that as unavailable,
not as a successful task result.

### External API message

`POST /api/api_message`

Request fields include `message`, optional `context_id`, `attachments`,
`lifetime_hours`, `project_name`, and `agent_profile`.

Success response:

```json
{
  "context_id": "agent-context-id",
  "response": "agent result"
}
```

### Native asynchronous lifecycle

- `POST /api/message_async`: accepts the message contract and returns
  `{"message":"Message received.","context":"..."}` without waiting for the
  model result.
- `POST /api/poll`: accepts `context`, `log_from`,
  `notifications_from`, and optional `timezone`; returns the Agent Zero state
  snapshot.
- `POST /api/stop`: accepts `context` and returns `message`, `context`, and
  `stopped`.

The local adapter currently uses synchronous `/api/message` and local task
tracking. It has not yet been migrated to native async polling and stop.

## 3. Authentication result

The upstream API-key middleware:

1. reads `X-API-KEY` (or JSON `api_key`);
2. obtains `get_settings()["mcp_server_token"]`;
3. compares the values exactly;
4. returns `401` for missing or invalid keys.

In `v2.16`, `mcp_server_token` is generated from the Agent Zero persistent
runtime ID plus `AUTH_LOGIN` and `AUTH_PASSWORD`. It is not read from the
assistant container's `AGENT_ZERO_API_KEY`. The `A0_SET_*` default-setting
mechanism also does not override this generated token.

Therefore:

```text
assistant AGENT_ZERO_API_KEY -> outbound X-API-KEY only
Agent Zero mcp_server_token  -> independently generated/persisted runtime key
```

The current Compose file passes no authentication configuration to the Agent
Zero container. The assistant and Agent Zero are consequently not proven to
share a key. **Authentication wiring: BLOCKED.**

No credential values were printed, stored, or committed.

## 4. Custom OpenAI-compatible provider

The inspected source defines provider `other` as:

- provider ID: `other`
- LiteLLM provider: `openai`
- Agent Zero API mode: `chat`
- model preset fields: `provider`, exact model `name`, optional `api_base`,
  and optional `kwargs`
- provider key persistence: Agent Zero's `API_KEY_OTHER` in
  `/a0/usr/.env`
- model preset persistence: Agent Zero's model-config plugin preset storage

The provider metadata marks the `other` key optional, but a configured remote
provider still requires a reachable base URL, a valid model identifier, and
whatever credential the provider requires. The project has no configured
custom-provider URL, model identifier, or provider credential. The assistant's
`AGENT_ZERO_API_KEY` is not the provider key and cannot configure this preset.

The provider's `/v1/models` and `/v1/chat/completions` endpoints were not
called because no provider URL or credential is available. **Provider
configuration and reachability: BLOCKED.**

## 5. Local adapter comparison

[`app/agent_zero.py`](/workspaces/esp32-hermes-home-assistant/server/docker/assistant-mcp-server/app/agent_zero.py)
uses the verified `/api/message` field names and `X-API-KEY` header, and
preserves the returned context. Its synchronous request behavior matches the
basic endpoint, but it does not yet use `/api/message_async`, `/api/poll`, or
`/api/stop`. The adapter must not claim native cancellation or asynchronous
upstream completion until that migration is implemented and tested against a
pinned image.

The reconciled contract is recorded in
[`AGENT_ZERO_API_CONTRACT.md`](/workspaces/esp32-hermes-home-assistant/docs/engineering/AGENT_ZERO_API_CONTRACT.md).

## 6. Network topology

Static Compose inspection confirms that `assistant`, `agent-zero`, and
`searxng` attach to the Compose `default` network. Home Assistant also joins
that network when the `smarthome` profile is enabled. Internal service URLs
are:

- assistant -> `http://agent-zero:80`
- assistant -> `http://home-assistant:8123`
- assistant/research clients -> `http://searxng:8080`

Compose syntax was verified with temporary non-secret values using:

```text
docker compose -f server/docker/docker-compose.yml --profile agentic config --quiet
```

Exit code: `0`. No containers were started, and the temporary environment file
was removed.

Network reachability remains **UNVERIFIED** until the exact image and
credentials are available.

## 7. Conditional Home Assistant prerequisites

`server/docker/preflight.py` now supports explicit profile validation:

```text
python preflight.py --env-file .env --profile agentic
python preflight.py --env-file .env --profile smarthome
python preflight.py --env-file .env --profile all
```

`agentic` requires Agent Zero URL and API key but does not require Home
Assistant values. `smarthome` requires Home Assistant URL and token.
`all` requires both. The legacy `--allow-unconfigured-integrations` flag
remains supported as an alias for `--profile none`.

Automated evidence:

- `pytest -q tests/test_preflight.py`: `6 passed`
- Agent Zero-only values without HA credentials: passed
- Smarthome profile without HA token: correctly failed
- Profile `none` with both integrations absent: passed

## 8. Missing prerequisites and decision

The gate remains **NO-GO** until all of the following are resolved:

1. Pin the Agent Zero image to a digest or a verified immutable tag and match
   it to the inspected API source.
2. Establish a supported, non-interactive way to make the assistant's
   outbound key equal Agent Zero's `mcp_server_token`, or replace the
   integration key with a documented provisioned token.
3. Configure and persist the `other` provider's exact base URL, model
   identifier, and provider credential inside Agent Zero.
4. Verify Agent Zero can reach the provider over the intended Docker network.
5. Add a startup/health readiness failure for missing model-provider
   configuration so unavailable Agent Zero cannot appear as a simulated
   success.
6. Only then run live `/api/health`, authenticated message, async poll/stop,
   browser/search, source-URL, and artifact tests.

No live integration is marked verified. The current result is:

| Area | Classification |
|---|---|
| Source API contract at upstream `v2.16` | `VERIFIED_STATIC` |
| Local adapter field/header comparison | `VERIFIED_STATIC` |
| Compose profile/network topology | `VERIFIED_STATIC` |
| Profile-aware preflight | `VERIFIED_AUTOMATED` |
| Mutable image to source-version match | `BLOCKED` |
| Agent Zero authentication | `BLOCKED` |
| Custom provider configuration | `BLOCKED` |
| Docker network reachability | `UNVERIFIED` |
| Live Agent Zero task execution | `UNVERIFIED` |
| Live Home Assistant operation | `UNVERIFIED` |
