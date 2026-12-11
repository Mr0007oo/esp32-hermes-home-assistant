# Mission 12.3 SearXNG configuration report

**Mission:** ARIN-VOICE-OP-012.3

## Runtime and schema

- Image: `searxng/searxng@sha256:649ac027b32c7175cd21f7dfb52d2aac208a4366d8fdb5df9861320b8c377581`
- Image version: `2026.12.6-410179429`, linux/amd64
- The exact image template defaults `search.formats` to `html` only. JSON requests therefore received an HTML error response/HTTP 403 before configuration was added.
- The image accepts JSON by adding `json` to `search.formats`; its limiter settings use `server.limiter`, `valkey.url`, and `/etc/searxng/limiter.toml`.

## Persistent configuration

- Repository settings: `server/docker/searxng/settings.yml`
- Repository limiter policy: `server/docker/searxng/limiter.toml`
- Compose mounts both files read-only at `/etc/searxng/settings.yml` and `/etc/searxng/limiter.toml`.
- Settings enable `html` and `json`, set `server.limiter: true`, and point `valkey.url` to the internal `valkey` service.
- Compose sets `SEARXNG_LIMITER=true` and requires `SEARXNG_SECRET`; the secret value is supplied by the deployment environment, not committed.
- Internal Valkey uses AOF and a named persistent volume; it has no published host port and SearXNG waits for its healthcheck.
- The limiter policy keeps SearXNG's loopback-only trusted proxy defaults, has no `pass_ip` entries, and sends no forwarded client headers. Internal clients are rate-limited by their actual Docker peer IP.
- The exact-version default rate rules include per-IP burst and long windows; the JSON query-string API window is limited to 4 requests/hour. Project clients use SearXNG's supported POST form with `format=json`, which remains subject to burst/long-window limiting and avoids the separate query-string API window.

## Verification

- SearXNG returned JSON success and non-empty results from both Assistant and Agent Zero after an independent restart and after container recreation.
- With the final explicit limiter configuration loaded, SearXNG reported limiter enabled, Valkey connected, loopback-only trusted proxies, and zero pass-listed IPs.
- `GET /healthz` returned HTTP 200 after recreation.
- An unsupported format returned HTTP 200 with a non-empty HTML error page, not JSON search results. This is SearXNG's observed error contract.
- A request exceeding the query-string JSON API quota returned HTTP 429; this confirmed that the limiter was active. Internal clients now use the form POST contract, not a bypass or passlist.

## Existing configuration

No prior repository SearXNG config or SearXNG/Agent Zero data volume existed at inspection. The new files and test volumes were isolated; no user configuration was overwritten.
