# System Architecture

The server API remains the authentication and coordination boundary. Agent Zero, Home Assistant, SearXNG, Faster-Whisper, and Kokoro are separately addressable services. ESP32 firmware is a thin audio/hardware client. The browser dashboard owns only user-session playback and control.

## Service boundaries
- **Assistant API:** authentication, voice settings, session ownership, event normalization, dashboard routes, task state.
- **Agent Zero:** native lifecycle, browser, terminal, search, skills, projects, workspace, documents and testing.
- **Home Assistant:** authoritative smart-home entity registry and service execution.
- **Home Assistant service layer:** resolves visible entities, applies the
  capability policy, invokes actions, verifies resulting state, and emits
  normalized activity events. Direct ESP32 controls remain separate.
- **SearXNG:** preferred self-hosted search provider.
- **Faster-Whisper:** transcription.
- **Kokoro:** synthesis.
