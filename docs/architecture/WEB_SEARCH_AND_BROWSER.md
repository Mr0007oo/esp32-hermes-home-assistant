# Web Search and Browser

SearXNG is the preferred self-hosted provider. The research Compose profile
mounts repository-managed settings read-only, enables JSON and HTML, and keeps
rate limiting active through an internal Valkey service. The limiter trusts
only loopback proxy addresses and uses direct Docker peer IPs for Assistant and
Agent Zero requests; it does not trust arbitrary forwarded client headers.

Agent Zero's native `search_engine` tool uses the project-mounted helper to
query the Compose SearXNG service. DuckDuckGo-compatible HTML remains a backend
fallback only when SearXNG fails. Page retrieval records the final URL and
extracted text. Native browsing remains an Agent Zero capability; this backend
does not claim browser visits that Agent Zero did not perform.
