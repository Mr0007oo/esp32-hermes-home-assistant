from typing import Any

LANGUAGES: dict[str, dict[str, Any]] = {
    "en-US": {"label": "American English", "pipeline": "a", "female": "af_heart", "male": "am_michael"},
    "en-GB": {"label": "British English", "pipeline": "b", "female": "bf_emma", "male": "bm_george"},
    "es": {"label": "Spanish", "pipeline": "e", "female": "ef_dora", "male": "em_alex"},
    "fr": {"label": "French", "pipeline": "f", "female": "ff_siwis", "male": None},
    "hi": {"label": "Hindi", "pipeline": "h", "female": "hf_alpha", "male": "hm_omega"},
    "it": {"label": "Italian", "pipeline": "i", "female": "if_sara", "male": "im_nicola"},
    "pt": {"label": "Brazilian Portuguese", "pipeline": "p", "female": "pf_dora", "male": "pm_alex"},
    "ja": {"label": "Japanese", "pipeline": "j", "female": "jf_alpha", "male": "jm_kumo"},
    "zh": {"label": "Mandarin Chinese", "pipeline": "z", "female": "zf_xiaobei", "male": "zm_yunjian"},
}


def normalize_language(language: str) -> str:
    aliases = {
        "english": "en-US", "american": "en-US", "american english": "en-US",
        "british": "en-GB", "uk": "en-GB", "english uk": "en-GB",
        "hindi": "hi", "spanish": "es", "french": "fr", "japanese": "ja",
        "chinese": "zh", "mandarin": "zh", "italian": "it", "portuguese": "pt",
        "pt-br": "pt",
    }
    key = language.strip().lower()
    if key in aliases:
        return aliases[key]
    if language in LANGUAGES:
        return language
    raise ValueError(f"Unsupported language: {language}")


def supported_genders(language: str) -> tuple[str, ...]:
    item = LANGUAGES[normalize_language(language)]
    return tuple(gender for gender in ("female", "male") if item[gender] is not None)


def voice_registry() -> dict[str, dict[str, Any]]:
    return {
        language: {
            "label": item["label"],
            "pipeline": item["pipeline"],
            "female_voice": item["female"],
            "male_voice": item["male"],
            "supported_genders": supported_genders(language),
        }
        for language, item in LANGUAGES.items()
    }
