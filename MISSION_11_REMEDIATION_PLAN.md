# Mission 11 Remediation Plan

## Remaining P0 prerequisites

1. Provide a local ignored `server/docker/.env` with non-placeholder backend
   secrets.
2. Configure Agent Zero URL/API key and Home Assistant URL/token.
3. Provision model assets and safe live test services.

## Remaining implementation work

1. Decide whether firmware flashing should be implemented with a supported
   browser esptool integration or remain an operator/build workflow.
2. Add a dedicated CSRF defense if deployment threat modeling requires
   cross-site POST protection.
3. Run live Agent Zero, Home Assistant, STT/TTS, and ESP32 acceptance after
   prerequisites are supplied.

Mission 11 does not disable the standalone voice fallback or redesign the
Agent Zero/Home Assistant architecture.
