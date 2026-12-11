# Service and Docker Design

The Compose file provides optional `agentic`, `smarthome`, and `research` profiles for Agent Zero, Home Assistant, and SearXNG. The combined assistant image remains the local fallback and owns FastAPI, Whisper, Kokoro, the MCP service, and the dashboard assets.

Internal URLs must use service names. Secrets remain in `.env` or the server-only settings store and are never returned by dashboard APIs.
