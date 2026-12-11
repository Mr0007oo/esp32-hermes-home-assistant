# Mission 10 Deployment Baseline

Audit timestamp: 2026-12-10T16:47:36Z

## Host

| Property | Observation |
|---|---|
| OS/kernel | Linux 6.8.0-1070-azure x86_64 |
| CPUs | 2 |
| Memory | 7.8 GiB total, 4.4 GiB available at inspection |
| Swap | 0 B |
| Storage | 32 GiB filesystem, 14 GiB available |
| Docker client/server | 29.9.2-2 |
| Docker Compose | v5.6.1 |
| GPU | No GPU exposed |

## Docker state

No containers or Docker volumes were present. The only local image was the
historical `esp32-hermes-mission04-review:latest` image (1.5 GB); it was not
used for Mission 10 deployment.

Remote multi-architecture manifest observations:

- Agent Zero index: `sha256:0490714bf25bf481ea50d59ead21acec04344cee410a86b4e159908cb92ed8a2`;
  amd64 manifest `sha256:28a9a19e3168d44d53c78fb1a6c7cf086c9e7d6d621d906660d5ec1170d065c1`.
- Home Assistant stable index: `sha256:fabc5f84d03dec802ed41cf744f6b66440d5b02a93ab5760d30e6b18d0abd630`;
  amd64 manifest `sha256:0a3a7badf29b52b8dc757e75f655252735d1b90a6858182befbb70a73161662b`.
- Assistant latest index: `sha256:bbdccb85a31dbd7792a3190dd598f6a97ba0a135b69f42075ebef1b19fb1cbbd`;
  amd64 manifest `sha256:81ed2817915f78b5c2843b9a5902f160e6c7fbb7a329a15b03f3b43c613824e9e`.

These are remote manifest observations, not deployed image evidence.

## Configuration gate

`server/docker/.env` is absent. The template contains placeholder dashboard
secrets, an empty Agent Zero API key, an empty Home Assistant token, and no
ESP32 URL. Deployment was therefore not authorized.

The Compose file requires the local `.env` through `env_file`; configuration
with a temporary copy of the template passed with exit code 0, but that is not
a valid deployment configuration.
