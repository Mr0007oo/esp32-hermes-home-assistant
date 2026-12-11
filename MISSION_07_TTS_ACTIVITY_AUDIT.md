# Mission 07 TTS and Activity Audit

## Activity

The normalized bus has bounded history, listener queues, duplicate suppression,
task/conversation correlation fields, and event types for Agent Zero and Home
Assistant operations. Real observable request and operation boundaries emit
events. The authenticated `/ws/events` endpoint sends snapshots and queued
events to an admin browser.

This is not evidence of live browser delivery: no live authenticated WebSocket
session was run during the audit. Agent Zero internal search/browser lifecycle
events are unavailable from its inspected HTTP contract.

## Audio

The browser and ESP32 paths request `/api/audio/tts` and receive one final WAV
response. There is no priority scheduler, sentence-level stream, interruption
protocol, generation ownership for stale audio, or proof that background task
audio remains isolated from unrelated clients. The browser uses its own audio
element; activity events are not automatically narrated.

## Classification

Activity delivery is **PARTIALLY_VERIFIED**. Priority TTS, sentence streaming,
interruption, stale-audio prevention, and lifecycle narration are
**NOT_IMPLEMENTED**.
