# Device and entity mapping

Home Assistant entity identity is `domain.object_id`, for example
`light.bedroom`. ESP32 device identity remains the configured `DEVICE_ID` and
its named GPIO/PCA9685 registry. These are intentionally separate namespaces.

The assistant resolves a Home Assistant target by exact entity ID first, then
by unique friendly-name/entity-ID match from `/api/states`. Zero matches are
reported as unavailable; multiple matches return candidates and request one
concise clarification. No device names or entity IDs are hardcoded.

An ESP32 may expose multiple Home Assistant entities and a Home Assistant
entity may be backed by hardware outside the ESP32. The ESP32 APIs remain the
source of truth for direct firmware controls; Home Assistant is authoritative
for integrated smart-home entities.
