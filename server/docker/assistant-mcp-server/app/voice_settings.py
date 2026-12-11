import json
import os
from pathlib import Path
from typing import Any

from .voice_registry import normalize_language, supported_genders


class VoiceSettingsStore:
    def __init__(self, path: str | None = None) -> None:
        configured = path or os.getenv("VOICE_SETTINGS_PATH")
        candidates = (
            [configured] if configured else ["/data/voice-settings.json", "/tmp/assistant-voice.json"]
        )
        self.path = None
        for candidate in candidates:
            candidate_path = Path(candidate)
            try:
                candidate_path.parent.mkdir(parents=True, exist_ok=True)
                probe = candidate_path.parent / ".voice-settings-write-test"
                probe.touch()
                probe.unlink()
                self.path = candidate_path
                break
            except OSError:
                continue
        if self.path is None:
            raise RuntimeError("No writable voice-settings path is available")
        self.data = self._defaults()
        self.load()

    def _defaults(self) -> dict[str, Any]:
        return {
            "default_language": os.getenv("TTS_LANGUAGE", "en-US"),
            "default_gender": os.getenv("TTS_GENDER", "female"),
            "selected_voice": None,
            "per_language_preferred_voice": {},
            "speech_speed": 1.0,
            "progress_narration": True,
            "final_tts": True,
        }

    def load(self) -> dict[str, Any]:
        if self.path.is_file():
            try:
                persisted = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(persisted, dict):
                    self.data.update(persisted)
            except (json.JSONDecodeError, OSError):
                pass
        return self.update(self.data)

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        allowed = set(self.data)
        for key, value in patch.items():
            if key not in allowed:
                raise ValueError(f"Unsupported voice setting: {key}")
        if "default_language" in patch:
            patch["default_language"] = normalize_language(patch["default_language"])
        if "default_gender" in patch:
            if patch["default_gender"] not in {"male", "female"}:
                raise ValueError("default_gender must be 'male' or 'female'")
        if "speech_speed" in patch:
            speed = float(patch["speech_speed"])
            if not 0.5 <= speed <= 2.0:
                raise ValueError("speech_speed must be between 0.5 and 2.0")
            patch["speech_speed"] = speed
        for key in ("progress_narration", "final_tts"):
            if key in patch and not isinstance(patch[key], bool):
                raise ValueError(f"{key} must be a boolean")
        language = patch.get("default_language", self.data["default_language"])
        gender = patch.get("default_gender", self.data["default_gender"])
        if gender not in supported_genders(language):
            raise ValueError(f"The {language} registry does not support a {gender} voice")
        self.data.update(patch)
        self.path.write_text(json.dumps(self.data, indent=2, sort_keys=True), encoding="utf-8")
        return dict(self.data)
