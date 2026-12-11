LANGUAGES = {
    "en-US": {"label": "American English", "kokoro_lang": "a", "female": "af_heart", "male": "am_michael"},
    "en-GB": {"label": "British English", "kokoro_lang": "b", "female": "bf_emma", "male": "bm_george"},
    "es": {"label": "Spanish", "kokoro_lang": "e", "female": "ef_dora", "male": "em_alex"},
    "fr": {"label": "French", "kokoro_lang": "f", "female": "ff_siwis", "male": None},
    "hi": {"label": "Hindi", "kokoro_lang": "h", "female": "hf_alpha", "male": "hm_omega"},
    "it": {"label": "Italian", "kokoro_lang": "i", "female": "if_sara", "male": "im_nicola"},
    "pt": {"label": "Brazilian Portuguese", "kokoro_lang": "p", "female": "pf_dora", "male": "pm_alex"},
    "ja": {"label": "Japanese", "kokoro_lang": "j", "female": "jf_alpha", "male": "jm_kumo"},
    "zh": {"label": "Mandarin Chinese", "kokoro_lang": "z", "female": "zf_xiaobei", "male": "zm_yunjian"},
}
VOICE_LANGUAGES = {
    "af_": "a", "am_": "a", "bf_": "b", "bm_": "b",
    "hf_": "h", "hm_": "h", "ef_": "e", "em_": "e",
    "ff_": "f", "jf_": "j", "jm_": "j", "zf_": "z", "zm_": "z",
    "if_": "i", "im_": "i", "pf_": "p", "pm_": "p",
}


def choose_voice(language: str, gender: str, available: set[str]) -> tuple[str, str, bool]:
    if language not in LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")
    if gender not in {"male", "female"}:
        raise ValueError("gender must be 'male' or 'female'")
    requested = LANGUAGES[language][gender]
    if requested is None:
        raise ValueError(f"The official Kokoro voice registry has no verified {gender} voice for {language}")
    if requested in available:
        return requested, LANGUAGES[language]["kokoro_lang"], False
    for other_gender in ("female", "male"):
        voice = LANGUAGES[language][other_gender]
        if voice is not None and voice in available:
            return voice, LANGUAGES[language]["kokoro_lang"], True
    raise ValueError(
        f"No verified Kokoro voice is loaded for language {language}; do not substitute another language"
    )
