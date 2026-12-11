from app.voice_registry import LANGUAGES, supported_genders, voice_registry
from app.voice_settings import VoiceSettingsStore


def test_registry_covers_required_official_codes():
    assert {item["pipeline"] for item in LANGUAGES.values()} == {"a", "b", "e", "f", "h", "i", "p", "j", "z"}


def test_french_only_supports_verified_female():
    assert supported_genders("fr") == ("female",)
    assert voice_registry()["fr"]["male_voice"] is None


def test_voice_settings_persist_across_store_instances(tmp_path):
    path = tmp_path / "voice.json"
    first = VoiceSettingsStore(str(path))
    first.update({"default_language": "ja", "default_gender": "male", "speech_speed": 1.25})
    second = VoiceSettingsStore(str(path))
    assert second.data["default_language"] == "ja"
    assert second.data["default_gender"] == "male"
    assert second.data["speech_speed"] == 1.25
