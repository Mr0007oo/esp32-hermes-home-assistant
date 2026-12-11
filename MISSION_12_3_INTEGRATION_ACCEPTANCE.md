# Mission 12.3 integration acceptance

| Check | Result | Evidence |
|---|---|---|
| Agent Zero readiness after independent restart | PASS | Process, authentication, and provider readiness all true |
| Provisioned runtime key | PASS | Recomputed from persistent identity and AUTH credentials; matched outbound key |
| Valid Agent Zero key | PASS | Empty-message auth probe returned expected `400` validation response |
| Incorrect Agent Zero key | PASS | HTTP `401` |
| Incorrect Assistant MCP key | PASS | HTTP `401` |
| Provider secret mapped to persistent `API_KEY_OTHER` | PASS | In-container equality check; value not printed; mode `0600` |
| SearXNG JSON config persistence | PASS | Assistant and Agent Zero queries succeeded after restart and recreation |
| SearXNG limiter/Valkey | PASS | Enabled, connected, AOF volume, empty passlist, loopback-only trusted proxies |
| Assistant SearXNG search adapter | PASS | POST-form JSON returned SearXNG-tagged results |
| Agent Zero native search adapter | PASS | Native `search_engine` tool event and result URLs in saved chat |
| Backend task submission and polling | PASS | Authenticated `202`, followed by completed task and preserved context |
| Live provider inference | PASS | Real response returned through Agent Zero and Assistant; no mock endpoint used |
| Three source URLs | PASS | Present in native tool output and final result; all HEAD checks returned `200` |
| Unsupported SearXNG format | PASS_WITH_HTTP_200 | HTML error page returned, not JSON results |
| Assistant/Agent Zero/SearXNG common network | PASS | DNS and independent service queries verified |
| Native Agent Zero async/poll/stop | DEFERRED | Not implemented/claimed by this integration |
| Home Assistant | OUT_OF_SCOPE | Disabled; no HA operation or credential acceptance performed |
| Voice/physical ESP32 | OUT_OF_SCOPE | Not part of Mission 12.3 acceptance |
