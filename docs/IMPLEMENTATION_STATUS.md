# Implementation Status

The repository has a verified software baseline and a native, source-backed
Agent Zero task boundary. Mocked contract and routing tests cover submission,
result, failure, timeout, cancellation, source preservation, and activity
forwarding. Native Agent Zero/browser/search execution remains BLOCKED until a
configured live instance and model provider are available. The multi-route
dashboard and real WebSocket audio ownership/streaming remain in implementation.

Mission 06 adds a source-backed Home Assistant REST service, allowlisted
entity operations, post-action state verification, natural-language routing,
dashboard entity data, and mocked contract coverage. Live Home Assistant
verification is BLOCKED until a configured instance, token, and reversible test
entity are supplied.

Mission 07 audit classification: the software contracts and regression suite
are PARTIALLY_VERIFIED, while live Agent Zero, live Home Assistant, physical
ESP32/audio behavior, the required multi-route dashboard, combined
Agent Zero/Home Assistant coordination, and priority-aware TTS remain blocked
or not implemented. The system is NOT READY for end-to-end user acceptance.
See the Mission 07 audit files at the repository root for the evidence matrix,
test exits, and prioritized remediation plan.

Mission 08 decommissioned the Hermes runtime and the alternate
OpenAI-compatible agent path. Agent Zero is now the sole general-purpose agent
engine; Home Assistant remains independent for smart-home operations. Regression
tests, browser tests, firmware compilation, and Compose validation pass. Live
Agent Zero/Home Assistant execution and container startup remain BLOCKED by
missing configured services and credentials. The legacy ESP32 NVS namespace is
preserved intentionally so user data is not deleted.

Mission 09 deployment inventory found no running containers, no local
Agent Zero or Home Assistant images, no model assets, and no configured live
credentials. The existing combined assistant image design contains exactly one
Faster-Whisper process and one Kokoro process; Agent Zero voice reuse could not
be verified, so no voice service was disabled or duplicated. Real Agent Zero,
Home Assistant, model inference, container startup, resource measurements, and
physical ESP32 voice acceptance remain BLOCKED.

Mission 10 re-ran the deployment preflight and regression checks. The host has
Docker 29.9.2 and Compose v5.6.1, but `server/docker/.env` is absent and the
template contains placeholders/empty Agent Zero and Home Assistant credentials.
No deployment was started. Remote image digests were observed but not pulled or
deployed. The full suite remains 99 passed and 4 skipped; browser tests remain
7 passed; firmware compilation and temporary-template Compose validation pass.
Agent Zero-owned Kokoro/Faster-Whisper services remain UNVERIFIED, the existing
single STT/TTS fallback remains active by design, and the requested standalone
dashboard routes remain FAILED/absent. Mission 10 is BLOCKED pending live
credentials, services, model assets, a safe HA test entity, and hardware.

Mission 11 implemented and tested `/home`, `/devices`, `/connect`, `/flasher`,
and `/secrets` as real backend-served route views. Direct navigation, refresh,
unknown-route 404 behavior, authentication, disconnected states, and
configuration-status masking are covered by browser tests. A non-secret
deployment preflight now distinguishes missing `.env`, placeholders, invalid
URLs, and valid-format configuration. Mission 11 implementation acceptance
is PARTIALLY VERIFIED: 107 Python tests passed, 4 skipped, and 13 browser tests
passed, while browser flashing and runtime secret mutation are not supported by
the current architecture.
Live Agent Zero, Home Assistant, voice inference, and physical ESP32
acceptance remain BLOCKED because the required services, credentials, models,
and hardware are unavailable.

Mission 12 pre-deployment gate is NO-GO. Upstream Agent Zero `v2.16` source
contracts were verified statically, including synchronous message,
asynchronous message/poll/stop, API-key middleware, and the `other`
OpenAI-compatible provider schema. The selected Compose image remains mutable
`agent0ai/agent-zero:latest` and has not been matched to that source version.
Agent Zero independently generates `mcp_server_token`, so the assistant's
`AGENT_ZERO_API_KEY` is not sufficient to authorize the container. No custom
provider URL, model identifier, or provider credential is configured.
Profile-aware preflight now allows Agent Zero-only validation without Home
Assistant credentials and requires HA values only for the `smarthome` profile.
See [MISSION_12_PREDEPLOYMENT_GATE.md](/workspaces/esp32-hermes-home-assistant/MISSION_12_PREDEPLOYMENT_GATE.md)
and [AGENT_ZERO_API_CONTRACT.md](/workspaces/esp32-hermes-home-assistant/docs/engineering/AGENT_ZERO_API_CONTRACT.md).
