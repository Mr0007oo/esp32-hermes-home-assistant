from app.voice_commands import parse_voice_command


def test_text_voice_commands_select_language_and_gender():
    assert parse_voice_command("Switch TTS voice to Hindi male") == {
        "language": "hi", "gender": "male"
    }
    assert parse_voice_command("Change language to English UK") == {"language": "en-GB"}
    assert parse_voice_command("Switch to Hindi") == {"language": "hi"}
    assert parse_voice_command("Use male voice", "ja") == {"language": "ja", "gender": "male"}
    assert parse_voice_command("Speak in Japanese") == {"language": "ja"}


def test_unrelated_or_unsupported_commands_are_not_intercepted():
    assert parse_voice_command("Tell me about French food") is None
    assert parse_voice_command("Use Hindi recipes") is None
    assert parse_voice_command("Switch voice to Klingon") is None
