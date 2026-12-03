from copy import deepcopy

import httpx
from streamlit.testing.v1 import AppTest

from coursecompass.ui import app


def run_picker(monkeypatch, *, unavailable=False):
    calls = []
    response = {
        "SP27": [("CS", "Computer Science"), ("INFO", "Information Science")],
        "FA26": [("CHEM", "Chemistry"), ("CS", "Computer Science")],
    }
    service = {"unavailable": unavailable, "fail_scope": False}

    def request(method, path, **kwargs):
        calls.append((method, path, kwargs))
        if method == "GET":
            term = path.split("term=")[1]
            if service["unavailable"]:
                raise httpx.ConnectError("offline")
            return {"subjects": [{"code": c, "name": name} for c, name in response[term]], "source": "live"}
        assert path == "/sessions/scope"
        if service["fail_scope"]:
            req = httpx.Request(method, path)
            raise httpx.HTTPStatusError("Roster unavailable", request=req, response=httpx.Response(503, request=req))
        body = kwargs["json"]
        return {
            "snapshot": {"term": body["term"], "source": "roster"}, "source_mode": "live",
            "model_mode": "cornell", "subjects": body["subjects"], "session_id": body["session_id"],
            "revision": body["revision"] + 1,
        }

    monkeypatch.setattr(app, "api", request)
    screen = AppTest.from_string("""
import streamlit as st
from coursecompass.ui.app import source_controls, subject_picker
if "view" not in st.session_state:
    st.session_state.view = {
        "snapshot": {"term": "FA26", "source": "roster"}, "source_mode": "live", "model_mode": "cornell",
        "session_id": "existing", "revision": 4, "subjects": ["CHEM"],
    }
    st.session_state.active_subjects = ["CHEM"]
    st.session_state.terms = ["SP27", "FA26"]
    st.session_state.history = [("user", "I like chemistry.")]
source_controls(st.session_state.view)
subject_picker(st.session_state.view)
""").run()
    return screen, calls, service


def test_immediate_subject_and_term_changes_preserve_session_and_history(monkeypatch):
    screen, calls, _ = run_picker(monkeypatch)
    assert not screen.exception and [c[1] for c in calls] == ["/subjects?term=FA26"]
    screen.session_state["source_settings"] = True
    screen.run()
    assert screen.selectbox(key="term_choice").options == ["Spring 2027 (SP27)", "Fall 2026 (FA26)"]
    picker = screen.multiselect[0]
    assert picker.options == ["Chemistry (CHEM)", "Computer Science (CS)"]
    assert picker.value == ["CHEM"] and picker.proto.max_selections == 4
    picker.select("CS").run()
    assert not screen.exception
    assert screen.session_state["active_subjects"] == ["CHEM", "CS"]
    assert calls[-1][2]["json"] == {
        "session_id": "existing", "revision": 4, "term": "FA26", "subjects": ["CHEM", "CS"],
    }
    assert screen.query_params["subject"] == ["CHEM", "CS"]
    screen.selectbox(key="term_choice").set_value("SP27").run()
    assert not screen.exception
    assert "Chemistry (CHEM)" not in screen.multiselect[0].options
    assert screen.multiselect[0].value == ["CS"]
    assert screen.session_state["view"]["session_id"] == "existing"
    assert screen.session_state["history"] == [("user", "I like chemistry.")]
    assert screen.query_params["term"] == "SP27"
    screen.selectbox(key="term_choice").set_value("FA26").run()
    assert screen.multiselect[0].value == ["CS"]
    assert [(m, p) for m, p, _ in calls] == [
        ("GET", "/subjects?term=FA26"), ("POST", "/sessions/scope"),
        ("GET", "/subjects?term=SP27"), ("POST", "/sessions/scope"), ("POST", "/sessions/scope"),
    ]


def test_failed_scope_preserves_active_plan_and_retries_once(monkeypatch):
    screen, calls, service = run_picker(monkeypatch)
    screen.session_state["source_settings"] = True
    screen.run()
    service["fail_scope"] = True
    screen.multiselect[0].select("CS").run()
    assert not screen.exception
    assert screen.session_state["active_subjects"] == ["CHEM"] and "subject" not in screen.query_params
    assert screen.session_state["view"]["revision"] == 4
    screen.run()
    assert len([c for c in calls if c[1] == "/sessions/scope"]) == 1
    service["fail_scope"] = False
    screen.button(key="retry_scope").click().run()
    assert screen.session_state["active_subjects"] == ["CHEM", "CS"]


def test_missing_directory_keeps_verified_scope_and_empty_draft(monkeypatch):
    screen, calls, service = run_picker(monkeypatch, unavailable=True)
    screen.session_state["source_settings"] = True
    screen.run()
    assert screen.multiselect[0].value == ["CHEM"]
    assert screen.multiselect[0].options == ["CHEM"]
    partial_key = screen.multiselect[0].key
    service["unavailable"] = False
    screen.button(key="retry_subject_directory").click().run()
    assert not screen.exception
    assert screen.multiselect[0].key != partial_key
    assert screen.multiselect[0].options[screen.multiselect[0].indices[0]] == "Chemistry (CHEM)"
    screen.multiselect[0].set_value([]).run()
    assert screen.multiselect[0].value == []
    assert screen.session_state["active_subjects"] == [] and "subject" not in screen.query_params
    assert [c[2]["json"]["subjects"] for c in calls if c[1] == "/sessions/scope"] == [[]]


def test_chat_and_manual_subjects_sync_a_confirmable_plan(monkeypatch):
    from coursecompass.domain import Profile

    draft = Profile(term="SP27").model_dump(mode="json")
    state = {
        "session_id": "subject-chat", "revision": 0, "status": "intake", "source_mode": "live",
        "model_mode": "cornell", "snapshot": {"term": "SP27", "source": "roster", "courses": []},
        "draft": draft, "profile": draft.copy(), "subjects": [], "schedule": None,
    }
    directory = {"subjects": [{"code": "CHEM", "name": "Chemistry"}, {"code": "CS", "name": "Computer Science"}]}
    calls = []

    def request(method, path, **kwargs):
        if path == "/terms":
            return {"terms": ["SP27"]}
        if path == "/capabilities":
            return {"cornell": {"configured": True, "ready": True, "reason": "connected"}}
        if path == "/subjects?term=SP27":
            return directory
        body = kwargs["json"]
        if path == "/sessions":
            assert body["subjects"] == []
        elif path == "/preferences/parse":
            state["subjects"] = ["CS"] if body["message"] == "Select CS" else []
            state["draft"].update(min_credits="9")
            state["revision"] += 1
        elif path == "/sessions/scope":
            calls.append(body["subjects"])
            state.update(subjects=body["subjects"], revision=state["revision"] + 1)
        else:
            raise AssertionError(path)
        return deepcopy(state)

    monkeypatch.setattr(app, "api", request)
    page = AppTest.from_string("from coursecompass.ui.app import main\nmain()").run()
    assert not page.exception
    assert page.multiselect(key="subject_picker_SP27").value == [] and not page.chat_input[0].disabled
    page.number_input(key="profile_subject-chat_0_lo").set_value(9).run()
    assert page.button(key="confirm_profile").disabled
    page.chat_input[0].set_value("Select CS").run()
    assert not page.exception and not page.button(key="confirm_profile").disabled
    assert page.multiselect(key="subject_picker_SP27").value == ["CS"] and page.query_params["subject"] == "CS"
    assert any("Selected departments: CS." in node.proto.body for node in page.get("html"))
    page.multiselect(key="subject_picker_SP27").select("CHEM").run()
    assert page.query_params["subject"] == ["CS", "CHEM"]
    page.chat_input[0].set_value("Clear departments").run()
    assert not page.exception and page.multiselect(key="subject_picker_SP27").value == []
    assert page.button(key="confirm_profile").disabled and "subject" not in page.query_params
    assert calls == [["CS", "CHEM"]]  # Chat updates never issue a second roster mutation.


def test_returning_to_current_term_after_failed_switch_cancels_the_retry(monkeypatch):
    page, calls, service = run_picker(monkeypatch)
    service["fail_scope"] = True
    page.selectbox(key="term_choice").set_value("SP27").run()
    assert page.session_state["view"]["snapshot"]["term"] == "FA26"
    assert page.button(key="retry_scope")
    page.selectbox(key="term_choice").set_value("FA26").run()
    assert not page.exception and "failed_scope" not in page.session_state
    assert not any(b.key == "retry_scope" for b in page.button)
    assert page.multiselect[0].value == ["CHEM"]
    assert len([c for c in calls if c[1] == "/sessions/scope"]) == 1
