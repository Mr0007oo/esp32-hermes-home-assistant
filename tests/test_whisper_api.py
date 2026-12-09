import importlib.util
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


@pytest.mark.parametrize(
    ("content_type", "expected_suffix"),
    [("audio/webm;codecs=opus", ".webm"), ("audio/ogg", ".ogg")],
)
def test_raw_transcription_preserves_browser_audio_format(
    monkeypatch, content_type, expected_suffix
):
    observed = {}

    async def fake_transcribe(path):
        observed["suffix"] = Path(path).suffix
        return {"text": "test"}

    monkeypatch.setattr(whisper_api, "transcribe_path", fake_transcribe)
    response = TestClient(whisper_api.app).post(
        "/transcribe",
        content=b"browser audio",
        headers={"Content-Type": content_type},
    )
    assert response.status_code == 200
    assert observed["suffix"] == expected_suffix
