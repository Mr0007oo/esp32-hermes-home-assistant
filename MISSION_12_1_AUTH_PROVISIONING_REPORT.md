# Mission 12.1 authentication provisioning report

**Mission:** ARIN-VOICE-OP-012.1

## Implemented source-equivalent provisioning

The provisioner at `server/docker/agent-zero-provision.py`:

1. Requires `AGENT_ZERO_AUTH_LOGIN` and `AGENT_ZERO_AUTH_PASSWORD`.
2. Creates or reuses `A0_PERSISTENT_RUNTIME_ID` in `/a0/usr/.env`.
3. Computes the v2.16 effective token exactly as Agent Zero does:
   - SHA-256 of `runtime_id:username:password`
   - Base64 URL encoding
   - remove `=` and truncate to 16 characters
4. Writes the token to `/a0/usr/.mission12-agent-zero-api-key` with mode `0600`.
5. Writes the effective authentication values and `API_KEY_OTHER` with restrictive `.env` permissions.

The assistant reads the key only from `AGENT_ZERO_API_KEY_FILE` when configured. It does not fall back to `AGENT_ZERO_API_KEY` in that deployment mode.

## Secret protections

- Provisioner output never prints secret values.
- `.env` and key files use mode `0600`.
- The key file is mounted read-only in the assistant.
- Dashboard and browser code do not receive the key.
- Tests verify missing credentials fail and stdout/stderr remain secret-free.

## Failure behavior

- Missing or placeholder auth/provider values fail preflight.
- The init service fails before Agent Zero starts if required provisioner values are missing.
- The adapter maps HTTP 401/403 to `Agent Zero rejected authentication`.
- `model_not_configured: true` is mapped to `Agent Zero model is not configured`, never to successful task completion.

## Verification

- 14 focused provision/profile/adapter tests passed.
- 115 full Python tests passed; 4 skipped.
- 13 browser tests passed.
- Live incorrect-key behavior is not claimed verified until credentials are supplied and a live container is started.
