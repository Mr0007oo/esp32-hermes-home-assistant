# Mission 10 Live Deployment Report

## Result

**BLOCKED at credential/deployment preflight.**

No images were pulled, no containers were started, and no volumes were
created or changed. This preserves the Mission 08 rollback guarantees and
avoids starting services with placeholder credentials.

## Required preflight values

The following must be supplied through the local ignored
`server/docker/.env` mechanism:

- non-placeholder `ADMIN_PASSWORD`;
- at least 32 random bytes for `ADMIN_SESSION_SECRET`;
- at least 32 random bytes for `ESP32_API_KEY`;
- at least 32 random bytes for `MCP_CLIENT_API_KEY`;
- `AGENT_ZERO_BASE_URL` and `AGENT_ZERO_API_KEY`;
- `HOME_ASSISTANT_BASE_URL` and `HOME_ASSISTANT_TOKEN`;
- a selected image digest for the assistant, Agent Zero, and Home Assistant.

No secret values are recorded here.

## Validation

`docker compose ... config --quiet` with a temporary copy of the template:
exit code **0**. Plain validation without `server/docker/.env`: exit code
**1**, because the required env file is absent.
