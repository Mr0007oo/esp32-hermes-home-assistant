# Mission 10 Remediation Plan

## P0: deployment prerequisites

1. Create local ignored `server/docker/.env`.
2. Replace all template secrets with generated non-placeholder values.
3. Configure Agent Zero URL/API key and provider/model settings.
4. Configure Home Assistant URL/token and a non-hazardous `input_boolean`
   acceptance entity.
5. Select and record immutable amd64 image digests.
6. Provision approved model assets or approved download access.

## P1: live acceptance

1. Pull and start the pinned images without changing existing volumes.
2. Verify health, authentication, internal DNS, and restart isolation.
3. Execute one real Agent Zero research task and one reversible HA operation.
4. Inspect Agent Zero for operational Kokoro and Faster-Whisper services.
5. Test direct and backend-network inference before considering migration.

## P2: dashboard and resilience

1. Decide whether the requested dashboard paths should become real separate
   pages or remain views in the root console; implement only after that
   product decision.
2. Exercise authenticated WebSocket isolation, reconnect behavior, and
   background tasks.
3. Test physical ESP32 audio and push-to-talk behavior.
4. Measure resources and persistent session/task behavior across restarts.
