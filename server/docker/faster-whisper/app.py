import asyncio
import os
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile

app = FastAPI(title="Faster Whisper STT")
model = None
model_lock = threading.Lock()
model_status = "not_loaded"
model_error = None
MAX_AUDIO_BYTES = int(os.getenv("WHISPER_MAX_AUDIO_BYTES", str(25 * 1024 * 1024)))
TRANSCRIPTION_TIMEOUT_SECONDS = float(os.getenv("WHISPER_REQUEST_TIMEOUT_SECONDS", "120"))

if MAX_AUDIO_BYTES < 1:
    raise ValueError("WHISPER_MAX_AUDIO_BYTES must be positive")
if TRANSCRIPTION_TIMEOUT_SECONDS <= 0:
    raise ValueError("WHISPER_REQUEST_TIMEOUT_SECONDS must be positive")


class ModelInitializationError(RuntimeError):
    pass


def get_model():
    global model, model_status, model_error
    if model is not None:
        return model
    with model_lock:
        if model is not None:
            return model
        model_status = "loading"
        model_error = None
        try:
            from faster_whisper import WhisperModel

            model_cache = Path(os.getenv("WHISPER_MODEL_CACHE", "/models/whisper"))
            model_cache.mkdir(parents=True, exist_ok=True)
            if not os.access(model_cache, os.W_OK):
                raise PermissionError(f"Model cache is not writable: {model_cache}")
            model = WhisperModel(
                os.getenv("WHISPER_MODEL", "base"),
                device=os.getenv("WHISPER_DEVICE", "cpu"),
                compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
                download_root=str(model_cache),
            )
            model_status = "ready"
            return model
        except Exception as exc:
            model_status = "failed"
            model_error = f"{type(exc).__name__}: {exc}"
            raise ModelInitializationError(model_error) from exc


def _is_audio_decode_error(exc: Exception) -> bool:
    message = str(exc).casefold()
    return (
        exc.__class__.__module__.startswith("av.error")
        or any(
            marker in message
            for marker in (
                "failed to decode audio",
                "invalid data found",
                "could not be opened",
                "no audio stream",
            )
        )
    )


def _transcribe_file(path: str) -> dict:
    try:
        segments, info = get_model().transcribe(path, beam_size=5)
        text = " ".join(segment.text.strip() for segment in segments).strip()
        if not text:
            raise HTTPException(status_code=422, detail="No speech was detected in the audio")
        return {
            "text": text,
            "language": info.language,
            "language_probability": info.language_probability,
        }
    except ModelInitializationError as exc:
        raise HTTPException(status_code=503, detail=f"Speech model initialization failed: {exc}") from exc
    except HTTPException:
        raise
    except Exception as exc:
        if _is_audio_decode_error(exc):
            raise HTTPException(status_code=422, detail="Audio could not be decoded; use a supported audio format") from exc
        raise HTTPException(status_code=500, detail=f"Speech transcription failed: {type(exc).__name__}: {exc}") from exc


def _transcribe_content(content: bytes, suffix: str) -> dict:
    with tempfile.NamedTemporaryFile(suffix=suffix) as audio:
        audio.write(content)
        audio.flush()
        return _transcribe_file(audio.name)


async def transcribe_content(content: bytes, suffix: str) -> dict:
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(_transcribe_content, content, suffix),
            timeout=TRANSCRIPTION_TIMEOUT_SECONDS,
        )
    except TimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail=f"Speech transcription exceeded {TRANSCRIPTION_TIMEOUT_SECONDS:g} seconds",
        ) from exc


def _audio_suffix(content_type: str, filename: str | None = None) -> str:
    allowed = {".wav", ".webm", ".ogg", ".mp4", ".m4a", ".mp3"}
    filename_suffix = Path(filename or "").suffix.lower()
    if filename_suffix in allowed:
        return filename_suffix
    media_type = content_type.lower()
    return next(
        (
            extension
            for marker, extension in (
                ("wav", ".wav"),
                ("webm", ".webm"),
                ("ogg", ".ogg"),
                ("mp4", ".mp4"),
                ("mpeg", ".mp3"),
                ("mp3", ".mp3"),
            )
            if marker in media_type
        ),
        ".audio",
    )


async def _read_limited(stream, content_length: str | None = None) -> bytes:
    if content_length:
        try:
            declared_length = int(content_length)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header") from exc
        if declared_length < 0:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header")
        if declared_length > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail=f"Audio exceeds {MAX_AUDIO_BYTES} byte limit")

    audio_chunks = []
    total = 0
    async for chunk in stream:
        if not chunk:
            continue
        total += len(chunk)
        if total > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail=f"Audio exceeds {MAX_AUDIO_BYTES} byte limit")
        audio_chunks.append(chunk)
    if total == 0:
        raise HTTPException(status_code=400, detail="Audio body is empty")
    return b"".join(audio_chunks)


async def _request_chunks(request: Request):
    async for chunk in request.stream():
        yield chunk


async def _upload_chunks(file: UploadFile):
    while chunk := await file.read(64 * 1024):
        yield chunk


@app.get("/health")
async def health():
    return {
        "ok": True,
        "loaded": model is not None,
        "ready": model is not None,
        "status": model_status,
        "error": model_error,
        "model": os.getenv("WHISPER_MODEL", "base"),
    }


@app.post("/transcribe")
async def transcribe_raw(request: Request):
    content = await _read_limited(_request_chunks(request), request.headers.get("content-length"))
    suffix = _audio_suffix(request.headers.get("content-type", ""))
    return await transcribe_content(content, suffix)


@app.post("/transcribe/upload")
async def transcribe_upload(file: UploadFile = File(...)):
    try:
        content = await _read_limited(_upload_chunks(file), str(file.size) if file.size is not None else None)
    finally:
        await file.close()
    suffix = _audio_suffix(file.content_type or "", file.filename)
    return await transcribe_content(content, suffix)
