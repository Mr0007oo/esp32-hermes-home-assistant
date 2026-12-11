# Mission 12.1 provider configuration report

**Mission:** ARIN-VOICE-OP-012.1

## Project configuration bridge

Required Codespaces-side values:

- `AGENT_ZERO_OTHER_BASE_URL`
- `AGENT_ZERO_OTHER_MODEL`
- `AGENT_ZERO_OTHER_API_KEY`

The init provisioner validates URL format, model identifier presence, provider key presence, and placeholder markers through preflight.

## Agent Zero mapping

- Provider ID: `other`
- LiteLLM provider: `openai`
- API mode: `chat`
- Chat preset fields: exact `name`, `provider`, and `api_base`
- Secret: `/a0/usr/.env` key `API_KEY_OTHER`
- Preset path: `/a0/usr/plugins/_model_config/presets.yaml`
- Global selection: `/a0/usr/plugins/_model_config/config.json`

The provider key is not copied to browser code, API responses, logs, or assistant environment values.

## Provider reachability

No provider URL, exact model ID, or credential was provided in this mission. Therefore no `/v1/models` or `/v1/chat/completions` request was made. Provider reachability and live model execution remain blocked.

## Readiness gate

The adapter health endpoint reports provider configuration only after authenticated access to Agent Zero and inspection of the resolved `chat_model` configuration. It does not treat unauthenticated process health or a success-shaped model response as proof of provider readiness.
