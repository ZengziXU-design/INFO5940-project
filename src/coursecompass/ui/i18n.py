"""Translate the English interface copy. Course descriptions retain their source language."""

import json
from functools import cache
from pathlib import Path

from coursecompass.ui.locales import LANGUAGES


@cache
def catalog(language):
    if language == "en" or language not in LANGUAGES:
        return {}
    path = Path(__file__).parent / "locales" / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def tr(language, message, **values):
    text = catalog(language).get(message, message)
    return text.format(**values) if values else text
