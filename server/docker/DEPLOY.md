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
characters. Choose `IMAGE_PULL_POLICY=missing` (the default) to use the loaded images
without pulling when they are present. Then run:

```sh
docker network inspect freellm_0007-network >/dev/null 2>&1 || docker network create freellm_0007-network
docker compose up -d
docker compose ps
```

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
