# Mission 07 Remediation Plan

## P0 — before end-to-end acceptance

1. Provide isolated Agent Zero and Home Assistant test instances with
   credentials and reversible test data; run the opt-in live tests and capture
   task IDs, state verification, source URLs, and failure behavior.
2. Implement and test a coordinator for combined Agent Zero/Home Assistant
   requests, with explicit correlation and partial-failure semantics.
3. Expose the required `/home`, `/devices`, `/connect`, `/flasher`, and
   `/secrets` routes or formally revise the acceptance contract; add route-level
   browser tests.
4. Validate the ESP32 microphone, push-to-talk, Wi-Fi recovery, speaker, and
   authentication path on actual hardware.

## P1 — reliability and UX

1. Add an activity-driven narration scheduler with priority, cancellation,
   sentence boundaries, generation ownership, and authenticated client
   isolation.
2. Add a live authenticated WebSocket acceptance test and verify dashboard
   closure does not incorrectly cancel backend work.
3. Add Agent Zero native lifecycle support if upstream exposes it; otherwise
   keep request-boundary limitations explicit.
4. Add Home Assistant WebSocket subscriptions and registry integration only
   where the upstream contract and security policy justify them.

## P2 — security hardening

1. Complete a separate SSRF review and enforce URL scheme/host/network
   restrictions for `/api/research/page`.
2. Exercise independent container restart and secret injection in a disposable
   deployment without printing credentials.

The current system should not be declared ready for end-to-end user acceptance
until P0 items are addressed.
