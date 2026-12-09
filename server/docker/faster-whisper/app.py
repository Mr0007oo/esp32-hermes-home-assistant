import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile

app = FastAPI(title="Faster Whisper STT")
model = None


def get_model():
    global model
    if model is None:
        from faster_whisper import WhisperModel

        model = WhisperModel(
            os.getenv("WHISPER_MODEL", "base"),
            device=os.getenv("WHISPER_DEVICE", "cpu"),
            compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
            download_root=os.getenv("WHISPER_MODEL_CACHE", "/models/whisper"),
        )
    return model


@app.get("/health")
async def health():
    return {"ok": True, "loaded": model is not None, "model": os.getenv("WHISPER_MODEL", "base")}


async def transcribe_path(path: str) -> dict:
    try:
        segments, info = get_model().transcribe(path, beam_size=5)
        text = " ".join(segment.text.strip() for segment in segments).strip()
        return {"text": text, "language": info.language, "language_probability": info.language_probability}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech transcription failed: {exc}") from exc


@app.post("/transcribe")
async def transcribe_raw(request: Request):
    content = await request.body()
    if not content:
        raise HTTPException(status_code=400, detail="Audio body is empty")
    content_type = request.headers.get("content-type", "").lower()
    suffix = next(
        (
            extension
            for media_type, extension in (
                ("wav", ".wav"),
                ("webm", ".webm"),
                ("ogg", ".ogg"),
                ("mp4", ".mp4"),
                ("mpeg", ".mp3"),
            )
            if media_type in content_type
        ),
        ".audio",
    )
    with tempfile.NamedTemporaryFile(suffix=suffix) as audio:
        audio.write(content)
        audio.flush()
        return await transcribe_path(audio.name)


@app.post("/transcribe/upload")
async def transcribe_upload(file: UploadFile = File(...)):
    suffix = Path(file.filename or "audio.wav").suffix or ".audio"
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded audio is empty")
    with tempfile.NamedTemporaryFile(suffix=suffix) as audio:
        audio.write(content)
        audio.flush()
        return await transcribe_path(audio.name)
