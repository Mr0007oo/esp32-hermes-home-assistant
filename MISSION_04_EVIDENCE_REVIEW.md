# MISSION 04 — Evidence Review

Review date: 2026-12-10

Status values in this report mean:

- **VERIFIED**: repeated repository or executable evidence exists.
- **PARTIALLY_VERIFIED**: code/tests exist, but completeness or live execution is not established.
- **UNVERIFIED**: no live or automated end-to-end evidence exists.
- **BLOCKED**: external configuration, credentials, service, or hardware is required.
- **FAILED**: observed failure or a clear contract/functionality gap.

## 1. Repository change inventory

### Modified tracked files

- `server/docker/.env.example`
- `server/docker/assistant-mcp-server/app/config.py`
- `server/docker/assistant-mcp-server/app/main.py`
- `server/docker/assistant-mcp-server/app/tools.py`
- `server/docker/docker-compose.yml`
- `server/docker/kokoro-onnx/app.py`
- `server/docker/kokoro-onnx/voice_selector.py`
- `tests/e2e/test_browser_workflows.py`
- `tests/test_container_layout.py`
- `tests/test_voice_selector.py`

### New files

- `docs/MISSION_01_02_AUDIT_REPORT.md`
- `docs/SYSTEM_ARCHITECTURE.md`
- `docs/ESP32_HARDWARE_AND_PARTITION_REPORT.md`
- `docs/SERVICE_BOUNDARY_AND_DOCKER_DESIGN.md`
- `docs/DASHBOARD_SPECIFICATION.md`
- `docs/DEVICE_CONTROL_AND_HOME_ASSISTANT_DESIGN.md`
- `docs/VOICE_AND_AUDIO_PIPELINE.md`
- `docs/AGENT_ZERO_INTEGRATION_DESIGN.md`
- `docs/SECURITY_AND_SECRETS_DESIGN.md`
- `docs/IMPLEMENTATION_ROADMAP.md`
- `docs/TEST_PLAN_AND_ACCEPTANCE_REPORT.md`
- `docs/IMPLEMENTATION_STATUS.md`
- `docs/architecture/KOKORO_VOICE_ARCHITECTURE.md`
- `docs/architecture/AGENT_ACTIVITY_EVENT_BUS.md`
- `docs/architecture/WEB_SEARCH_AND_BROWSER.md`
- `docs/engineering/VOICE_BENCHMARK.md`
- `docs/engineering/AGENTIC_VOICE_E2E_REPORT.md`
- `server/docker/assistant-mcp-server/app/activity.py`
- `server/docker/assistant-mcp-server/app/agent_zero.py`
- `server/docker/assistant-mcp-server/app/home_assistant.py`
- `server/docker/assistant-mcp-server/app/search.py`
- `server/docker/assistant-mcp-server/app/voice_registry.py`
- `server/docker/assistant-mcp-server/app/voice_settings.py`
- `tests/agent_activity/test_activity_bus.py`
- `tests/agentic_research/test_search_adapter.py`
- `tests/voice/test_voice_registry.py`

No tracked deletions were present.

### Architectural changes

- Strict Kokoro voice registry replaces cross-language fallback.
- A server-side voice-settings store is mounted at `/data/voice-settings.json`.
- Search endpoints use SearXNG first and DuckDuckGo fallback HTML.
- Optional Compose services were added for Agent Zero, Home Assistant, and SearXNG.
- A normalized activity event schema was added.
- Agent Zero and Home Assistant adapters were added, but are not currently instantiated or called by the main chat/tool lifecycle.

### New dependencies

- No Python package manifest or existing PlatformIO dependency was added.
- Docker services use `agent0ai/agent-zero:latest`, `home-assistant:stable`, and `searxng:latest` images.
- Browser, container, and real-model test dependencies already existed; Chromium and PlatformIO were installed only as test tools in the review environment.

### New environment variables

- `AGENT_ZERO_IMAGE`, `AGENT_ZERO_PORT`, `AGENT_ZERO_BASE_URL`, `AGENT_ZERO_API_KEY`
- `HOME_ASSISTANT_IMAGE`, `HOME_ASSISTANT_PORT`, `HOME_ASSISTANT_BASE_URL`, `HOME_ASSISTANT_TOKEN`
- `SEARXNG_IMAGE`, `SEARXNG_PORT`, `SEARXNG_BASE_URL`
- `VOICE_SETTINGS_PATH`

### New API endpoints

- `PATCH /api/voice/settings`
- `GET /api/voice/registry`
- `POST /api/research/search`
- `POST /api/research/page`
- `GET /api/activity`

Existing `/api/chat`, device, voice, STT/TTS, approval, task, presence, and WebSocket endpoints remain.

### Tests and documentation

- New voice registry and persistence tests.
- New activity bus unit tests.
- New search provider fallback test.
- Browser test assertion updated for expanded `/api/voice` response.
- Compose layout test updated for optional services.
- Eleven Mission 01/02, Addendum, and architecture documents were added.

## 2. Dashboard verification

Status: **FAILED**

Only `/` and `/wrapper.js` are served. The required `/home`, `/devices`, `/connect`, `/flasher`, and `/secrets` routes do not exist.

| Route | Exists | Load/control status | Backend | Evidence |
|---|---|---|---|---|
| `/home` | No | Missing | None | Existing chat UI remains only on `/` |
| `/devices` | No | Missing | `/api/devices`, `/api/devices/control` | Existing APIs, no route |
| `/connect` | No | Missing | ESP32/AP routes not identified as a server route | Missing |
| `/flasher` | No | Missing | `/flasher` assets are separate GitHub Pages workflow only | Missing |
| `/secrets` | No | Missing | No secret-setting API | Missing |

The existing root dashboard loads and has automated browser evidence. Its controls cover auth, voice selection, devices, chat, TTS, approvals and live events in mocked/local browser tests. It does not implement the required route separation or server-side secret configuration UI.

## 3. Agent Zero verification

Status: **BLOCKED**

The adapter in `server/docker/assistant-mcp-server/app/agent_zero.py`:

- VERIFIED: reads `AGENT_ZERO_BASE_URL` and optional bearer `AGENT_ZERO_API_KEY`.
- VERIFIED: has a bounded 300-second HTTP task submission method.
- PARTIALLY_VERIFIED: tries `/api/tasks`, then `/api/message`.
- FAILED: it is not instantiated or called by `BrainRouter`, `main.py`, tools, or MCP.
- UNVERIFIED: the actual Agent Zero task endpoint contract.
- UNVERIFIED: status retrieval, completion, failure, cancellation, conversation/task IDs, browser events, source URLs, and artifacts.
- UNVERIFIED: native Browser/search integration, result retrieval, and task lifecycle forwarding.

No test proves a real Agent Zero call. The search test proves only a provider fallback monkeypatch.

Required live-instance evidence:

1. Confirm Agent Zero's actual HTTP API for task submission and status.
2. Configure `AGENT_ZERO_BASE_URL` and optional `AGENT_ZERO_API_KEY`.
3. Start the `agentic` profile.
4. Submit a real task and verify returned task ID/status/result.
5. Capture genuine tool events from Agent Zero's lifecycle/hooks.
6. Run browser navigation and source extraction.
7. Verify generated artifacts and source URLs.
8. Verify independent restart and task continuation.

## 4. Home Assistant verification

Status: **BLOCKED**

The adapter in `server/docker/assistant-mcp-server/app/home_assistant.py`:

- VERIFIED: bearer-token and JSON service-call implementation exist.
- VERIFIED: entity-state retrieval implementation exists.
- FAILED: the adapter is not instantiated or invoked by chat/tools.
- UNVERIFIED: connection health, entity discovery, entity identification, state-change semantics, and exact HA API paths against an instance.
- UNVERIFIED: state verification after a service call.

Required reproducible procedure:

1. Start the `smarthome` profile.
2. Create a long-lived Home Assistant token.
3. Set `HOME_ASSISTANT_BASE_URL` and `HOME_ASSISTANT_TOKEN`.
4. Call `/api/`, `/api/states`, and `/api/services`.
5. Identify one test entity in a real or development HA instance.
6. Invoke a reversible service for that entity.
7. Retrieve state after the call and compare against the expected state.
8. Repeat for invalid entity, denied token, offline HA, and timeout.
9. Connect the result to controlled backend tools and suppress routine approvals.

No Home Assistant instance or token was configured during this review.

## 5. Activity, narration, streaming and session verification

Status: **PARTIALLY_VERIFIED / FAILED**

### Activity Event Bus

- VERIFIED: event type allowlist and schema fields exist.
- VERIFIED: history and bounded listener queues exist.
- VERIFIED: unsupported event types are rejected.
- PARTIALLY_VERIFIED: 250 ms duplicate suppression is local to task/type.
- FAILED: no real Agent Zero lifecycle calls emit these events.
- UNVERIFIED: lifecycle sequence, ordering, reconnection history semantics, and cancellation.

The reviewed lifecycle test emits and validates one event, not this sequence:

`task_started → search_started → browser_opened → page_extracted → analysis_started → task_completed`

No successful browsing or research was simulated as live evidence.

### Narration and TTS

- PARTIALLY_VERIFIED: Kokoro strict voice registry and `/api/audio/tts` response exist.
- FAILED: no priority-aware narration scheduler exists.
- FAILED: no bounded sentence audio stream/WebSocket TTS path exists.
- FAILED: no interruption/cancel/obsolete-announcement implementation exists.
- FAILED: no stale-audio generation/version ownership exists.
- FAILED: `split_sentences()` exists in the Kokoro service but is not used.
- PARTIALLY_VERIFIED: browser final audio is one WAV blob and played by the existing `<audio>` element.
- PARTIALLY_VERIFIED: WebSocket authentication and origin checks exist.
- UNVERIFIED: TTS delivery stops immediately after dashboard disconnect.
- UNVERIFIED: reconnect does not replay old audio.
- UNVERIFIED: browser/ESP32 session isolation for audio.

## 6. ESP32 verification

### Repository-established evidence

- VERIFIED: PlatformIO board is `esp32dev`, `espressif32@6.8.1`, Arduino framework.
- VERIFIED: PlatformIO reports `ESP32 240MHz, 320KB RAM, 4MB Flash`.
- VERIFIED: firmware build succeeded.
- VERIFIED: RAM: 49,368 bytes / 327,680 bytes (`15.1%`).
- VERIFIED: Flash: 1,038,629 bytes / 1,310,720 bytes (`79.2%`).
- VERIFIED: ELF text/data/BSS: 857,049 / 203,904 / 23,393 bytes.
- VERIFIED: default 4 MB partition CSV is:
  - NVS `0x9000`, 20 KB
  - OTA data `0xe000`, 8 KB
  - app0 `0x10000`, 1.25 MB
  - app1 `0x150000`, 1.25 MB
  - SPIFFS `0x290000`, 1.375 MB
  - coredump `0x3F0000`, 64 KB
- VERIFIED: I2S microphone and speaker pins and the 16 kHz/2-second capture design.

### Requires physical or serial inspection

- UNVERIFIED: exact ESP32 module SKU/revision.
- UNVERIFIED: whether the installed flash part is 4 MB or a module reports differently.
- UNVERIFIED: PSRAM presence/capacity.
- UNVERIFIED: partition table actually stored on a physical device.
- UNVERIFIED: OTA boot behavior and OTA partition capacity on hardware.
- UNVERIFIED: USB serial identity/stability.
- UNVERIFIED: microphone/speaker response and hardware playback.
- UNVERIFIED: Wi-Fi scan/setup/Push-to-talk behavior.
- UNVERIFIED: stable `deviceId` across NVS reset/replacement.

No physical board verification result is claimed.

## 7. Test evidence

### Full suite

Exact command:

```sh
python -m pytest -q
```

Result:

- **101 passed**
- **3 skipped**
- **0 failed**
- One Starlette/httpx deprecation warning

Exact skip reasons:

```text
RUN_REAL_SPEECH_INTEGRATION=1 not set
RUN_REAL_VOICE_PIPELINE=1 not set
Live OpenAI-compatible provider credentials are not configured
```

### Browser suite

```sh
python -m pytest -q tests/e2e
```

Result: **8 passed**. This was local Chromium against a test API and mocked/browser-routed speech. It is not live Agent Zero, live search, live HA, or live speech-model evidence.

### Core and added tests

```sh
python -m pytest -q tests/test_*.py tests/voice tests/agent_activity tests/agentic_research
```

Result: **93 passed** after the voice persistence test was added.

### Compilation

```sh
python -m compileall -q server/docker/assistant-mcp-server/app server/docker/kokoro-onnx
git --no-pager diff --check
```

Both passed in this review.

No configured lint or type-check command was found.

## 8. Deployment readiness

### Docker evidence

- VERIFIED: combined image built successfully as `esp32-hermes-mission04-review:latest`.
- VERIFIED: built image size: approximately 1.503 GB.
- VERIFIED: isolated container smoke passed for health, STT/TTS liveness, login, and simulation mode.
- VERIFIED: Compose syntax/configuration accepted with a temporary `.env`.
- VERIFIED: optional profile expansion produced `agent-zero`, `assistant`, `home-assistant`, and `searxng`.
- BLOCKED: actual Compose startup because `.env` and `freellm_0007-network` are not configured in this environment.
- BLOCKED: Agent Zero image/API not live-tested.
- BLOCKED: Home Assistant image/token not live-tested.
- BLOCKED: SearXNG service not live-tested.
- UNVERIFIED: ARM64 image/inference startup.

Voice settings now use a persistent named volume mounted at `/data`.

### Independence

- The assistant has fallback simulation and should remain startable if optional services are offline, but this is not live-tested in a full Compose topology.
- External network `freellm_0007-network` remains an unnecessary startup blocker for default Compose. The current file declares it external; a local deployment fails until that network exists or the compose design is changed.

## 9. Known defects

1. `FAILED`: required dashboard routes are missing.
2. `FAILED`: Agent Zero adapter is disconnected from chat/task lifecycle.
3. `FAILED`: Home Assistant adapter is disconnected from chat/tools.
4. `FAILED`: no real chat routing to Agent Zero exists.
5. `FAILED`: no TTS narration priority scheduler or sentence audio streaming exists.
6. `FAILED`: no client-owned audio generation/session implementation exists.
7. `FAILED`: no genuine Agent activity emitters are connected.
8. `FAILED`: French male voice selection is intentionally rejected, but dashboard/configuration must hide it; current static dashboard still presents male for French.
9. `PARTIALLY_VERIFIED`: default `/` dashboard uses mocked routes and real/simulated backend state.
10. `PARTIALLY_VERIFIED`: `/api/research/page` is a basic HTTP text extractor, not Agent Zero native Browser navigation.
11. `BLOCKED`: Compose external network requirement.
12. `UNVERIFIED`: real voice pronunciation, latency, and audio benchmark files.

## 10. External dependencies

- Agent Zero service and documented/live API contract.
- Agent Zero API key if enabled.
- Home Assistant URL and long-lived access token.
- SearXNG instance or external search provider credentials.
- OpenAI-compatible or legacy provider only if not using simulation.
- Real Faster-Whisper and Kokoro models for opt-in integration tests.
- Production `.env` with unique local secrets.
- Docker network and persistent backing storage.

## 11. Hardware dependencies

- Exact ESP32 board/module and flash/PSRAM inspection.
- Physical microphone, speaker, I2S wiring, LED, fan, ultrasonic sensor and PCA9685.
- Serial device/USB access for flasher verification.
- OTA server/device test environment.
- Stable Wi-Fi and backend network.

## 12. Security concerns

- The fallback dashboard routes expose no secret values.
- Existing local admin/MCP/device authentication is strong.
- Agent Zero and Home Assistant adapter tokens are server-side variables and are not embedded in the browser.
- `VOICE_SETTINGS_PATH` and persistent volume do not store secrets.
- `/api/research/page` allows an authorized caller to cause server-side HTTP retrieval and should have URL/SSRF restrictions before deployment.
- Compose `.env.example` contains placeholder secrets and must not be used as production configuration.
- Agent Zero and HA service ports should remain internal unless externally required.
- Generic approval queue remains in the legacy ESP32 path despite Mission 04's goal to move routine operations to HA.

## 13. Prioritized next actions

1. Implement and verify `/home`, `/devices`, `/connect`, `/flasher`, and `/secrets`.
2. Obtain and inspect the actual Agent Zero API; wire genuine task/status/events to the backend.
3. Implement and test Home Assistant entity discovery, service calls, and state verification.
4. Remove generic routine ESP32 approvals and replace with HA/direct controlled service behavior.
5. Implement the priority-aware TTS scheduler and sentence/chunk streaming with session ownership.
6. Connect normalized activity events to real Agent Zero tool/lifecycle hooks.
7. Update dashboard voice controls to hide unsupported French male selection.
8. Add real Voice benchmark artifacts and latency measurements.
9. Run Compose startup with a real `.env` and optional profile instances.
10. Inspect the exact physical ESP32 module, stored partition table, PSRAM, OTA, and audio hardware.
