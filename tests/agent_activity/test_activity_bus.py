import asyncio

import pytest

from app.activity import ActivityEvent, ActivityEventBus


def test_activity_event_has_normalized_schema():
    bus = ActivityEventBus()
    event = asyncio.run(bus.emit(ActivityEvent(
        event_type="search_started",
        task_id="task-1",
        conversation_id="chat-1",
        status_text="Searching",
        timestamp="2026-01-01T00:00:00Z",
        tool_name="search",
        success=None,
        metadata={"query": "ESP32 Matter boards"},
    )))
    assert event["type"] == "search_started"
    assert event["task_id"] == "task-1"
    assert event["conversation_id"] == "chat-1"
    assert event["metadata"]["query"] == "ESP32 Matter boards"


def test_activity_event_rejects_unsupported_type():
    bus = ActivityEventBus()
    with pytest.raises(ValueError):
        asyncio.run(bus.emit(ActivityEvent(
            event_type="model_said_it_started",
            task_id="task",
            conversation_id="chat",
            status_text="Unverified",
            timestamp="2026-01-01T00:00:00Z",
        )))
