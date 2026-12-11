import asyncio
import json

import httpx
import pytest

from app.activity import ActivityEventBus
from app.home_assistant import (
    AmbiguousEntityError,
    EntityNotFoundError,
    HomeAssistantError,
    HomeAssistantService,
)
from app.state import RuntimeState


def run(coro):
    return asyncio.run(coro)


def make_service(monkeypatch, handler, attempts=2):
    original = httpx.AsyncClient

    def factory(*, timeout=None, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original(timeout=timeout, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    bus = ActivityEventBus()
    return HomeAssistantService(
        "http://home-assistant", "long-lived-token", bus, RuntimeState(),
        verify_attempts=attempts,
    ), bus


def entity(entity_id="light.bedroom", state="off", name="Bedroom Light"):
    return {
        "entity_id": entity_id,
        "state": state,
        "attributes": {"friendly_name": name},
        "last_changed": "2026-12-10T00:00:00Z",
        "last_updated": "2026-12-10T00:00:00Z",
    }


def test_health_and_entity_discovery_use_home_assistant_rest_contract(monkeypatch):
    def handler(request):
        if request.url.path == "/api/":
            return httpx.Response(200, json={"message": "API running."})
        if request.url.path == "/api/states":
            return httpx.Response(200, json=[entity()])
        raise AssertionError(request.url)

    service, _ = make_service(monkeypatch, handler)
    assert run(service.health())["available"] is True
    discovered = run(service.list_entities())
    assert discovered[0]["entity_id"] == "light.bedroom"
    assert discovered[0]["available"] is True


def test_operation_verifies_state_and_emits_observable_events(monkeypatch):
    current = {"state": "off"}

    def handler(request):
        if request.url.path == "/api/states/light.bedroom":
            return httpx.Response(200, json=entity(state=current["state"]))
        if request.url.path == "/api/services/light/turn_on":
            assert json.loads(request.content) == {"entity_id": "light.bedroom"}
            current["state"] = "on"
            return httpx.Response(200, json=[entity(state="on")])
        raise AssertionError(request.url)

    service, bus = make_service(monkeypatch, handler)
    result = run(service.operate("light.bedroom", "turn_on"))
    assert result["verified"] is True
    assert result["entity"]["state"] == "on"
    assert [event["type"] for event in bus.history] == [
        "device_command_received", "entity_resolved", "device_operation_started",
        "device_operation_completed", "device_state_verified",
    ]


def test_missing_entity_and_ambiguous_target_are_explicit(monkeypatch):
    def handler(request):
        return httpx.Response(200, json=[
            entity("light.bedroom", name="Bedroom Light"),
            entity("light.bedroom_lamp", name="Bedroom Lamp"),
        ])

    service, _ = make_service(monkeypatch, handler)
    with pytest.raises(AmbiguousEntityError):
        run(service.resolve_entity("bedroom"))

    with pytest.raises(EntityNotFoundError):
        run(service.resolve_entity("garage"))


def test_unsupported_service_and_state_mismatch_fail_honestly(monkeypatch):
    def handler(request):
        if request.url.path == "/api/states/light.bedroom":
            return httpx.Response(200, json=entity(state="off"))
        if request.url.path == "/api/services/light/turn_on":
            return httpx.Response(200, json=[])
        raise AssertionError(request.url)

    service, _ = make_service(monkeypatch, handler, attempts=1)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        run(service.operate("light.bedroom", "set_color"))
    with pytest.raises(HomeAssistantError, match="state did not verify"):
        run(service.operate("light.bedroom", "turn_on"))


def test_invalid_token_and_timeout_are_normalized(monkeypatch):
    def unauthorized(request):
        return httpx.Response(401, json={"message": "invalid"})

    service, _ = make_service(monkeypatch, unauthorized)
    with pytest.raises(HomeAssistantError, match="rejected authentication"):
        run(service.get_state("light.bedroom"))

    monkeypatch.undo()

    def timeout(request):
        raise httpx.ReadTimeout("slow", request=request)

    service, _ = make_service(monkeypatch, timeout)
    with pytest.raises(HomeAssistantError, match="timed out"):
        run(service.get_state("light.bedroom"))
