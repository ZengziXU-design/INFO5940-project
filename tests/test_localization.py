"""Every interface language must support the same messages and formatting fields."""
from string import Formatter

import pytest

from coursecompass.ui.i18n import LANGUAGES, catalog, tr


def fields(message):
    return {name for _, name, _, _ in Formatter().parse(message) if name is not None}


@pytest.mark.parametrize("language", LANGUAGES)
def test_catalog_keys_fields_and_chinese_source_text(language):
    english = catalog("en")
    if language != "zh":
        assert catalog(language).keys() == english.keys()
    for source in english:
        message = tr(language, source)
        assert message.strip()
        assert "·" not in message
        assert fields(message) == fields(source)
        if language == "zh":
            assert message == source
        parameters = {name: f"<{name}>" for name in fields(source)}
        assert tr(language, source, **parameters) == message.format(**parameters)


def test_locales_offer_distinct_connection_status_and_localize_numeric_fields():
    for source in ("确认需求并生成课表", "当前对话使用本地规则。", "重新连接 Cornell AI"):
        assert len({tr(language, source) for language in LANGUAGES}) == len(LANGUAGES)
    for language in LANGUAGES:
        assert "INFO 1300" in tr(language, "{cid} 学分（{bounds}）", cid="INFO 1300", bounds="3–4")
    assert tr("unsupported", "课程来源") == tr("en", "课程来源")
