# Home Assistant integration report

Date: 2026-12-10

## Implemented

- Added one reusable `HomeAssistantService` for health, discovery, state reads,
  service discovery, entity resolution, allowlisted actions, verification,
  timeout normalization, and activity events.
- Connected natural-language light, switch, fan, lock, cover, climate, sensor,
  temperature, and humidity requests to the chat router.
- Added authenticated entity, state, service, health, and control APIs.
- Added Home Assistant tools to the assistant tool registry.
- Kept ESP32/PCA9685 registry operations separate from Home Assistant entities.
- Added dashboard rendering and routine Home Assistant controls without the
  generic ESP32 approval queue.
- Added persistent Compose configuration and a Home Assistant readiness check.

## Honest limitations

The live Home Assistant instance, token, entities, and physical devices were
not available in this environment. Mocked contract tests are not live proof.
Entity/device registry metadata and continuous state subscriptions are not
implemented through REST; discovery uses visible `/api/states` data.
