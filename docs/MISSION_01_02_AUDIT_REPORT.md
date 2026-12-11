# Missions 01, 02 and Addendum 03 Audit

## Verified baseline
- Backend authentication, REST APIs, ESP32 simulation, approvals, Whisper, Kokoro ONNX, and firmware builds have existing unit/E2E evidence.
- The previous verified baseline reported 94 tests, 8 browser workflows, real model-backed speech, and a 79.2% firmware flash build.
- The generic `esp32dev` PlatformIO target uses Arduino; no exact board SKU or PSRAM is declared.
- Agent Zero is currently not deployed or called natively.
- Home Assistant is currently absent.
- Search is currently absent.
- The dashboard is one page rather than the required multi-route management application.

## Broken or missing
- Kokoro registry previously included an unsupported `fm_siwis` male French ID; it is removed.
- Cross-language Kokoro fallback is unsafe and must not be used.
- Agent task hooks expose Hermes-shaped task data but do not prove native Agent Zero execution.
- WebSockets are event-authenticated, but audio delivery is not session-owned or chunk-streamed.
- Device approval logic exists for routine ESP32 actions and should migrate to direct Home Assistant control with targeted safeguards.

## Hard blockers needing environment evidence
- Live Agent Zero instance and API contract.
- Live Home Assistant instance/token.
- Live search provider.
- Physical ESP32 hardware/partition inspection.
- ARM64 speech-model smoke test.
