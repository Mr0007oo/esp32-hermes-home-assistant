# Mission 07 Integration Map

Audit date: 2026-12-10

## Runtime paths

| Path | Actual implementation | Classification |
|---|---|---|
| User message to lightweight response | `POST /api/chat` -> `BrainRouter.chat()` -> simulation, Hermes, or OpenAI-compatible provider in `server/docker/assistant-mcp-server/app/router.py` | PARTIALLY_VERIFIED |
| General agent request | `BrainRouter._is_agentic_request()` -> `AgentZeroService.submit()` -> local task worker -> upstream `POST /api/message` | PARTIALLY_VERIFIED; upstream live execution blocked |
| Smart-home request | `BrainRouter` phrase routing -> `HomeAssistantService.handle_command()` -> allowlisted REST service call -> state polling | PARTIALLY_VERIFIED; mocked only |
| Combined request | No coordinator composes Agent Zero and Home Assistant results; first matching route wins | NOT_IMPLEMENTED |
| Activity to dashboard | `ActivityEventBus.emit()` -> `RuntimeState.listeners` -> authenticated `/ws/events` client | PARTIALLY_VERIFIED |
| Activity to TTS | No activity-to-narration scheduler exists; browser calls `/api/audio/tts` after chat | NOT_IMPLEMENTED |
| ESP32 audio path | Firmware captures I2S audio -> `/api/audio/stt/raw` -> `/api/chat`; firmware requests `/api/audio/tts` and plays returned WAV | PARTIALLY_VERIFIED; build evidence only |

## Boundaries

- Agent Zero communication is centralized in `app/agent_zero.py`.
- Home Assistant communication is centralized in `app/home_assistant.py`.
- ESP32/PCA9685 controls remain separate from Home Assistant entities.
- The activity bus validates normalized event names and provides bounded history and queues.
- No browser client was found for `/home`, `/devices`, `/connect`, or `/secrets`.
- No upstream-native Agent Zero cancellation or status contract was found; local cancellation only cancels the local request task.

## Evidence limits

The route, service, and firmware conclusions are source and automated-test evidence. No live Agent Zero, Home Assistant, physical ESP32, or physical audio test was available.
