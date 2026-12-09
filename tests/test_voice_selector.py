import pytest

from voice_selector import LANGUAGES, choose_voice


def test_curated_voices_cover_each_language_and_gender():
    assert len(LANGUAGES) == 9
    assert all({"female", "male", "kokoro_lang"} <= set(item) for item in LANGUAGES.values())


def test_missing_voice_falls_back_to_available_voice():
    voice, language, fallback = choose_voice("fr", "male", {"ff_siwis", "af_heart"})
    assert (voice, language, fallback) == ("ff_siwis", "fr-fr", True)


def test_missing_language_voice_uses_english_pack_fallback():
    voice, language, fallback = choose_voice("ja", "male", {"af_heart"})
    assert (voice, language, fallback) == ("af_heart", "en-us", True)


def test_fallback_language_matches_selected_voice_pack():
    voice, language, fallback = choose_voice("ja", "female", {"bf_emma"})
    assert (voice, language, fallback) == ("bf_emma", "en-gb", True)


def test_voice_selector_rejects_unknown_language_and_empty_packs():
    with pytest.raises(ValueError):
        choose_voice("xx", "female", {"af_heart"})
    with pytest.raises(ValueError):
        choose_voice("hi", "female", set())
