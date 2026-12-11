import asyncio
from urllib.parse import parse_qs

import httpx

from app.search import SearchProviderManager, SearXNGProvider


def test_provider_manager_requires_configured_searxng_or_can_fallback(monkeypatch):
    manager = SearchProviderManager("")
    async def fake_search(query, limit=5):
        return [{"title": "Example", "url": "https://example.com", "snippet": "Real result", "provider": "duckduckgo"}]
    monkeypatch.setattr(manager.duckduckgo, "search", fake_search)
    results = asyncio.run(manager.search("ESP32 Matter", 3))
    assert results[0]["url"] == "https://example.com"


def test_searxng_uses_json_form_post_with_limiter_compatible_headers(monkeypatch):
    observed = {}
    original_client = httpx.AsyncClient

    def handler(request):
        observed["method"] = request.method
        observed["query"] = request.url.query
        observed["form"] = parse_qs(request.content.decode())
        observed["accept"] = request.headers["accept"]
        observed["accept_language"] = request.headers["accept-language"]
        return httpx.Response(200, json={"results": []})

    def factory(*, timeout=None, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original_client(timeout=timeout, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    results = asyncio.run(SearXNGProvider("http://searxng:8080").search("NASA Artemis"))

    assert results == []
    assert observed["method"] == "POST"
    assert observed["query"] == b"" or observed["query"] == ""
    assert observed["form"] == {
        "q": ["NASA Artemis"],
        "format": ["json"],
        "language": ["all"],
    }
    assert "text/html" in observed["accept"]
    assert observed["accept_language"]
