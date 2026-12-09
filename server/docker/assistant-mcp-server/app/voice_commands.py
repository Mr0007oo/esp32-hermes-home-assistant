import re

LANGUAGE_ALIASES = {
    "english": "en-US",
    "us": "en-US",
    "american": "en-US",
    "english us": "en-US",
    "uk": "en-GB",
    "british": "en-GB",
    "english uk": "en-GB",
    "hindi": "hi",
    "spanish": "es",
    "french": "fr",
    "japanese": "ja",
    "chinese": "zh",
    "mandarin": "zh",
    "mandarin chinese": "zh",
    "italian": "it",
    "portuguese": "pt",
}


def parse_voice_command(message: str, current_language: str = "en-US") -> dict[str, str] | None:
    normalized = message.lower().strip()
    if not re.search(r"\b(?:switch|change|set|use|speak|talk)\b", normalized):
        return None
    language = next(
        (code for alias, code in sorted(LANGUAGE_ALIASES.items(), key=lambda item: -len(item[0]))
         if re.search(rf"\b{re.escape(alias)}\b", normalized)),
        None,
    )
    gender_match = re.search(r"\b(male|female)\b", normalized)
    if language is None and gender_match is None:
        return None
    voice_context = re.search(r"\b(?:voice|tts|speech|language)\b", normalized)
    language_intent = re.search(r"\b(?:switch|change|set)\b", normalized) or re.search(
        r"\b(?:speak|talk)\s+(?:in|with)\b", normalized
    )
    if language is not None and not language_intent and not (
        voice_context and re.search(r"\b(?:use|set|switch|change)\b", normalized)
    ):
        return None
    if language is None and not (
        voice_context and re.search(r"\b(?:use|set|switch|change)\b", normalized)
    ):
        return None
    return {
        "language": language or current_language,
        **({"gender": gender_match.group(1)} if gender_match else {}),
    }
