import asyncio
import os
import re
import shutil
import tempfile
import threading
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
import uvicorn
from voice_selector import LANGUAGES, choose_voice

app = FastAPI(title="Kokoro ONNX TTS")
model_path = Path(os.getenv("KOKORO_MODEL_PATH", "/models/kokoro/kokoro-v1.0.onnx"))
voices_path = Path(os.getenv("KOKORO_VOICES_PATH", "/models/kokoro/voices-v1.0.bin"))
selected = {"language": os.getenv("TTS_LANGUAGE", "en-US"), "gender": os.getenv("TTS_GENDER", "female")}
kokoro = None
model_lock = threading.Lock()
model_status = "not_loaded"
model_error = None
DOWNLOAD_TIMEOUT_SECONDS = float(os.getenv("KOKORO_DOWNLOAD_TIMEOUT_SECONDS", "300"))
SYNTHESIS_TIMEOUT_SECONDS = float(os.getenv("KOKORO_REQUEST_TIMEOUT_SECONDS", "120"))

if DOWNLOAD_TIMEOUT_SECONDS <= 0:
    raise ValueError("KOKORO_DOWNLOAD_TIMEOUT_SECONDS must be positive")
if SYNTHESIS_TIMEOUT_SECONDS <= 0:
    raise ValueError("KOKORO_REQUEST_TIMEOUT_SECONDS must be positive")


class Selection(BaseModel):
    language: str
    gender: str = "female"


class Synthesis(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language: str | None = None
    gender: str | None = None
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


def split_sentences(text: str) -> list[str]:
    chunks = re.split(r"(?<=[.!?。！？])\s+", text.strip())
    return [chunk.strip() for chunk in chunks if chunk.strip()]


def download_asset(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with urlopen(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:
            with tempfile.NamedTemporaryFile(
                dir=path.parent, prefix=f".{path.name}.", suffix=".part", delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
                shutil.copyfileobj(response, temporary)
                temporary.flush()
                os.fsync(temporary.fileno())
        if temporary_path.stat().st_size == 0:
            raise OSError(f"Downloaded asset is empty: {path.name}")
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def load_model():
    global kokoro, model_status, model_error
    if kokoro is not None:
        return kokoro
    with model_lock:
        if kokoro is not None:
            return kokoro
        model_status = "loading"
        model_error = None
        try:
            for path, variable in (
                (model_path, "KOKORO_MODEL_URL"),
                (voices_path, "KOKORO_VOICES_URL"),
            ):
                url = os.getenv(variable, "")
                if (not path.is_file() or path.stat().st_size == 0) and url:
                    download_asset(url, path)
            if not model_path.is_file() or not voices_path.is_file():
                raise FileNotFoundError(
                    "Kokoro ONNX assets are missing; configure model paths and download URLs."
                )
            from kokoro_onnx import Kokoro

            kokoro = Kokoro(str(model_path), str(voices_path))
            model_status = "ready"
            return kokoro
        except Exception as exc:
            model_status = "failed"
            model_error = f"{type(exc).__name__}: {exc}"
            raise HTTPException(
                status_code=503, detail=f"Could not load Kokoro ONNX assets: {model_error}"
            ) from exc


def loaded_voices() -> set[str]:
    instance = load_model()
    voices = instance.get_voices()
    return set(voices.keys() if isinstance(voices, dict) else voices)


@app.get("/health")
async def health():
    return {
        "ok": True,
        "loaded": kokoro is not None,
        "ready": kokoro is not None,
        "status": model_status,
        "error": model_error,
        "assets_present": model_path.is_file() and voices_path.is_file(),
    }


@app.get("/languages")
async def languages():
    return {"languages": [
        {"code": key, "label": item["label"], "female_voice": item["female"], "male_voice": item["male"]}
        for key, item in LANGUAGES.items()
    ]}


@app.get("/voices")
async def voices():
    available = await asyncio.to_thread(loaded_voices)
    return {"available": sorted(available), "curated": {
        language: {
            gender: {"voice_id": voice_id, "available": voice_id in available}
            for gender, voice_id in (("male", pair["male"]), ("female", pair["female"]))
        }
        for language, pair in LANGUAGES.items()
    }, "selection": selected}


@app.post("/selection")
async def set_selection(request: Selection):
    if request.language not in LANGUAGES:
        raise HTTPException(status_code=422, detail=f"Unsupported language: {request.language}")
    if request.gender not in {"male", "female"}:
        raise HTTPException(status_code=422, detail="gender must be 'male' or 'female'")
    selected.update(language=request.language, gender=request.gender)
    return selected


@app.post("/synthesize")
async def synthesize(request: Synthesis):
    language = request.language or selected["language"]
    gender = request.gender or selected["gender"]
    if language not in LANGUAGES:
        raise HTTPException(status_code=422, detail=f"Unsupported language: {language}")
    if gender not in {"male", "female"}:
        raise HTTPException(status_code=422, detail="gender must be 'male' or 'female'")
    try:
        instance = await asyncio.to_thread(load_model)
        try:
            available = await asyncio.to_thread(loaded_voices)
            voice, lang, fallback = choose_voice(language, gender, available)
        except ValueError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        samples, sample_rate = await asyncio.wait_for(
            asyncio.to_thread(
                instance.create,
                request.text,
                voice=voice,
                lang=lang,
                speed=request.speed,
            ),
            timeout=SYNTHESIS_TIMEOUT_SECONDS,
        )
        from io import BytesIO

        audio = BytesIO()
        sf.write(audio, np.asarray(samples, dtype=np.float32), sample_rate, format="WAV")
        return Response(
            content=audio.getvalue(),
            media_type="audio/wav",
            headers={"X-Voice-Id": voice, "X-Voice-Fallback": str(fallback).lower()},
        )
    except HTTPException:
        raise
    except TimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail=f"Speech synthesis exceeded {SYNTHESIS_TIMEOUT_SECONDS:g} seconds",
        ) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech synthesis failed: {exc}") from exc


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)
