from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable

from .state import utc_now


NORMALIZED_TYPES = {
    "task_started", "planning_started", "search_started", "search_completed",
    "browser_opened", "page_navigated", "page_extracted", "link_followed",
    "comparison_started", "analysis_started", "code_started", "test_started",
    "test_completed", "document_started", "artifact_created", "task_completed",
    "task_failed", "task_cancelled", "device_command_received", "entity_resolved",
    "device_operation_started", "device_operation_completed", "device_operation_failed",
    "device_state_verified",
}

PRIORITIES = {
    "task_failed": 2, "task_cancelled": 2, "task_completed": 3,
    "search_started": 4, "search_completed": 4, "browser_opened": 4,
    "page_navigated": 5, "page_extracted": 5, "comparison_started": 4,
    "analysis_started": 5, "code_started": 4, "test_started": 4,
    "test_completed": 4, "document_started": 5, "artifact_created": 4,
    "device_command_received": 4, "entity_resolved": 4,
    "device_operation_started": 4, "device_operation_completed": 3,
    "device_operation_failed": 2, "device_state_verified": 3,
}


@dataclass
class ActivityEvent:
    event_type: str
    task_id: str
    conversation_id: str
    status_text: str
    timestamp: str
    tool_name: str | None = None
    success: bool | None = None
    metadata: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "type": self.event_type,
            "task_id": self.task_id,
            "conversation_id": self.conversation_id,
            "timestamp": self.timestamp,
            "status": self.status_text,
            "tool_name": self.tool_name,
            "success": self.success,
            "metadata": self.metadata or {},
        }


class ActivityEventBus:
    def __init__(self) -> None:
        self.listeners: set[asyncio.Queue[dict[str, Any]]] = set()
        self.history: deque[dict[str, Any]] = deque(maxlen=500)
        self.last_event_at: dict[str, float] = {}

    async def emit(self, event: ActivityEvent) -> dict[str, Any]:
        if event.event_type not in NORMALIZED_TYPES:
            raise ValueError(f"Unknown normalized activity event: {event.event_type}")
        payload = event.as_dict()
        key = f"{event.task_id}:{event.event_type}"
        now = time.monotonic()
        if now - self.last_event_at.get(key, 0) < 0.25:
            return payload
        self.last_event_at[key] = now
        self.history.append(payload)
        for queue in tuple(self.listeners):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                try:
                    queue.get_nowait()
                    queue.put_nowait(payload)
                except asyncio.QueueEmpty:
                    pass
        return payload

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)
        self.listeners.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self.listeners.discard(queue)
