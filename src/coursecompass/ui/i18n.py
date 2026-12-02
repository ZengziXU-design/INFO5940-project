"""Local interface catalogs. Cornell's course descriptions retain their source language."""

import json
from functools import cache
from pathlib import Path

LANGUAGES = {
    "en": "English",
    "zh": "中文",
    "ja": "日本語",
    "ko": "한국어",
    "hi": "हिन्दी",
    "es": "Español",
}


@cache
def catalog(language):
    if language == "zh":
        return {}
    path = Path(__file__).parent / "locales" / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def tr(language, message, **values):
    language = language if language in LANGUAGES else "en"
    text = (
        message if language == "zh" else catalog(language).get(message) or catalog("en").get(message, message)
    )
    return text.format(**values) if values else text
