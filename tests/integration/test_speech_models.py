import json
import difflib
import importlib.util
import os
import re
import subprocess
import tempfile
import time
import wave
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


if os.getenv("RUN_REAL_SPEECH_INTEGRATION") != "1":
    pytest.skip(
        "Set RUN_REAL_SPEECH_INTEGRATION=1 to download and exercise real speech models.",
        allow_module_level=True,
    )

os.environ.setdefault(
    "KOKORO_MODEL_URL",
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx",
)
os.environ.setdefault(
    "KOKORO_VOICES_URL",
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin",
)
ROOT = Path(__file__).resolve().parents[2]
PHRASE = "Hello Assistant, turn on the living room light."
MODEL_ROOT = Path(tempfile.gettempdir()) / "assistant-speech-models"
os.environ.setdefault("KOKORO_MODEL_PATH", str(MODEL_ROOT / "kokoro-v1.0.onnx"))
os.environ.setdefault("KOKORO_VOICES_PATH", str(MODEL_ROOT / "voices-v1.0.bin"))
os.environ.setdefault("WHISPER_MODEL_CACHE", str(MODEL_ROOT / "whisper"))
ARTIFACT_DIR = Path(
    os.getenv("SPEECH_INTEGRATION_ARTIFACT_DIR", str(Path(tempfile.gettempdir()) / "assistant-speech-artifacts"))
)
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_PATH = ARTIFACT_DIR / "speech-integration-report.json"
report = {
    "run_type": "real_speech_model_integration",
    "speech_source": "Kokoro-generated spoken fixture",
    "expected_text": PHRASE,
}


def load_module(name: str, path: Path):
    module_spec = importlib.util.spec_from_file_location(name, path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError(f"Could not load speech service module: {path}")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def save_report():
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


whisper = load_module("whisper_integration_app", ROOT / "server/docker/faster-whisper/app.py")
kokoro = load_module("kokoro_integration_app", ROOT / "server/docker/kokoro-onnx/app.py")


@pytest.fixture(scope="module")
def spoken_wav():
    started = time.monotonic()
    response = TestClient(kokoro.app).post(
        "/synthesize",
        json={"text": PHRASE, "language": "en-US", "gender": "female"},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("audio/wav")
    assert response.headers["x-voice-id"]
    with wave.open(BytesIO(response.content), "rb") as wav:
        assert wav.getnframes() > 0
        assert wav.getframerate() > 0
        assert wav.getnframes() / wav.getframerate() > 0.1
        duration_seconds = wav.getnframes() / wav.getframerate()
    (ARTIFACT_DIR / "hello-assistant.wav").write_bytes(response.content)
    report["tts"] = {
        "status": "PASS",
        "content_type": response.headers["content-type"],
        "voice_id": response.headers["x-voice-id"],
        "voice_fallback": response.headers["x-voice-fallback"],
        "duration_seconds": round(duration_seconds, 2),
        "cold_request_seconds": round(time.monotonic() - started, 2),
    }
    save_report()
    return response.content


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.casefold()).strip()


def assert_transcript_matches(text: str) -> None:
    assert text.strip()
    assert difflib.SequenceMatcher(None, normalize(PHRASE), normalize(text)).ratio() >= 0.65


def test_real_kokoro_synthesis_returns_playable_wav(spoken_wav):
    with wave.open(BytesIO(spoken_wav), "rb") as wav:
        assert wav.getnchannels() >= 1
        assert wav.getsampwidth() in {2, 3, 4}
        assert wav.getnframes() / wav.getframerate() > 0.1
    assert kokoro.model_status == "ready"


def test_real_whisper_transcribes_wav_and_browser_webm(spoken_wav):
    client = TestClient(whisper.app)
    before = client.get("/health").json()
    assert before["ready"] is False
    assert before["status"] == "not_loaded"

    start = time.monotonic()
    wav_response = client.post(
        "/transcribe", content=spoken_wav, headers={"Content-Type": "audio/wav"}
    )
    first_inference_seconds = time.monotonic() - start
    assert wav_response.status_code == 200, wav_response.text
    assert_transcript_matches(wav_response.json()["text"])
    report["stt"] = {
        "model": before["model"],
        "wav_transcript": wav_response.json()["text"],
        "first_request_seconds": round(first_inference_seconds, 2),
    }

    start = time.monotonic()
    repeated = client.post(
        "/transcribe", content=spoken_wav, headers={"Content-Type": "audio/wav"}
    )
    repeated_seconds = time.monotonic() - start
    assert repeated.status_code == 200, repeated.text
    assert_transcript_matches(repeated.json()["text"])
    report["stt"]["repeated_transcript"] = repeated.json()["text"]
    report["stt"]["repeated_request_seconds"] = round(repeated_seconds, 2)
    assert client.get("/health").json()["ready"] is True
    assert whisper.model_status == "ready"

    webm = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "wav",
            "-i",
            "pipe:0",
            "-c:a",
            "libopus",
            "-f",
            "webm",
            "pipe:1",
        ],
        input=spoken_wav,
        capture_output=True,
        check=True,
        timeout=60,
    ).stdout
    browser_response = client.post(
        "/transcribe",
        content=webm,
        headers={"Content-Type": "audio/webm;codecs=opus"},
    )
    assert browser_response.status_code == 200, browser_response.text
    assert_transcript_matches(browser_response.json()["text"])
    report["stt"]["browser_webm_transcript"] = browser_response.json()["text"]
    report["stt"]["webm_content_type"] = "audio/webm;codecs=opus"
    report["stt"]["status"] = "PASS"
    save_report()
