# Mission 09 Home Assistant Live Acceptance

## Contract and routing

`HomeAssistantService` uses Bearer authentication, `/api/`,
`/api/states`, `/api/services`, and allowlisted
`/api/services/{domain}/{service}` operations. `BrainRouter` routes smart-home
requests independently of Agent Zero.

## Live result

**BLOCKED.** No Home Assistant container was running, no local image or token
was configured, and no reversible test entity was available.

The mocked service tests cover health, authentication, discovery, service
validation, operation failure, timeout, and post-action state verification.
They do not prove a real device operation or final state.
