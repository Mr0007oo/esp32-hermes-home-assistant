# Mission 08 Decommission Plan

| Item | Why legacy-specific | Replacement | Risk / rollback |
|---|---|---|---|
| Hermes settings and env vars | Credentialed external engine | Agent Zero settings | Low; restore fields/env only from the pre-migration diff |
| `BrainRouter._hermes()` | Duplicate task engine | `AgentZeroService` | Medium; restore router code from Git diff |
| `/api/hermes/*` | Obsolete lifecycle contract | `/api/agent-zero/*`, activity WebSocket | Medium; old clients must migrate |
| Hermes approval notifier/auth | External callback dependency | Local authenticated approval flow | Low; restore notifier only if a real owner is identified |
| OpenAI-compatible branch and live CI job | Violated sole-engine architecture | Agent Zero | Medium; restore only as a separately authorized architecture |
| ESP32 task poll/panel | Polled removed endpoint | Agent Zero events on dashboard; ESP32 chat/audio unchanged | Low; restore from diff if a device task UI is required |
| Hermes branding in active UI/portal | Misleading runtime identity | Assistant/Agent Zero labels | Low |
| Legacy test fixtures | Tested removed engines | Agent Zero/simulation tests | Low |

No Docker volume, shared network, Agent Zero data, Home Assistant data,
Kokoro data, firmware directory, or historical report was deleted.
