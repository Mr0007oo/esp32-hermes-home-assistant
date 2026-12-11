# Mission 08 Target Architecture

```text
ESP32 / browser voice
        |
        v
Assistant backend (auth, routing, policy, activity)
        |----------------------|
        v                      v
Agent Zero                Home Assistant
general-purpose           smart-home authority
tasks/browser/search      entity/service/state verification
        |----------------------|
                 v
        Activity bus + result contracts
                 |
          Dashboard / Kokoro TTS
```

## Ownership

- **Agent Zero** is the sole general-purpose agent engine. The backend submits
  `/api/message` requests, tracks local task IDs, preserves contexts, results,
  source URLs, and safe artifact references, and exposes status/cancellation.
- **Home Assistant** is independent and owns entity discovery, allowlisted
  service execution, and state verification.
- **Backend** performs authentication, intent routing, policy enforcement,
  error normalization, and activity publication. It does not perform
  general-purpose reasoning.
- **Kokoro** remains the TTS provider.
- **ESP32** remains a physical voice/device interface.
- **Dashboard** consumes authenticated REST and activity WebSocket contracts.

Simple conversational identity/capability responses remain lightweight
simulation responses. Research, browser, coding, and analysis markers route to
Agent Zero. Smart-home markers route to Home Assistant.

Agent Zero and Home Assistant are optional independent Compose profiles. An
offline optional service returns an explicit integration error and does not
prevent the other service or lightweight backend from starting.
