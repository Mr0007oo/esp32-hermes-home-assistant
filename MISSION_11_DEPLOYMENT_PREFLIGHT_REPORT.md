# Mission 11 Deployment Preflight Report

Implemented `server/docker/preflight.py`.

## Behavior

- Missing `.env`: exit **2**, names the missing file and setup action.
- Missing required values: exit **1**.
- Placeholder values: exit **1**.
- Invalid HTTP/HTTPS URLs: exit **1**.
- Valid-format configuration: exit **0**.
- Secret values are never printed.
- `--allow-unconfigured-integrations` supports backend-only development checks.

Required backend secrets are validated for presence, placeholder markers, and
minimum length. Agent Zero and Home Assistant URL/key/token values are required
by default for deployment acceptance.

Compose syntax and readiness are separate checks. Compose with a temporary
template environment passed exit **0**; the template itself fails preflight;
plain Compose without `server/docker/.env` exits **1** because `env_file` is
required.
