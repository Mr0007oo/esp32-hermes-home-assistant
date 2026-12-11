# Mission 11 Test Regression Report

## Current evidence

- Focused backend/preflight/security tests: **27 passed, 1 warning**, exit 0.
- Full Python suite: **107 passed, 4 skipped, 1 warning**, exit 0.
- Browser suite: **13 tests passed**, exit 0.
- ESP32 build: exit 0.
- Temporary-template Compose config: exit 0.
- Missing-environment preflight: exit 2.
- `git diff --check`: exit 0.

## Regression reconciliation

Mission 07’s 111-pass count included Hermes and OpenAI-compatible provider
coverage. Missions 08–10 intentionally removed tests for those decommissioned
engines, including Hermes task/approval/capability/router tests and the live
OpenAI smoke test. Those removals are intentional.

The browser count decreased from 8 to 7 because the obsolete Hermes/OpenAI
capability parameter case was removed. Mission 11 adds five direct-route
coverage cases and one unknown-route case; the current suite is 13 passed.

Required functionality retained or replaced includes Agent Zero routing,
Home Assistant routing, authentication, activity, voice contracts, device
controls, configuration preflight, and dashboard route rendering.
