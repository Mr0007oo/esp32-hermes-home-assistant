import concurrent.futures
import importlib.util
import sys
import time
import types
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

WHISPER_APP = (
    Path(__file__).resolve().parents[1]
    / "server/docker/faster-whisper/app.py"
)
spec = importlib.util.spec_from_file_location("faster_whisper_api", WHISPER_APP)
whisper_api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(whisper_api)


@pytest.fixture
def client():
    return TestClient(whisper_api.app)


def reset_model(monkeypatch):
    monkeypatch.setattr(whisper_api, "model", None)
    monkeypatch.setattr(whisper_api, "model_status", "not_loaded")
    monkeypatch.setattr(whisper_api, "model_error", None)


def test_health_reports_not_loaded_before_initialization(client, monkeypatch):
    reset_model(monkeypatch)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "loaded": False,
        "ready": False,
        "status": "not_loaded",
        "error": None,
        "model": "base",
    }


@pytest.mark.parametrize(
    ("content_type", "expected_suffix"),
    [
        ("audio/wav", ".wav"),
        ("audio/webm;codecs=opus", ".webm"),
        ("audio/ogg", ".ogg"),
        ("audio/mp4", ".mp4"),
    ],
)
def test_raw_transcription_preserves_audio_format(
    client, monkeypatch, content_type, expected_suffix
):
    observed = {}

    async def fake_transcribe(content, suffix):
        observed.update(content=content, suffix=suffix)
        return {"text": "spoken words"}

    monkeypatch.setattr(whisper_api, "transcribe_content", fake_transcribe)
    response = client.post(
        "/transcribe",
        content=b"audio bytes",
        headers={"Content-Type": content_type},
    )

    assert response.status_code == 200
    assert observed == {"content": b"audio bytes", "suffix": expected_suffix}


def test_upload_prefers_supported_filename_extension(client, monkeypatch):
    observed = {}

    async def fake_transcribe(content, suffix):
        observed.update(content=content, suffix=suffix)
        return {"text": "spoken words"}

    monkeypatch.setattr(whisper_api, "transcribe_content", fake_transcribe)
    response = client.post(
        "/transcribe/upload",
        files={"file": ("recording.webm", b"audio bytes", "application/octet-stream")},
    )

    assert response.status_code == 200
    assert observed == {"content": b"audio bytes", "suffix": ".webm"}


def test_rejects_empty_and_oversized_audio(client, monkeypatch):
    monkeypatch.setattr(whisper_api, "MAX_AUDIO_BYTES", 4)

    empty = client.post("/transcribe", content=b"", headers={"Content-Type": "audio/wav"})
    oversized = client.post(
        "/transcribe", content=b"12345", headers={"Content-Type": "audio/wav"}
    )
    oversized_upload = client.post(
        "/transcribe/upload",
        files={"file": ("recording.wav", b"12345", "audio/wav")},
    )

    assert empty.status_code == 400
    assert oversized.status_code == 413
    assert oversized_upload.status_code == 413


def test_rejects_empty_upload(client):
    response = client.post(
        "/transcribe/upload",
        files={"file": ("recording.wav", b"", "audio/wav")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Audio body is empty"


def test_temp_audio_file_is_removed_after_transcription(client, monkeypatch, tmp_path):
    monkeypatch.setattr(whisper_api.tempfile, "tempdir", str(tmp_path))
    paths = []

    def fake_transcribe(path):
        paths.append(Path(path))
        return {"text": "spoken words"}

    monkeypatch.setattr(whisper_api, "_transcribe_file", fake_transcribe)
    response = client.post(
        "/transcribe", content=b"audio bytes", headers={"Content-Type": "audio/wav"}
    )

    assert response.status_code == 200
    assert len(paths) == 1
    assert not paths[0].exists()


def test_model_initializes_once_under_concurrent_requests(monkeypatch, tmp_path):
    reset_model(monkeypatch)
    monkeypatch.setenv("WHISPER_MODEL_CACHE", str(tmp_path))
    created = []
    model_instance = object()

    class FakeWhisperModel:
        def __new__(cls, *args, **kwargs):
            created.append((args, kwargs))
            time.sleep(0.02)
            return model_instance

    monkeypatch.setitem(
        sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=FakeWhisperModel)
    )
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        instances = list(executor.map(lambda _: whisper_api.get_model(), range(16)))

    assert len(created) == 1
    assert all(instance is model_instance for instance in instances)
    assert whisper_api.model_status == "ready"


def test_initialization_failure_is_visible_and_retryable(monkeypatch, tmp_path):
    reset_model(monkeypatch)
    monkeypatch.setenv("WHISPER_MODEL_CACHE", str(tmp_path))

    class BrokenWhisperModel:
        def __init__(self, *args, **kwargs):
            raise OSError("model cache unavailable")

    monkeypatch.setitem(
        sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=BrokenWhisperModel)
    )
    with pytest.raises(whisper_api.ModelInitializationError, match="model cache unavailable"):
        whisper_api.get_model()

    assert whisper_api.model_status == "failed"
    assert "model cache unavailable" in whisper_api.model_error


def test_first_and_repeated_transcription_report_ready_model(client, monkeypatch):
    class FakeModel:
        def __init__(self):
            self.calls = 0

        def transcribe(self, path, beam_size):
            self.calls += 1
            return (
                iter([types.SimpleNamespace(text=" Hello Assistant ")]),
                types.SimpleNamespace(language="en", language_probability=0.99),
            )

    fake_model = FakeModel()
    monkeypatch.setattr(whisper_api, "model", fake_model)
    monkeypatch.setattr(whisper_api, "model_status", "ready")
    monkeypatch.setattr(whisper_api, "_transcribe_file", whisper_api._transcribe_file)

    for _ in range(2):
        response = client.post(
            "/transcribe", content=b"audio bytes", headers={"Content-Type": "audio/wav"}
        )
        assert response.status_code == 200
        assert response.json() == {
            "text": "Hello Assistant",
            "language": "en",
            "language_probability": 0.99,
        }

    assert fake_model.calls == 2
    assert client.get("/health").json()["ready"] is True


def test_invalid_audio_returns_a_client_error(client, monkeypatch):
    class InvalidAudioModel:
        def transcribe(self, path, beam_size):
            raise RuntimeError("Failed to decode audio.")

    monkeypatch.setattr(whisper_api, "model", InvalidAudioModel())
    response = client.post(
        "/transcribe", content=b"not audio", headers={"Content-Type": "audio/wav"}
    )

    assert response.status_code == 422
    assert "supported audio format" in response.json()["detail"]
