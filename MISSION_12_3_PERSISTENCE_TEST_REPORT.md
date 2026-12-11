# Mission 12.3 persistence test report

**Mission:** ARIN-VOICE-OP-012.3

## SearXNG configuration persistence

- `settings.yml` and `limiter.toml` are repository bind mounts, read-only in the container; host file modes are `0644` and contain no secrets.
- The settings survived `docker compose restart searxng` and `docker compose up --force-recreate searxng`.
- After restart/recreation, Assistant JSON searches returned results and Agent Zero's mounted helper independently returned results.
- The final runtime loaded JSON formats, the limiter policy, and `valkey://valkey:6379/0`; Valkey initialization and `PING` succeeded.

## Persistent credentials and data

- Codespaces `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL` were present and mapped to `AGENT_ZERO_OTHER_API_KEY`, `AGENT_ZERO_OTHER_BASE_URL`, and `AGENT_ZERO_OTHER_MODEL` without displaying values.
- The Mission 12.1 provisioner stored `API_KEY_OTHER`, model preset, runtime ID, and matching token in the isolated named Agent Zero volume.
- In-container checks confirmed provider key/base/model equality, source-derived runtime token equality, and mode `0600` on the Agent Zero `.env` and outbound-key file.
- Agent Zero was restarted independently; readiness and authenticated API checks passed afterward.
- The persistent Agent Zero and Valkey volumes were retained during cleanup. No test-only preset or provider secret was removed from the persistent Agent Zero volume.

## Rate limiting

The default SearXNG JSON query-string API limit was observed at four requests per peer IP per hour. This led to a `429` during repeated test probes. Internal clients now use SearXNG's normal POST-form JSON contract, which remains protected by the configured burst and long-window IP limits. No global limiter disablement, IP passlist, or arbitrary forwarded-IP trust was introduced.
