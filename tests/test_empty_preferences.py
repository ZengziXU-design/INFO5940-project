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
    assert "最高学分" in summary(page) and "10" in summary(page)
    assert not page.button(key="confirm_profile").disabled
    page.number_input(key="profile_first_0_lo").set_value(11.0).run()
    assert page.button(key="confirm_profile").disabled
    assert not page.session_state["manual_draft"]["valid"]
    page.number_input(key="profile_first_0_hi").set_value(11.0).run()
    assert "11 学分" in summary(page) and not page.button(key="confirm_profile").disabled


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
