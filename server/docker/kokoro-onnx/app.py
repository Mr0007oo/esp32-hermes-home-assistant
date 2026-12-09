import os
from pathlib import Path
from urllib.request import urlretrieve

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


class Selection(BaseModel):
    language: str
    gender: str = "female"


class Synthesis(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language: str | None = None
    gender: str | None = None


def load_model():
    global kokoro
    if kokoro is not None:
        return kokoro
    for path, variable in ((model_path, "KOKORO_MODEL_URL"), (voices_path, "KOKORO_VOICES_URL")):
        url = os.getenv(variable, "")
        if not path.exists() and url:
            path.parent.mkdir(parents=True, exist_ok=True)
            urlretrieve(url, path)
    if not model_path.is_file() or not voices_path.is_file():
        raise HTTPException(
            status_code=503,
            detail="Kokoro ONNX assets are not present; set model paths and optional download URLs.",
        )
    try:
        from kokoro_onnx import Kokoro

        kokoro = Kokoro(str(model_path), str(voices_path))
        return kokoro
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load Kokoro ONNX assets: {exc}") from exc


def loaded_voices() -> set[str]:
    instance = load_model()
    voices = instance.get_voices()
    return set(voices.keys() if isinstance(voices, dict) else voices)


@app.get("/health")
async def health():
    return {"ok": True, "loaded": kokoro is not None, "assets_present": model_path.is_file() and voices_path.is_file()}


@app.get("/languages")
async def languages():
    return {"languages": [
        {"code": key, "label": item["label"], "female_voice": item["female"], "male_voice": item["male"]}
        for key, item in LANGUAGES.items()
    ]}


@app.get("/voices")
async def voices():
    available = loaded_voices()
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
        instance = load_model()
        try:
            voice, lang, fallback = choose_voice(language, gender, loaded_voices())
        except ValueError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        samples, sample_rate = instance.create(request.text, voice=voice, lang=lang)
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
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech synthesis failed: {exc}") from exc


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)
