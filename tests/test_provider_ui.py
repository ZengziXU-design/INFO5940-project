"""A personal key may travel only with that browser session's direct OpenAI calls."""

from contextlib import nullcontext
from unittest.mock import MagicMock

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from coursecompass.ui import app

HEADER = "X-CourseCompass-OpenAI-Key"
TEST_KEY = "test-only-credential"


def planning_screen(monkeypatch):
    from coursecompass.data.catalog import load_demo
    from coursecompass.domain import Profile

    requests = []
    view = {
        "session_id": "test-plan",
        "revision": 0,
        "source_mode": "live",
        "model_mode": "cornell",
        "snapshot": load_demo().model_dump(mode="json"),
        "schedule": None,
        "pending": None,
        "previous": None,
        "profile": Profile(term="SP27").model_dump(mode="json"),
        "confirmed": False,
        "draft": Profile(term="SP27").model_dump(mode="json"),
    }
    view["snapshot"]["term"] = "SP27"

    def respond(method, url, **kwargs):
        path = url.split("/api/v1")[1]
        secret = kwargs.get("headers", {}).get(HEADER)
        req = httpx.Request(method, url, headers=kwargs.get("headers"))
        requests.append((path, secret))
        if path == "/capabilities":
            result = {"cornell": {"reason": "not_configured", "ready": False, "configured": False}}
        elif path == "/terms":
            result = {"terms": ["SP27", "FA26"]}
        elif path.startswith("/subjects"):
            result = {"subjects": [{"code": "INFO", "name": "Information Science"}]}
        elif path == "/sessions":
            assert kwargs["json"]["model_mode"] == "cornell" and not secret
            result = view.copy()
        elif path == "/sessions/model":
            mode = kwargs["json"]["model_mode"]
            assert bool(secret) == (mode == "live")
            view.update(model_mode=mode, revision=view["revision"] + 1)
            result = view.copy()
        elif path == "/preferences/parse":
            return httpx.Response(503, json={"detail": "OPENAI_KEY_REJECTED"}, request=req)
        else:
            raise AssertionError(path)
        return httpx.Response(200, json=result, request=req)

    client = MagicMock()
    client.request.side_effect = respond
    monkeypatch.setattr(httpx, "Client", lambda **kw: nullcontext(client))
    return AppTest.from_string("from coursecompass.ui.app import main\nmain()").run(), requests


def test_personal_key_controls_switch_current_plan_and_forget(monkeypatch):
    page, calls = planning_screen(monkeypatch)
    assert not page.exception and not page.chat_input[0].disabled
    assert page.radio(key="model_picker").options == ["Course-provided GPT-4o", "Use my OpenAI key"]
    page.session_state["history"] = [("user", "Keep my original plan")]
    page.radio(key="model_picker").set_value("live").run()
    assert not page.chat_input[0].disabled
    assert not any(path == "/sessions/model" for path, _ in calls)
    page.text_input(key="openai_key_entry").set_value(TEST_KEY)
    next(b for b in page.button if b.label == "Use this key for this session").click().run()
    assert not page.exception and not page.chat_input[0].disabled
    assert page.session_state["view"]["session_id"] == "test-plan"
    assert page.session_state["view"]["model_mode"] == "live"
    assert page.text_input(key="openai_key_entry").value == ""
    assert calls.count(("/sessions/model", TEST_KEY)) == 1
    page.chat_input[0].set_value("I need 12 credits.").run()
    assert calls[-1] == ("/preferences/parse", TEST_KEY)
    assert any("did not accept this key" in err.value and TEST_KEY not in err.value for err in page.error)
    assert page.session_state["history"] == [("user", "Keep my original plan")]
    page.button(key="forget_openai_key").click().run()
    assert not page.exception and not page.chat_input[0].disabled
    assert page.session_state["model_picker"] == page.session_state["view"]["model_mode"] == "cornell"
    assert calls[-1] == ("/sessions/model", None)
    assert "personal_openai_key" not in page.session_state
    assert page.session_state["history"] == [("user", "Keep my original plan")]


def test_browser_key_is_scoped_to_direct_model_operations_on_loopback(monkeypatch):
    client = MagicMock()
    client.request.return_value.json.return_value = {}
    monkeypatch.setattr(httpx, "Client", lambda **kw: nullcontext(client))
    state = {"view": {"model_mode": "live"}, "personal_openai_key": TEST_KEY}
    monkeypatch.setattr(app.st, "session_state", state)
    app.api("GET", "/subjects?term=SP27")
    app.api("POST", "/schedules/recommend", json={})
    app.api("POST", "/sessions/model", json={"model_mode": "cornell"})
    app.api("GET", "/courses/CS%201110/description", params={"language": "es", "cache_only": True})
    for call in client.request.call_args_list:
        assert "headers" not in call.kwargs
    app.api("GET", "/courses/CS%201110", params={"session_id": "plan"})
    assert client.request.call_args.kwargs["headers"] == {HEADER: TEST_KEY}
    monkeypatch.setattr(app, "API", "https://example.com/api/v1")
    with pytest.raises(httpx.RequestError):
        app.api("POST", "/preferences/parse", json={"message": "hi"})
    assert client.request.call_count == 5
    monkeypatch.setattr(app, "API", "http://127.0.0.1:8000/api/v1")
    app.api("POST", "/preferences/parse", json={"message": "Program credits?", "reference_only": True})
    assert "headers" not in client.request.call_args.kwargs
    state["view"]["model_mode"] = "cornell"
    app.api("POST", "/preferences/parse", json={"message": "hi"})
    assert "headers" not in client.request.call_args.kwargs
