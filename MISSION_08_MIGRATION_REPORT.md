# Mission 08 Migration Report

## Executed changes

- Removed Hermes and OpenAI-compatible engine settings and routing.
- Made Agent Zero the only general-purpose task route.
- Removed `/api/hermes/task` and `/api/hermes/event`.
- Removed Hermes approval callbacks and bearer authorization.
- Renamed the admin session cookie to `assistant_admin_session`.
- Updated dashboard engine/task event handling to Agent Zero.
- Removed ESP32 polling of the deleted Hermes task endpoint while preserving
  STT, chat, TTS, heartbeat, device controls, and approvals.
- Removed the obsolete OpenAI live test and CI job.
- Updated environment templates, README, hardware checklist, and test fixtures.
- Preserved legacy ESP32 NVS namespace to protect existing user data.

## Preserved services

Agent Zero, Home Assistant, Kokoro, Whisper, the assistant backend, dashboard,
ESP32 firmware, internal Compose networking, and persistent volumes remain.

## Compatibility note

Existing clients calling `/api/hermes/*` or using the old
`hermes_admin_session` cookie must migrate to Agent Zero APIs and the new
assistant cookie. This is intentional decommissioning behavior.
