# Agent Activity Event Bus

The event bus normalizes only genuine lifecycle/tool outcomes. Events contain task ID, conversation ID, type, timestamp, status text, tool name, success state and safe metadata. Progress narration consumes this bus and must never infer activity from answer text.
