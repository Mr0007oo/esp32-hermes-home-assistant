# Mission 12.3 final report

**Mission:** ARIN-VOICE-OP-012.3  
**Review date:** 2026-12-11  
**Mission decision:** **PASS**  
**Whole-assistant production readiness:** **NOT ASSESSED / NOT CLAIMED**

## Acceptance basis

- The repository now persists the SearXNG JSON format and limiter configuration as read-only deployment mounts.
- SearXNG is pinned to the schema-reviewed image digest and uses an internal Valkey service with persistent AOF storage.
- Rate limiting is enabled. No global disablement, IP passlist, or arbitrary forwarded-IP trust was used.
- JSON queries returned non-empty results from Assistant and Agent Zero after SearXNG restart and container recreation.
- A real Agent Zero research task was submitted and polled through the Assistant backend after independent service restarts. The saved chat proves the native `search_engine` tool ran; three actual NASA URLs came from that tool output and each returned HTTP 200.
- Agent Zero readiness, source-derived authentication, provider persistence, incorrect-key rejection, context preservation, and live inference passed.

## Required deployment inputs

Fresh deployment still requires a protected local `.env` or Codespaces Secrets containing Agent Zero auth/provider variables and a random `SEARXNG_SECRET` of at least 32 bytes. `server/docker/preflight.py --profile agentic` and `--profile research` validate those profiles separately. The temporary environment used for acceptance was removed; no secret values were committed or printed.

## Operational notes

SearXNG's exact-version policy enforces per-IP burst/long windows. Its query-string JSON endpoint has a four-per-hour API window; the Assistant and Agent Zero integrations use the supported POST-form JSON contract and remain subject to burst/long limiting. An unsupported response format returns SearXNG's HTML error page with HTTP 200, which is not treated as JSON results.

The persistent Agent Zero provider/runtime volume and Valkey rate-counter volume were retained after stopping the test containers. The isolated test project's project name is `mission123`; reusing the retained data volume requires using that Compose project name. No named Agent Zero volume or repository SearXNG settings file existed at initial inspection; unrelated anonymous Docker volumes were left untouched.

## Verification

- Python suite: `118 passed, 4 skipped`.
- Browser suite: `13 passed`.
- Agent Zero/search focused tests passed.
- Agentic and research preflight passed.
- Compose `config --quiet` passed.
- `git diff --check` passed.

## Separate acceptance boundaries

Home Assistant remained disabled and was not live-tested. Voice consolidation and physical ESP32 behavior were not evaluated by this mission. Native Agent Zero `message_async`/`poll`/`stop` remains deferred, and no upstream cancellation claim is made. Mission 12.3 acceptance does not establish production readiness for the complete assistant or hardware system.
