from __future__ import annotations

import os

import aiohttp

from helpers import runtime


BASE_URL = os.getenv("SEARXNG_BASE_URL", "http://searxng:8080").rstrip("/")
SEARCH_URL = f"{BASE_URL}/search"


async def search(query: str):
    return await runtime.call_development_function(_search, query=query)


async def _search(query: str):
    timeout = aiohttp.ClientTimeout(total=30)
    headers = {
        "Accept": "text/html, application/json",
        "Accept-Language": "en-US,en;q=0.9",
        "User-Agent": "Agent-Zero-Research/1.0",
    }
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        async with session.post(
            SEARCH_URL,
            data={"q": query, "format": "json"},
        ) as response:
            response.raise_for_status()
            payload = await response.json(content_type=None)
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise ValueError("SearXNG returned an invalid JSON result set")
    return payload
