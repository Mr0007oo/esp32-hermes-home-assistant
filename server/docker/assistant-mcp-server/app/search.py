from __future__ import annotations

import html
import re
from typing import Protocol

import httpx


class SearchProvider(Protocol):
    async def search(self, query: str, limit: int = 5) -> list[dict[str, str]]:
        ...


class SearXNGProvider:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    async def search(self, query: str, limit: int = 5) -> list[dict[str, str]]:
        if not self.base_url:
            raise RuntimeError("SEARXNG_BASE_URL is not configured")
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{self.base_url}/search",
                data={"q": query, "format": "json", "language": "all"},
                headers={
                    "Accept": "text/html, application/json",
                    "Accept-Language": "en-US,en;q=0.9",
                    "User-Agent": "esp32-home-assistant/1.0",
                },
            )
            response.raise_for_status()
            data = response.json()
        results = []
        for item in data.get("results", [])[:limit]:
            results.append({
                "title": str(item.get("title", "")),
                "url": str(item.get("url", "")),
                "snippet": str(item.get("content", "")),
                "provider": "searxng",
            })
        return results


class DuckDuckGoProvider:
    async def search(self, query: str, limit: int = 5) -> list[dict[str, str]]:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            response = await client.get(
                "https://html.duckduckgo.com/html/",
                params={"q": query},
                headers={"User-Agent": "esp32-home-assistant/1.0"},
            )
            response.raise_for_status()
        pattern = re.compile(
            r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?'
            r'class="result__snippet"[^>]*>(.*?)</(?:a|div|td)>',
            re.DOTALL,
        )
        results = []
        for url, title, snippet in pattern.findall(response.text)[:limit]:
            clean = lambda value: html.unescape(re.sub(r"<[^>]+>", "", value)).strip()
            results.append({
                "title": clean(title),
                "url": html.unescape(url),
                "snippet": clean(snippet),
                "provider": "duckduckgo",
            })
        return results


class SearchProviderManager:
    def __init__(self, searxng_url: str = "") -> None:
        self.searxng = SearXNGProvider(searxng_url)
        self.duckduckgo = DuckDuckGoProvider()

    async def search(self, query: str, limit: int = 5) -> list[dict[str, str]]:
        if self.searxng.base_url:
            try:
                results = await self.searxng.search(query, limit)
                if results:
                    return results
            except (httpx.HTTPError, RuntimeError, ValueError):
                pass
        return await self.duckduckgo.search(query, limit)


async def fetch_page_text(url: str, limit_chars: int = 12000) -> dict[str, str]:
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get(url, headers={"User-Agent": "esp32-home-assistant/1.0"})
        response.raise_for_status()
        text = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", response.text, flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = html.unescape(text)
        text = re.sub(r"\s+", " ", text).strip()
        title_match = re.search(r"<title[^>]*>(.*?)</title>", response.text, flags=re.I | re.S)
        title = html.unescape(re.sub(r"<[^>]+>", "", title_match.group(1))).strip() if title_match else url
        return {"url": str(response.url), "title": title, "text": text[:limit_chars]}
