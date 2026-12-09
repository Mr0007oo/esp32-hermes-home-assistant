#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 [--build|--pull] [--platform linux/amd64|linux/arm64] [output.tar.gz]"
}

action=pull
platform=
output=esp32-hermes-images.tar.gz
while (($#)); do
  case "$1" in
    --build|--pull)
      action="${1#--}"
      shift
      ;;
    --platform)
      if (($# < 2)); then usage >&2; exit 2; fi
      platform="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    -*)
      usage >&2
      exit 2
      ;;
    *)
      output="$1"
      shift
      ;;
  esac
done

cd "$(dirname "$0")"
if [[ ! -f .env ]]; then
  echo "Missing server/docker/.env. Copy .env.example to .env and configure secrets first." >&2
  exit 1
fi

if [[ -n "$platform" ]]; then
  export DOCKER_DEFAULT_PLATFORM="$platform"
fi

if [[ "$action" == build ]]; then
  docker compose build
else
  docker compose pull
fi

mapfile -t images < <(docker compose config --images | sort -u)
if ((${#images[@]} == 0)); then
  echo "Compose did not resolve any container images." >&2
  exit 1
fi

output_dir="$(dirname "$output")"
mkdir -p "$output_dir"
output_dir="$(cd "$output_dir" && pwd)"
output="$output_dir/$(basename "$output")"
if [[ -e "$output" ]]; then
  echo "Refusing to overwrite existing bundle: $output" >&2
  exit 1
fi

bundle_dir="$(mktemp -d)"
trap 'rm -rf "$bundle_dir"' EXIT
mkdir -p "$bundle_dir/server/docker"
docker save --output "$bundle_dir/server/docker/images.tar" "${images[@]}"
cp docker-compose.yml .env.example DEPLOY.md "$bundle_dir/server/docker/"
printf '%s\n' "${images[@]}" > "$bundle_dir/server/docker/images.txt"
tar -czf "$output" -C "$bundle_dir" .
echo "Created deployment bundle: $output"
