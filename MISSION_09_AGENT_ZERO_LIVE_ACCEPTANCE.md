# Mission 09 Agent Zero Live Acceptance

## Contract

The backend uses the source-backed Agent Zero contract documented in
`docs/engineering/AGENT_ZERO_API_CONTRACT.md`: `POST /api/message`,
`X-API-KEY`, `text`, `context`, and `message_id`, plus `/api/health`.

## Live result

**BLOCKED.** No Agent Zero container was running, the image was not present
locally, and no API key or configured live instance was available. Remote image
manifest availability does not prove that the selected image starts or exposes
the expected API.

Therefore the following remain unverified:

- actual research task execution;
- browser/search execution and source retrieval;
- artifact retrieval;
- live context continuation;
- upstream task cancellation;
- real latency and timeout behavior.

Mocked contract tests and router tests passed, but are not live acceptance.
