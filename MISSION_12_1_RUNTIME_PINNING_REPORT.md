# Mission 12.1 runtime pinning report

**Mission:** ARIN-VOICE-OP-012.1
**Decision contribution:** NO-GO (provider credentials and live verification remain absent)

## Immutable runtime

- Pinned image in Compose: `agent0ai/agent-zero@sha256:28a9a19e3168d44d53c78fb1a6c7cf086c9e7d6d621d906660d5ec1170d065c1`
- Observed platform: `linux/amd64`
- Tag `v2.16` resolves to the same amd64 manifest digest.
- Image config command: `/exe/initialize.sh $BRANCH`
- Default config value: `BRANCH=main`
- Compose now sets `BRANCH=v2.16` and pins the image digest.

## Dynamic source check

The `initialize.sh` copied by the image did not retrieve a source tree with Git or download source based on `BRANCH`. It copied `/per/*` into `/`, created upload storage, raised the open-file limit, and started Supervisor. A temporary pinned container was initialized with `BRANCH=v2.16` and the initialized runtime source was inspected statically. It contains the `/api/message`, settings, runtime ID, provider preset, and API middleware implementations described below.

## Source/API match

The initialized v2.16 runtime confirms:

- persistent runtime ID key: `A0_PERSISTENT_RUNTIME_ID`
- generated token: SHA-256 of `runtime_id:AUTH_LOGIN:AUTH_PASSWORD`, Base64 URL encoded and truncated to 16 characters
- provider `other` and API key `API_KEY_OTHER`
- provider preset API and persistent plugin preset storage
- `/api/message` response behavior including `model_not_configured: true`

## Persistence and platform

- Agent Zero runtime and configuration use the named `agent-zero-data` volume at `/a0/usr`.
- Both provisioner and Agent Zero share this volume.
- The assistant mounts the volume read-only and reads only the provisioned key file.
- The pinned image was verified as Linux amd64 compatible.

## Not verified live

No live task, provider request, or deployment was started. Provider reachability and a live container startup remain blocked on credentials supplied through Codespaces secrets.
