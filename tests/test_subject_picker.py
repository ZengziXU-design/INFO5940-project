from streamlit.testing.v1 import AppTest

from coursecompass.ui import app


def run_picker(monkeypatch, *, unavailable=False):
    calls = []
    response = {
        "SP27": [("CS", "Computer Science"), ("INFO", "Information Science")],
        "FA26": [("CHEM", "Chemistry"), ("CS", "Computer Science")],
    }
    service = {"unavailable": unavailable}

    def request(method, path, **kwargs):
        import httpx

        calls.append((method, path, kwargs))
        if method == "GET":
            term = path.split("term=")[1]
            if service["unavailable"]:
                raise httpx.ConnectError("offline")
            return {"subjects": [{"code": c, "name": name} for c, name in response[term]], "source": "live"}
        return {
            "snapshot": {"term": kwargs["json"]["term"], "source": "roster"},
            "source_mode": "live",
            "model_mode": "mock",
        }

    monkeypatch.setattr(app, "api", request)
    screen = AppTest.from_string("""
import streamlit as st
from coursecompass.ui.app import source_controls
if "view" not in st.session_state:
    st.session_state.view = {"snapshot": {"term": "FA26", "source": "roster"}, "source_mode": "live", "model_mode": "mock"}
    st.session_state.active_subjects = ["CHEM"]
    st.session_state.terms = ["FA26", "SP27"]
source_controls(st.session_state.view)
""").run()
    return screen, calls, service


def test_searchable_subjects_remember_selection_and_apply_codes(monkeypatch):
    screen, calls, _ = run_picker(monkeypatch)
    assert not screen.exception and not calls and len(screen.multiselect) == 0
    screen.session_state["source_settings"] = True
    screen.run()
    assert not screen.exception
    assert screen.selectbox(key="term_choice").value == "FA26"
    picker = screen.multiselect[0]
    assert picker.options == ["CHEM · Chemistry", "CS · Computer Science"]
    assert picker.value == ["CHEM"] and picker.proto.max_selections == 4
    picker.select("CS").run()
    assert screen.session_state["active_subjects"] == ["CHEM"]
    screen.session_state["language"] = "es"
    screen.run()
    assert screen.multiselect[0].value == ["CHEM", "CS"]
    # Switching the language renames the settings section in Streamlit. Reopen it.
    screen.session_state["source_settings"] = True
    screen.selectbox(key="term_choice").set_value("SP27").run()
    assert "CHEM · Chemistry" not in screen.multiselect[0].options
    screen.selectbox(key="term_choice").set_value("FA26").run()
    assert screen.multiselect[0].value == ["CHEM", "CS"]
    assert [(m, p) for m, p, _ in calls] == [("GET", "/subjects?term=FA26"), ("GET", "/subjects?term=SP27")]
    next(b for b in screen.button if b.label == app.tr("es", "使用所选来源开始新规划")).click().run()
    assert not screen.exception
    assert screen.session_state["active_subjects"] == ["CHEM", "CS"]
    assert calls[-1][2]["json"]["subjects"] == ["CHEM", "CS"]
    assert screen.query_params["term"] == "FA26"
    assert screen.query_params["subject"] == ["CHEM", "CS"]


def test_missing_directory_keeps_verified_scope_and_retry(monkeypatch):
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
    assert screen.multiselect[0].options[screen.multiselect[0].indices[0]] == "CHEM · Chemistry"
    assert "CS · Computer Science" in screen.multiselect[0].options
    screen.multiselect[0].set_value([]).run()
    assert next(b for b in screen.button if b.label == "Start a new plan with these settings").disabled
    assert all(method == "GET" for method, _, _ in calls)
