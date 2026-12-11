# Mission 12.1 acceptance matrix

| Requirement | Evidence | Status |
|---|---|---|
| Pin image digest | Compose fixed digest | PASS_STATIC |
| Match v2.16 tag | Tag digest equals pinned amd64 digest | PASS_STATIC |
| Inspect entrypoint | init script copies `/per`; no source Git retrieval | PASS_STATIC |
| Platform compatibility | Linux amd64 | PASS_STATIC |
| Persist runtime ID/config | named volume + provisioner `.env` | IMPLEMENTED |
| Provision effective token | source-equivalent SHA-256 logic | IMPLEMENTED |
| Secret permissions/redaction | `0600`; redaction tests | PASS_AUTOMATED |
| Missing/incorrect auth tests | missing test and 401 test | PASS_AUTOMATED |
| Provider config bridge | env vars to `.env`/preset files | IMPLEMENTED |
| Provider live reachability | no URL/key supplied | BLOCKED |
| Model unavailable truthfulness | `model_not_configured` test | PASS_AUTOMATED |
| Native async/poll/stop | explicitly deferred | DEFERRED |
| SearXNG static network | same default network; research profile | PASS_STATIC |
| SearXNG live query | no live deployment | BLOCKED |
| Agentic preflight without HA | test passes | PASS_AUTOMATED |
| Smarthome missing HA | test fails | PASS_AUTOMATED |
| All profile behavior | preflight implementation | PASS_AUTOMATED |
| Compose validation | agentic/research config passed | PASS_STATIC |
| Preflight validation | agentic missing values fails | PASS_AUTOMATED |
| Full Python suite | 115 passed, 4 skipped | PASS_AUTOMATED |
| Browser suite | 13 passed | PASS_AUTOMATED |
| `git diff --check` | pass | PASS_AUTOMATED |
| Live deployment/acceptance | credentials absent | BLOCKED |
