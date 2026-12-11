# Mission 08 Hermes Dependency Inventory

Audit date: 2026-12-10

## Active runtime dependencies removed

| Reference | Classification | Action |
|---|---|---|
| `Settings.hermes_*`, `HERMES_BASE_URL`, `HERMES_API_KEY` | Active runtime dependency | Removed |
| `BrainRouter._hermes()` and `/api/tasks` client | Active general-purpose engine | Removed; Agent Zero is the only agent engine |
| `/api/hermes/task` and `/api/hermes/event` | Active API adapter | Removed |
| Hermes approval notifier and bearer authorization | Active integration | Removed; approvals remain admin/MCP controlled |
| Hermes/OpenAI capability branches | Active routing/configuration | Removed |
| Dashboard Hermes/OpenAI engine display and task event branch | Active UI integration | Replaced with Agent Zero status/events |
| OpenAI-compatible settings, router, CI smoke job, and legacy live test | Active alternate agent engine | Removed |
| ESP32 Hermes task polling and task panel | Active obsolete device integration | Removed; firmware keeps chat, STT, TTS, heartbeat, and approvals |

## Preserved references

| Reference | Classification | Reason |
|---|---|---|
| `esp32-hermes-home-assistant` image/repository names | Unrelated project/image identifier | Renaming would be a registry and release migration, not runtime decommissioning |
| ESP32 NVS namespace `"hermes"` | User persistent state | Left intact to avoid deleting stored Wi-Fi, credentials, voice, and device data |
| Historical Mission 04–07 reports and engineering evidence | Historical documentation | Must remain immutable evidence |
| `"Hello Hermes"` in old generated-artifact assertions | Test fixture/user phrase | Replaced where it described the assistant; any remaining repository-name assertions are not runtime dependencies |

## Result

No active Hermes endpoint, credential, service, router branch, approval hook,
or dashboard task integration remains. Agent Zero owns general-purpose tasks;
Home Assistant owns smart-home operations.
