"""Check the student's editable draft independently from a saved or generated timetable."""

from streamlit.testing.v1 import AppTest

from coursecompass.domain import Profile


def editor():
    page = AppTest.from_string("""
import streamlit as st
from coursecompass.ui.app import profile_editor
profile_editor(st.session_state.view)
""")
    draft = Profile().model_dump(mode="json")
    draft.update(term="SP27", min_credits=None, max_credits=None)
    page.session_state["language"] = "zh"
    page.session_state["view"] = {
        "session_id": "first", "revision": 0, "draft": draft, "snapshot": {"courses": []}
    }
    return page.run()


def summary(page):
    return "".join(item.proto.body for item in page.get("html"))


def test_requirements_are_empty_until_supplied_and_first_bound_enables_generation():
    page = editor()
    assert not page.exception
    assert "目标学分" not in summary(page) and "12–15" not in summary(page)
    assert page.number_input(key="profile_first_0_lo").value is None
    assert page.number_input(key="profile_first_0_hi").value is None
    assert page.button(key="confirm_profile").disabled
    assert not page.get("file_uploader")
    assert all("成绩单" not in exp.label and "保存偏好" not in exp.label for exp in page.expander)

    # A non-credit requirement should appear immediately and must not imply a credit range.
    page.text_input(key="profile_first_0_interests").set_value("人工智能").run()
    assert "人工智能" in summary(page) and "目标学分" not in summary(page)
    assert page.button(key="confirm_profile").disabled
    page.number_input(key="profile_first_0_hi").set_value(10.0).run()
    assert page.number_input(key="profile_first_0_hi").value == 10
    assert "最高学分" not in summary(page)
    assert not page.button(key="confirm_profile").disabled
    page.number_input(key="profile_first_0_lo").set_value(11.0).run()
    assert page.button(key="confirm_profile").disabled
    assert not page.session_state["manual_draft"]["valid"]
    page.number_input(key="profile_first_0_hi").set_value(11.0).run()
    assert page.number_input(key="profile_first_0_lo").value == page.number_input(key="profile_first_0_hi").value == 11
    assert not page.button(key="confirm_profile").disabled


def test_manual_fields_survive_scope_and_model_revisions_and_new_chat_values_take_precedence():
    page = editor()
    page.number_input(key="profile_first_0_lo").set_value(9).run()
    page.text_input(key="profile_first_0_completed").set_value("info 1300").run()
    previous = page.session_state["view"]
    changed_term = dict(previous["draft"], term="FA24")
    page.session_state["view"] = dict(previous, revision=1, draft=changed_term)
    page.run()
    assert page.session_state["manual_draft"]["profile"]["term"] == "FA24"
    assert page.number_input(key="profile_first_1_lo").value == 9
    assert "INFO 1300" in summary(page)
    page.session_state["view"] = dict(previous, revision=2, draft=dict(changed_term, min_credits="12"))
    page.run()
    assert page.number_input(key="profile_first_2_lo").value == 12
    assert page.number_input(key="profile_first_2_hi").value is None
    assert "INFO 1300" in summary(page)
    assert page.session_state["manual_draft"]["profile"]["completed"] == ["INFO 1300"]


def test_background_suggests_offered_subject_and_checks_policy_before_credit_entry(monkeypatch):
    from copy import deepcopy

    from coursecompass.ui import app

    profile = Profile(term="SP27").model_dump(mode="json")
    view = {
        "session_id": "p", "revision": 0, "source_mode": "live", "model_mode": "cornell",
        "draft": profile.copy(), "profile": profile.copy(), "schedule": None, "subjects": [],
        "snapshot": {"term": "SP27", "source": "Cornell", "courses": []},
    }
    posts = []

    def request(method, path, **kwargs):
        if path == "/terms":
            return {"terms": ["SP27"]}
        if path == "/capabilities":
            return {"cornell": {"ready": False, "reason": "not_configured"}}
        if path.startswith("/subjects?"):
            return {"subjects": [{"code": "CS", "name": "Computer Science"}]}
        if path == "/preferences/parse":
            body = kwargs["json"]
            posts.append(body)
            assert body["reference_only"] and body["language"] == "en"
            view.update(draft=body["profile"], message="", program_advice={
                "status": "clarify", "text": "Which Cornell college are you in?", "sources": [], "as_of": None,
            }, revision=1)
        elif path == "/sessions/scope":
            view.update(subjects=kwargs["json"]["subjects"], revision=2)
        else:
            assert path == "/sessions"
        return deepcopy(view)

    monkeypatch.setattr(app, "api", request)
    page = AppTest.from_string("from coursecompass.ui.app import main\nmain()").run()
    assert page.selectbox(key="language").value == "en" and not page.chat_input[0].disabled
    page.text_input(key="profile_p_0_major").set_value("Computer Science").run()
    page.selectbox(key="profile_p_0_degree_level").set_value("undergraduate").run()
    assert page.selectbox(key="profile_p_0_campus").value is None
    page.selectbox(key="profile_p_0_campus").set_value("Ithaca").run()
    assert "Undergraduate" in summary(page) and "Computer Science" in summary(page) and "Ithaca" in summary(page)
    assert page.multiselect(key="subject_picker_SP27").value == [] and page.button(key="confirm_profile").disabled
    page.button(key="check_program_credits").click().run()
    assert posts[-1]["profile"]["degree_level"] == "undergraduate" and posts[-1]["profile"]["campus"] == "Ithaca"
    assert page.session_state["view"]["draft"]["min_credits"] is None
    assert "Which Cornell college" in summary(page)
    page.button(key="use_major_subject").click().run()
    assert not page.exception and page.multiselect(key="subject_picker_SP27").value == ["CS"]
