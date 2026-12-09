import difflib
import http.server
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import wave
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright


if os.getenv("RUN_REAL_VOICE_PIPELINE") != "1":
    pytest.skip(
        "Set RUN_REAL_VOICE_PIPELINE=1 to run the microphone-to-playback integration.",
        allow_module_level=True,
    )

ROOT = Path(__file__).resolve().parents[2]
WHISPER_DIR = ROOT / "server/docker/faster-whisper"
KOKORO_DIR = ROOT / "server/docker/kokoro-onnx"
ASSISTANT_DIR = ROOT / "server/docker/assistant-mcp-server"
INPUT_TEXT = "Hello Hermes, tell me your name and what you can do."
MOCK_REPLY = (
    "I am Hermes, your home assistant. I can answer questions and describe device "
    "status; hardware actions remain subject to approval."
)
ARTIFACT_DIR = Path(
    os.getenv(
        "SPEECH_INTEGRATION_ARTIFACT_DIR",
        str(Path(os.getenv("TMPDIR", "/tmp")) / "hermes-speech-artifacts"),
    )
)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for_health(url: str, process: subprocess.Popen, timeout: float = 45) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Test service exited with status {process.returncode}")
        try:
            with httpx.Client(timeout=1) as client:
                response = client.get(url)
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise TimeoutError(f"Test service did not become ready: {url}")


def stop_process(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def normalized(text: str) -> str:
    return " ".join(
        "".join(character for character in text.casefold() if character.isalnum() or character == " ").split()
    )


def test_real_microphone_stt_mocked_llm_kokoro_and_browser_playback():
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    ports = {name: free_port() for name in ("mock", "whisper", "kokoro", "assistant")}
    provider_requests = []

    class MockProviderHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            provider_requests.append(
                {
                    "path": self.path,
                    "authorization": self.headers.get("Authorization"),
                    "body": body,
                }
            )
            payload = json.dumps(
                {"choices": [{"message": {"role": "assistant", "content": MOCK_REPLY}}]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, _format, *_args):
            return

    provider = http.server.ThreadingHTTPServer(("127.0.0.1", ports["mock"]), MockProviderHandler)
    provider_thread = threading.Thread(target=provider.serve_forever, daemon=True)
    provider_thread.start()

    credentials = {
        "ADMIN_USERNAME": "voice-integration-admin",
        "ADMIN_PASSWORD": secrets.token_urlsafe(36),
        "ADMIN_SESSION_SECRET": secrets.token_urlsafe(36),
        "ESP32_API_KEY": secrets.token_urlsafe(36),
        "MCP_CLIENT_API_KEY": secrets.token_urlsafe(36),
    }
    model_env = {
        "WHISPER_MODEL": "base",
        "WHISPER_MODEL_CACHE": os.getenv(
            "WHISPER_MODEL_CACHE", str(Path(os.getenv("TMPDIR", "/tmp")) / "hermes-speech-models/whisper")
        ),
        "WHISPER_MAX_AUDIO_BYTES": "26214400",
        "WHISPER_REQUEST_TIMEOUT_SECONDS": "300",
        "KOKORO_MODEL_PATH": os.getenv(
            "KOKORO_MODEL_PATH", str(Path(os.getenv("TMPDIR", "/tmp")) / "hermes-speech-models/kokoro-v1.0.onnx")
        ),
        "KOKORO_VOICES_PATH": os.getenv(
            "KOKORO_VOICES_PATH", str(Path(os.getenv("TMPDIR", "/tmp")) / "hermes-speech-models/voices-v1.0.bin")
        ),
        "KOKORO_MODEL_URL": os.getenv(
            "KOKORO_MODEL_URL",
            "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx",
        ),
        "KOKORO_VOICES_URL": os.getenv(
            "KOKORO_VOICES_URL",
            "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin",
        ),
        "KOKORO_DOWNLOAD_TIMEOUT_SECONDS": "600",
        "KOKORO_REQUEST_TIMEOUT_SECONDS": "300",
        "TTS_LANGUAGE": "en-US",
        "TTS_GENDER": "female",
    }
    inherited_env = {
        key: value
        for key, value in os.environ.items()
        if key
        in {
            "HOME",
            "HF_HOME",
            "HF_HUB_CACHE",
            "HUGGINGFACE_HUB_CACHE",
            "LD_LIBRARY_PATH",
            "OMP_NUM_THREADS",
            "PATH",
            "PYTHONUNBUFFERED",
            "REQUESTS_CA_BUNDLE",
            "SSL_CERT_FILE",
            "TMPDIR",
        }
    }
    service_env = inherited_env.copy()
    service_env.update(model_env)
    assistant_env = inherited_env.copy()
    assistant_env.update(
        {
            "UNIT_TEST_MODE": "false",
            **credentials,
            "ESP32_BASE_URL": "",
            "ESP32_SIMULATION": "true",
            "REQUIRE_COMMAND_APPROVAL": "true",
            "HERMES_BASE_URL": "",
            "HERMES_API_KEY": "",
            "CORS_ALLOWED_ORIGINS": f"http://127.0.0.1:{ports['assistant']}",
            "OPENAI_BASE_URL": f"http://127.0.0.1:{ports['mock']}/v1",
            "OPENAI_API_KEY": "local-mock-token",
            "OPENAI_MODEL": "hermes-test-mock",
            "WHISPER_BASE_URL": f"http://127.0.0.1:{ports['whisper']}",
            "KOKORO_BASE_URL": f"http://127.0.0.1:{ports['kokoro']}",
            "PYTHONPATH": os.pathsep.join(
                (str(ASSISTANT_DIR), assistant_env.get("PYTHONPATH", ""))
            ),
        }
    )
    services = []
    service_logs = []
    browser = None
    try:
        whisper_env = {**service_env, "PYTHONPATH": str(WHISPER_DIR)}
        kokoro_env = {**service_env, "PYTHONPATH": str(KOKORO_DIR)}
        whisper_log = (ARTIFACT_DIR / "voice-pipeline-whisper.log").open("w")
        kokoro_log = (ARTIFACT_DIR / "voice-pipeline-kokoro.log").open("w")
        service_logs.extend((whisper_log, kokoro_log))
        services.extend(
            [
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "app:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(ports["whisper"]),
                    ],
                    cwd=WHISPER_DIR,
                    env=whisper_env,
                    stdout=whisper_log,
                    stderr=subprocess.STDOUT,
                ),
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "app:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(ports["kokoro"]),
                    ],
                    cwd=KOKORO_DIR,
                    env=kokoro_env,
                    stdout=kokoro_log,
                    stderr=subprocess.STDOUT,
                ),
            ]
        )
        wait_for_health(f"http://127.0.0.1:{ports['whisper']}/health", services[0])
        wait_for_health(f"http://127.0.0.1:{ports['kokoro']}/health", services[1])
        assistant_log = (ARTIFACT_DIR / "voice-pipeline-assistant.log").open("w")
        service_logs.append(assistant_log)
        services.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(ports["assistant"]),
                ],
                cwd=ASSISTANT_DIR,
                env=assistant_env,
                stdout=assistant_log,
                stderr=subprocess.STDOUT,
            )
        )
        api_base = f"http://127.0.0.1:{ports['assistant']}"
        wait_for_health(f"{api_base}/api/health", services[2])

        input_response = httpx.post(
            f"http://127.0.0.1:{ports['kokoro']}/synthesize",
            json={"text": INPUT_TEXT, "language": "en-US", "gender": "female"},
            timeout=300,
        )
        assert input_response.status_code == 200, input_response.text
        input_path = ARTIFACT_DIR / "voice-pipeline-input.wav"
        input_path.write_bytes(input_response.content)
        with wave.open(BytesIO(input_response.content), "rb") as wav:
            input_duration = wav.getnframes() / wav.getframerate()

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=True,
                args=[
                    "--use-fake-device-for-media-stream",
                    "--use-fake-ui-for-media-stream",
                    "--autoplay-policy=no-user-gesture-required",
                    f"--use-file-for-fake-audio-capture={input_path}",
                ],
            )
            context = browser.new_context()
            context.grant_permissions(["microphone"], origin=api_base)
            page = context.new_page()
            page.goto(api_base)
            page.locator("#apiBase").fill(api_base)
            page.locator("#username").fill(credentials["ADMIN_USERNAME"])
            page.locator("#password").fill(credentials["ADMIN_PASSWORD"])
            page.get_by_role("button", name="Secure Login").click()
            expect(page.locator("#app")).to_be_visible(timeout=15000)
            capabilities = page.request.get(f"{api_base}/api/capabilities").json()
            assert capabilities["brain_mode"] == "openai_compatible"

            tts_response = {}

            def capture_tts(response):
                if response.url.endswith("/api/audio/tts"):
                    tts_response["status"] = response.status
                    tts_response["headers"] = response.headers
                    tts_response["body"] = response.body()

            page.on("response", capture_tts)
            started = time.monotonic()
            page.get_by_role("button", name="Toggle Mic").click()
            expect(page.locator("#micStatus")).to_have_text("RECORDING")
            page.wait_for_timeout(int((input_duration + 1.2) * 1000))
            page.get_by_role("button", name="Toggle Mic").click()
            expect(page.locator("#transcript")).to_contain_text(
                "Hello Hermes", timeout=60000
            )
            expect(page.locator("#chatLog")).to_contain_text(MOCK_REPLY, timeout=60000)
            page.wait_for_function(
                "() => { const player = document.querySelector('#audioReply'); "
                "return player.readyState >= 2 && Number.isFinite(player.duration) && player.duration > 0; }",
                timeout=60000,
            )
            player_state = page.evaluate(
                "() => ({paused: document.querySelector('#audioReply').paused, "
                "duration: document.querySelector('#audioReply').duration, "
                "currentTime: document.querySelector('#audioReply').currentTime})"
            )
            if player_state["paused"]:
                page.locator("#audioReply").evaluate("(player) => player.play()")
            page.wait_for_function(
                "() => { const player = document.querySelector('#audioReply'); "
                "return player.currentTime >= 0.2 || player.ended; }",
                timeout=15000,
            )
            page.screenshot(path=str(ARTIFACT_DIR / "voice-pipeline-browser.png"), full_page=True)
            elapsed = time.monotonic() - started
            transcript = page.locator("#transcript").inner_text()
            player_state = page.evaluate(
                "() => ({paused: document.querySelector('#audioReply').paused, "
                "duration: document.querySelector('#audioReply').duration, "
                "currentTime: document.querySelector('#audioReply').currentTime, "
                "readyState: document.querySelector('#audioReply').readyState})"
            )
            context.close()
            browser.close()
            browser = None

        assert difflib.SequenceMatcher(None, normalized(INPUT_TEXT), normalized(transcript)).ratio() >= 0.65
        assert provider_requests
        assert provider_requests[0]["path"] == "/v1/chat/completions"
        assert provider_requests[0]["authorization"] == "Bearer local-mock-token"
        assert provider_requests[0]["body"]["model"] == "hermes-test-mock"
        assert provider_requests[0]["body"]["messages"][-1]["content"] == transcript
        assert tts_response["status"] == 200
        assert tts_response["headers"]["content-type"].startswith("audio/wav")
        tts_path = ARTIFACT_DIR / "voice-pipeline-response.wav"
        tts_path.write_bytes(tts_response["body"])
        with wave.open(BytesIO(tts_response["body"]), "rb") as wav:
            response_duration = wav.getnframes() / wav.getframerate()

        report = {
            "status": "PASS",
            "speech_source": "Kokoro-generated WAV supplied to Chromium fake microphone; no prompt was typed",
            "input_text": INPUT_TEXT,
            "stt_transcript": transcript,
            "brain_mode": capabilities["brain_mode"],
            "llm_provider": "local OpenAI-compatible test mock; live provider credentials unavailable",
            "assistant_response": MOCK_REPLY,
            "tts": {
                "content_type": tts_response["headers"]["content-type"],
                "voice_id": tts_response["headers"].get("x-voice-id"),
                "duration_seconds": round(response_duration, 2),
            },
            "browser_playback": {
                "started": not player_state["paused"] or player_state["currentTime"] > 0,
                "duration_seconds": round(player_state["duration"], 2),
                "current_time_seconds": round(player_state["currentTime"], 2),
                "ready_state": player_state["readyState"],
            },
            "pipeline_elapsed_seconds": round(elapsed, 2),
        }
        (ARTIFACT_DIR / "voice-pipeline-report.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Voice pipeline evidence: {ARTIFACT_DIR}")
    finally:
        if browser is not None:
            browser.close()
        for process in reversed(services):
            stop_process(process)
        for log in service_logs:
            log.close()
        provider.shutdown()
        provider.server_close()
        provider_thread.join(timeout=5)
