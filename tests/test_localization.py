"""Translations share English source messages and preserve their formatting fields."""

from string import Formatter

import pytest

from coursecompass.ui.i18n import LANGUAGES, catalog, tr


def fields(message):
    return {name for _, name, _, _ in Formatter().parse(message) if name is not None}


@pytest.mark.parametrize("language", LANGUAGES)
def test_catalog_keys_and_format_fields(language):
    sources = catalog("zh")
    assert sources.keys() == catalog("es").keys()
    for source in sources:
        message = tr(language, source)
        assert message.strip()
        assert "·" not in message
        assert fields(message) == fields(source)
        if language == "en":
            assert message == source
        parameters = {name: f"<{name}>" for name in fields(source)}
        assert tr(language, source, **parameters) == message.format(**parameters)


def test_locales_offer_distinct_connection_status_and_localize_numeric_fields():
    sources = ("Confirm and generate timetable", "This conversation is using offline rules.", "Reconnect Cornell AI")
    for source in sources:
        assert len({tr(language, source) for language in LANGUAGES}) == len(LANGUAGES)
    for language in LANGUAGES:
        source = "Credits for {cid} ({bounds})"
        assert "INFO 1300" in tr(language, source, cid="INFO 1300", bounds="3–4")
    assert tr("unsupported", "Course source") == "Course source"
    assert tr("zh", "Untranslated interface copy") == "Untranslated interface copy"
