from unittest.mock import Mock

import pytest

from coursecompass.agent.intake import HOSTED_LABELS
from coursecompass.ui import app

CORNELL = "Cornell AI Gateway · openai.gpt-4o · "


@pytest.mark.parametrize("prefix", [CORNELL, HOSTED_LABELS["cornell"] + "\n"])
@pytest.mark.parametrize("legacy", [False, True])
def test_successful_reply_keeps_its_text_but_omits_repeated_provider(monkeypatch, legacy, prefix):
    monkeypatch.setattr(app, "locale", lambda: "en")
    body = "Consider INFO 2770 · it fits your interests."
    message = prefix + body if legacy else {"feedback": prefix + body, "question": body}
    visible = "Consider INFO 2770, it fits your interests."
    assert app.assistant_message(message, "cornell") == (visible, "")
    assert app.assistant_message(message, "live") == (visible, "Cornell GPT-4o")


def test_previous_offline_or_direct_answers_and_privacy_turns_remain_attributed(monkeypatch):
    monkeypatch.setattr(app, "locale", lambda: "en")
    assert app.assistant_message("OpenAI gpt-4.1-mini · Try Tuesday.", "cornell") == (
        "Try Tuesday.",
        "OpenAI GPT-4.1 mini",
    )
    assert app.assistant_message("Local demo parser · A local answer.", "cornell") == (
        "A local answer.",
        "Offline rules",
    )
    assert app.assistant_message("A plain historical reply mentioning Cornell AI Gateway.", "cornell") == (
        "A plain historical reply mentioning Cornell AI Gateway.",
        "",
    )
    privacy = {
        "feedback": "Local privacy check: use the local PDF importer or enter completed course IDs.",
        "question": "Previous clarification?",
    }
    body, note = app.assistant_message(privacy, "cornell")
    assert body == "Enter completed course codes in the preferences editor." and note == "Processed locally"


@pytest.mark.parametrize(("language", "expected"), [
    ("en", "Must Fri be free all day, or would you prefer to keep it free?"),
    ("zh", "周五必须全天没有课，还是希望尽量留空？"),
    ("es", "¿Necesitas tener todo el vie libre o es una preferencia?"),
])
def test_localizes_current_and_legacy_weekday_questions(monkeypatch, language, expected):
    monkeypatch.setattr(app, "locale", lambda: language)
    question = "Is keeping Friday free mandatory or a preference?"
    for suffix in ("", " 这一天必须没有课，还是尽量空出即可？"):
        message = {"feedback": "", "question": question + suffix}
        assert app.assistant_message(message, "cornell") == (expected, "")


def test_chat_shows_model_once_and_escapes_user_and_assistant_text(monkeypatch):
    monkeypatch.setattr(app, "locale", lambda: "en")
    history = [
        ("user", CORNELL + "<img src=x>"),
        ("assistant", {"feedback": CORNELL + "<script>ask</script>", "question": "<script>ask</script>"}),
        ("assistant", {"feedback": CORNELL + "Another answer.", "question": "Another answer."}),
    ]
    state = {"model_picker": "cornell", "cornell_status": {"ready": True}}
    monkeypatch.setattr(app.st, "session_state", Mock(history=history, get=state.get))
    markup = []
    monkeypatch.setattr(app.st, "html", markup.append)
    monkeypatch.setattr(app.st, "chat_input", lambda *a, **kw: None)
    app.chat({"model_mode": "cornell", "source_mode": "live"})
    rendered = "".join(markup)
    assert rendered.count("Cornell GPT-4o") == 1
    assert rendered.count(CORNELL) == 1  # in the user's own message
    assert "&lt;img src=x&gt;" in rendered and "&lt;script&gt;ask&lt;/script&gt;" in rendered
    assert "<script>" not in rendered


def test_official_guidance_replies_have_escaped_sources_and_independent_turns(monkeypatch):
    monkeypatch.setattr(app, "locale", lambda: "en")
    advice = {"status": "verified", "text": "See the minimum.", "as_of": "2026-12-02",
              "sources": [{"title": "Policy <page>", "url": "https://courses.cornell.edu/policies/"},
                          {"title": "External", "url": "https://cornell.edu.evil.example/path"},
                          {"title": "Untrusted", "url": "https://cornell.edu@elsewhere.org/"}]}
    history = [("user", f"Earlier question {i}") for i in range(6)]
    history += [("user", "How many credits?"), ("assistant", {"feedback": "", "program_advice": advice})]
    state = {"model_picker": "cornell", "cornell_status": {"ready": True}}
    monkeypatch.setattr(app.st, "session_state", Mock(history=history, get=state.get))
    markup = []
    monkeypatch.setattr(app.st, "html", markup.append)
    monkeypatch.setattr(app.st, "chat_input", lambda *a, **kw: None)
    app.chat({"model_mode": "cornell", "source_mode": "live"})
    rendered = "".join(markup)
    assert rendered.count(advice["text"]) == 1 and "Earlier question 0" in rendered and "<details>" in rendered
    assert 'href="https://courses.cornell.edu/policies/"' in rendered and "Policy &lt;page&gt;" in rendered
    assert "Source date: 2026-12-02" in rendered and "evil.example" not in rendered and "elsewhere" not in rendered


@pytest.mark.parametrize(("basis", "origin", "status", "expected"), [
    ("reviewed", "live", "verified", "Reviewed Cornell policy, Source date: 2026-11-01"),
    ("live", "cached", "partial", "Live Cornell catalog, Source date: 2026-11-01"),
    ("cached", "live", "partial", "Cached Cornell catalog, Source date: 2026-11-01"),
    ("reviewed", "cached", "clarify", "More program details needed, Cached program directory, Source date: 2026-12-02"),
    ("reviewed", "unavailable", "unavailable", "Program requirements unverified, Program directory unavailable"),
])
def test_program_provenance_describes_the_rule_separately_from_discovery(monkeypatch, basis, origin, status, expected):
    monkeypatch.setattr(app, "locale", lambda: "en")
    html = app.program_source_links({"sources": [], "as_of": "2026-11-01", "status": status,
                                     "basis": basis, "directory_origin": origin,
                                     "directory_as_of": None if origin == "unavailable" else "2026-12-02"})
    assert f"<small>{expected}</small>" in html
