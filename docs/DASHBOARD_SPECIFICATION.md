# Dashboard Specification

Required routes:
- `/home`: chat, audio, task status, activity timeline and artifacts.
- `/devices`: ESP32 and Home Assistant entities, diagnostics and rename controls.
- `/connect`: Wi-Fi discovery and credential submission.
- `/flasher`: Web Serial/OTA build selection and verified progress.
- `/secrets`: masked, server-side integration settings and connection tests.

The current implementation has a single `/` dashboard. Route registration and navigation are implementation work remaining.
