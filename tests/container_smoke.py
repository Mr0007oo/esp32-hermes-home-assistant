import http.cookiejar
import json
import os
import secrets
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid


IMAGE = os.getenv("HERMES_SMOKE_IMAGE", "esp32-hermes-home-assistant:mission-check")


def docker(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", *arguments],
        capture_output=True,
        check=True,
        text=True,
    )
    return result.stdout.strip()


def local_port(container_name: str, container_port: int) -> int:
    address = docker("port", container_name, f"{container_port}/tcp").splitlines()[0]
    return int(address.rsplit(":", 1)[1])


def request_json(url: str, opener=None, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    open_request = opener.open if opener else urllib.request.urlopen
    with open_request(request, timeout=5) as response:
        return response.status, json.loads(response.read())


def main() -> None:
    container_name = f"hermes-container-smoke-{uuid.uuid4().hex[:12]}"
    values = {
        "ADMIN_USERNAME": "container-smoke-admin",
        "ADMIN_PASSWORD": secrets.token_urlsafe(36),
        "ADMIN_SESSION_SECRET": secrets.token_urlsafe(36),
        "ESP32_API_KEY": secrets.token_urlsafe(36),
        "MCP_CLIENT_API_KEY": secrets.token_urlsafe(36),
        "ESP32_SIMULATION": "true",
        "OPENAI_BASE_URL": "",
        "OPENAI_API_KEY": "",
        "OPENAI_MODEL": "",
        "HERMES_BASE_URL": "",
        "HERMES_API_KEY": "",
        "CORS_ALLOWED_ORIGINS": "http://localhost",
    }
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as env_file:
        env_path = env_file.name
        env_file.write("".join(f"{key}={value}\n" for key, value in values.items()))
    os.chmod(env_path, 0o600)
    try:
        docker(
            "run",
            "--rm",
            "--detach",
            "--name",
            container_name,
            "--env-file",
            env_path,
            "-p",
            "127.0.0.1::8000",
            "-p",
            "127.0.0.1::8001",
            "-p",
            "127.0.0.1::8002",
            IMAGE,
        )
        api_port = local_port(container_name, 8000)
        whisper_port = local_port(container_name, 8001)
        kokoro_port = local_port(container_name, 8002)
        deadline = time.monotonic() + 150
        health_status = "starting"
        while time.monotonic() < deadline:
            health_status = docker(
                "inspect",
                "--format",
                "{{if .State.Health}}{{.State.Health.Status}}{{else}}missing{{end}}",
                container_name,
            )
            if health_status == "healthy":
                break
            if health_status == "unhealthy":
                raise RuntimeError("Combined container healthcheck reported unhealthy")
            time.sleep(2)
        if health_status != "healthy":
            raise TimeoutError("Combined container did not become healthy within 150 seconds")

        base_url = f"http://127.0.0.1:{api_port}"
        status, _ = request_json(f"{base_url}/api/health")
        if status != 200:
            raise RuntimeError("Assistant health endpoint did not return HTTP 200")
        status, whisper_health = request_json(f"http://127.0.0.1:{whisper_port}/health")
        if status != 200 or whisper_health["status"] != "not_loaded":
            raise RuntimeError("Whisper liveness/readiness endpoint returned an unexpected state")
        status, kokoro_health = request_json(f"http://127.0.0.1:{kokoro_port}/health")
        if status != 200 or kokoro_health["assets_present"]:
            raise RuntimeError("Kokoro health endpoint did not report absent optional local assets")

        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        status, login = request_json(
            f"{base_url}/api/auth/login",
            opener,
            {"username": values["ADMIN_USERNAME"], "password": values["ADMIN_PASSWORD"]},
        )
        if status != 200 or login["authenticated"] is not True:
            raise RuntimeError("Isolated container admin login failed")
        status, capabilities = request_json(f"{base_url}/api/capabilities", opener)
        if status != 200 or capabilities["brain_mode"] != "simulation":
            raise RuntimeError("Authenticated capabilities endpoint returned an unexpected mode")
        print(
            "Container smoke passed: Docker health, assistant/STT/TTS liveness, "
            "isolated admin login, and simulation capabilities."
        )
    finally:
        subprocess.run(["docker", "stop", "--time", "10", container_name], capture_output=True)
        os.unlink(env_path)


if __name__ == "__main__":
    main()
