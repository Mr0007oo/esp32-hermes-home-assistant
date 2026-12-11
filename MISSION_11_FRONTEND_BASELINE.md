# Mission 11 Frontend Baseline

The frontend is a vanilla HTML/CSS/ES-module application in
`web/mcp-wrapper/index.html` and `wrapper.js`. The backend serves the same
console at `/` and now serves the same application entry point at `/home`,
`/devices`, `/connect`, `/flasher`, and `/secrets`. Unknown paths remain 404.

Existing backend contracts reused:

- `/api/status`, `/api/capabilities`, `/api/voice`, `/api/activity`;
- `/api/devices` and `/api/home-assistant/entities`;
- `/api/agent-zero/health` and `/api/home-assistant/health`;
- `/api/configuration/status` (new, boolean-only configuration status);
- existing authenticated audio, approval, device, and WebSocket endpoints.

The existing root console remains backward compatible. Route views filter the
same sections rather than duplicating APIs or state. The browser test server
used by legacy tests still serves the wrapper as a static origin; direct route
tests target the backend origin, which is the deployment serving nested paths.
