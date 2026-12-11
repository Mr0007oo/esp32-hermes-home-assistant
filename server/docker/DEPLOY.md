# Docker image bundle deployment

Extract the bundle, enter `server/docker/`, and load its prebuilt images:

```sh
tar -xzf <bundle>.tar.gz
cd server/docker
docker load --input images.tar
cp .env.example .env
```

Edit `.env` before starting the services. Replace the example admin password
with a unique password; the session secret and API keys must be at least 32
characters. Choose `IMAGE_PULL_POLICY=missing` (the default) to use the loaded
images without pulling when they are present. Then run:

```sh
docker compose up -d
docker compose ps
```

For Agent Zero with self-hosted research, configure
`AGENT_ZERO_AUTH_LOGIN`, `AGENT_ZERO_AUTH_PASSWORD`,
`AGENT_ZERO_OTHER_BASE_URL`, `AGENT_ZERO_OTHER_MODEL`,
`AGENT_ZERO_OTHER_API_KEY`, and a random `SEARXNG_SECRET` of at least 32
bytes. Keep those values in local `.env` or Codespaces Secrets; do not commit
them. Validate both profiles and start the services with:

```sh
python preflight.py --env-file .env --profile agentic
python preflight.py --env-file .env --profile research
docker compose --profile agentic --profile research up -d assistant agent-zero searxng
```

The research profile pins SearXNG to the schema-reviewed image digest, mounts
`searxng/settings.yml` and `searxng/limiter.toml` read-only, enables HTML and
JSON formats, and keeps the SearXNG limiter enabled. The internal Valkey service
and its AOF volume back limiter counters; Valkey is not published to the host.
Only loopback proxy addresses are trusted. Direct Docker clients are rate-limited
using their peer IPs.

The bundle's `.env.example` already pins the matching image tag.

The bundle contains the combined image for the platform on which it was built
or pulled.
Create a separate bundle for `linux/amd64` and `linux/arm64` hosts using
`build-image-bundle.sh --platform linux/amd64` or
`build-image-bundle.sh --platform linux/arm64`. Both architectures are
published for versioned GHCR tags.

The image bundle does not include model files or credentials. Whisper downloads
its selected model on first use; configure Kokoro model/voice files or download
URLs in `.env`.
