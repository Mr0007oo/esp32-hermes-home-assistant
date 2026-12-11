# Smart-home security policy

## Credentials and identity

- Store `HOME_ASSISTANT_TOKEN` only in the assistant server environment.
- Never return the token to the browser, ESP32, Agent Zero, logs, or activity
  metadata.
- Require the existing admin/MCP authentication for Home Assistant APIs.
- Keep Home Assistant entity identity separate from ESP32 device identity.

## Capability policy

Routine operations are allowlisted by domain:

- lights, switches, input booleans: `turn_on`, `turn_off`, `toggle`
- fans: the same plus `set_percentage`
- locks: `lock`, `unlock`
- covers: `open_cover`, `close_cover`, `stop_cover`
- climate: `set_temperature`, `set_hvac_mode`

Arbitrary service calls, scripts, automations, templates, events, state writes,
administrative configuration, cameras, and private registry operations are not
exposed by the assistant control path. Destructive or privacy-sensitive
capabilities require a separately designed policy and approval flow.

Every accepted state-changing operation is followed by state verification.
Accepted HTTP responses without the expected resulting state are failures.
The unrelated page-fetch endpoint must not be used as a Home Assistant proxy;
its URL allowlist/SSRF hardening remains a separate security task.
