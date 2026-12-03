"""The detail panel follows the UI language while retaining Cornell's English text."""

import pytest

from coursecompass.ui.board import board_markup


def render(locale, translation, description="Circuits & signals."):
    course = {
        "id": "ECE 2100",
        "title": "Introduction to Circuits",
        "description": description,
        "evidence": [{"label": "Catalog", "text": "Public catalog evidence"}],
    }
    view = {"snapshot": {"courses": [course]}}
    return board_markup(view, course["id"], {"description_translation": translation}, locale)


@pytest.mark.parametrize(
    ("locale", "translation", "attribution", "original"),
    [
        ("es", "Circuitos y señales.", "Traducción automática", "Ver original en inglés"),
        ("zh", "电路与信号。", "机器翻译", "查看英文原文"),
    ],
)
def test_translation_is_visible_and_original_can_be_expanded(locale, translation, attribution, original):
    panel = render(locale, {"language": locale, "text": translation})
    assert f'lang="{locale}">{translation}</p>' in panel
    assert attribution in panel
    assert f'<summary>{original}</summary><p class="description-text" lang="en">Circuits &amp; signals.</p>' in panel
    assert panel.index(translation) < panel.index('<details class="original-description"')
    assert "Introduction to Circuits" in panel
    assert "Public catalog evidence" in panel
    assert 'class="device-translate"' not in panel


@pytest.mark.parametrize("payload", [None, {"language": "es", "text": "Traducción"}, {"language": "zh", "text": None}])
def test_missing_or_mismatched_translation_shows_labeled_original(payload):
    panel = render("zh", payload)
    assert "翻译暂不可用，以下为英文原文。" in panel
    assert 'lang="en">Circuits &amp; signals.</p>' in panel
    assert "Traducción" not in panel
    assert "机器翻译" not in panel
    assert 'class="device-translate" hidden' in panel
    assert "在此设备上翻译" in panel


def test_english_always_shows_source_and_escapes_original_and_translation():
    source = "<script>catalog</script>"
    payload = {"language": "zh", "text": "<img>译文"}
    english = render("en", payload, source)
    assert "&lt;script&gt;catalog&lt;/script&gt;" in english
    assert "译文" not in english and "Machine translation" not in english
    assert 'class="device-translate"' not in english
    chinese = render("zh", payload, source)
    assert "&lt;img&gt;译文" in chinese and "&lt;script&gt;catalog&lt;/script&gt;" in chinese
    assert "<img>" not in chinese and "<script>" not in chinese


@pytest.mark.parametrize("description", [None, "", "Official description unavailable."])
def test_missing_catalog_text_displays_only_localized_unavailable_notice(description):
    panel = render("es", {"language": "es", "text": "Texto inventado"}, description)
    assert "La descripción del curso no está disponible." in panel
    assert "Texto inventado" not in panel and "original en inglés" not in panel
    assert 'class="device-translate"' not in panel
