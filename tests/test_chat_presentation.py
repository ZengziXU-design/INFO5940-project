from unittest.mock import Mock

import pytest

from coursecompass.ui import app

CORNELL = "Cornell AI Gateway · openai.gpt-4o · "


@pytest.mark.parametrize("legacy", [False, True])
def test_successful_reply_keeps_its_text_but_omits_repeated_provider(monkeypatch, legacy):
    monkeypatch.setattr(app, "locale", lambda: "en")
    body = "Consider INFO 2770 · it fits your interests."
    message = CORNELL + body if legacy else {"feedback": CORNELL + body, "question": body}
    assert app.assistant_message(message, "cornell") == (body, "")
    assert app.assistant_message(message, "live") == (body, "Cornell AI · GPT-4o")


def test_previous_offline_or_direct_answers_and_privacy_turns_remain_attributed(monkeypatch):
    monkeypatch.setattr(app, "locale", lambda: "en")
    assert app.assistant_message("OpenAI gpt-4.1-mini · Try Tuesday.", "cornell") == (
        "Try Tuesday.",
        "OpenAI · GPT-4.1-mini",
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
    assert body == app.tr("en", "请在需求编辑器里手动填写已修课程编号。") and note == "Processed locally"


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
    assert rendered.count("Cornell AI · GPT-4o") == 1
    assert rendered.count(CORNELL) == 1  # in the user's own message
    assert "&lt;img src=x&gt;" in rendered and "&lt;script&gt;ask&lt;/script&gt;" in rendered
    assert "<script>" not in rendered
