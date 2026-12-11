import pytest

from voice_selector import LANGUAGES, choose_voice


def test_curated_voices_cover_each_language_and_gender():
    assert len(LANGUAGES) == 9
    assert all({"female", "male", "kokoro_lang"} <= set(item) for item in LANGUAGES.values())


def test_french_has_no_verified_male_voice():
    with pytest.raises(ValueError, match="no verified male"):
        choose_voice("fr", "male", {"ff_siwis", "af_heart"})


def test_missing_language_voice_does_not_fallback_to_another_language():
    with pytest.raises(ValueError, match="do not substitute"):
        choose_voice("ja", "male", {"af_heart"})


def test_missing_voice_does_not_cross_language_or_gender():
    with pytest.raises(ValueError, match="do not substitute"):
        choose_voice("ja", "female", {"bf_emma"})


def test_voice_selector_rejects_unknown_language_and_empty_packs():
    with pytest.raises(ValueError):
        choose_voice("xx", "female", {"af_heart"})
    with pytest.raises(ValueError):
        choose_voice("hi", "female", set())
