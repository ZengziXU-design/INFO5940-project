"""Local interface catalogs. Official Cornell course titles retain their source language."""

import json
from functools import cache
from pathlib import Path

from coursecompass.ui.locales import LANGUAGES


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
