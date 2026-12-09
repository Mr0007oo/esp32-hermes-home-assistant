LANGUAGES = {
    "en-US": {"label": "English (US)", "kokoro_lang": "en-us", "female": "af_heart", "male": "am_michael"},
    "en-GB": {"label": "English (UK)", "kokoro_lang": "en-gb", "female": "bf_emma", "male": "bm_george"},
    "hi": {"label": "Hindi", "kokoro_lang": "hi", "female": "hf_alpha", "male": "hm_omega"},
    "es": {"label": "Spanish", "kokoro_lang": "es", "female": "ef_dora", "male": "em_alex"},
    "fr": {"label": "French", "kokoro_lang": "fr-fr", "female": "ff_siwis", "male": "fm_siwis"},
    "ja": {"label": "Japanese", "kokoro_lang": "ja", "female": "jf_alpha", "male": "jm_kumo"},
    "zh": {"label": "Mandarin Chinese", "kokoro_lang": "zh", "female": "zf_xiaobei", "male": "zm_yunjian"},
    "it": {"label": "Italian", "kokoro_lang": "it", "female": "if_sara", "male": "im_nicola"},
    "pt": {"label": "Portuguese", "kokoro_lang": "pt-br", "female": "pf_dora", "male": "pm_alex"},
}
VOICE_LANGUAGES = {
    "af_": "en-us", "am_": "en-us", "bf_": "en-gb", "bm_": "en-gb",
    "hf_": "hi", "hm_": "hi", "ef_": "es", "em_": "es",
    "ff_": "fr-fr", "fm_": "fr-fr", "jf_": "ja", "jm_": "ja",
    "zf_": "zh", "zm_": "zh", "if_": "it", "im_": "it",
    "pf_": "pt-br", "pm_": "pt-br",
}


def choose_voice(language: str, gender: str, available: set[str]) -> tuple[str, str, bool]:
    if language not in LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")
    if gender not in {"male", "female"}:
        raise ValueError("gender must be 'male' or 'female'")
    requested = LANGUAGES[language][gender]
    if requested in available:
        return requested, LANGUAGES[language]["kokoro_lang"], False
    for candidate in (gender, "female", "male"):
        voice = LANGUAGES[language][candidate]
        if voice in available:
            return voice, LANGUAGES[language]["kokoro_lang"], True
    fallback = next((voice for voice in ("af_heart", "am_michael") if voice in available), None)
    if fallback is None and available:
        fallback = sorted(available)[0]
    if fallback is None:
        raise ValueError("The loaded ONNX pack contains no voices.")
    fallback_lang = next(
        (voice_language for prefix, voice_language in VOICE_LANGUAGES.items() if fallback.startswith(prefix)),
        "en-us",
    )
    return fallback, fallback_lang, True
