"""Course numbers can be edited directly or supplied by the planning conversation."""

from streamlit.testing.v1 import AppTest

from coursecompass.domain import Profile
from coursecompass.ui.board_i18n import localize_reason


def editor(language="en"):
    page = AppTest.from_string("""
import streamlit as st
from coursecompass.ui.app import profile_editor
profile_editor(st.session_state.view)
""")
    draft = Profile(term="SP27", min_credits=12).model_dump(mode="json")
    page.session_state["language"] = language
    page.session_state["view"] = {
        "session_id": "plan", "revision": 1, "profile": draft.copy(),
        "draft": draft, "snapshot": {"courses": []},
    }
    return page.run()


def test_select_and_clear_course_bounds_without_changing_confirmed_profile():
    page = editor()
    prefix = "profile_plan_1_"
    assert not page.exception
    lower = page.selectbox(key=prefix + "course_level_min")
    upper = page.selectbox(key=prefix + "course_level_max")
    assert lower.value is None and upper.value is None
    assert "1000" in lower.options and "9999" in upper.options
    assert not page.radio
    lower.set_value("5000").run()
    assert page.radio(key=prefix + "course_level_mode").value == "prefer"
    page.radio(key=prefix + "course_level_mode").set_value("only").run()
    page.selectbox(key=prefix + "course_level_max").set_value("4999").run()
    assert page.error and page.button(key="confirm_profile").disabled
    page.selectbox(key=prefix + "course_level_max").set_value("6999").run()
    changed = page.session_state["manual_draft"]
    assert changed["valid"] and changed["profile"]["course_level_mode"] == "only"
    assert (changed["profile"]["course_level_min"], changed["profile"]["course_level_max"]) == (5000, 6999)
    assert page.session_state["view"]["profile"].get("course_level_min") is None
    page.selectbox(key=prefix + "course_level_min").set_value(None).run()
    assert page.session_state["manual_draft"]["profile"]["course_level_max"] == 6999
    page.selectbox(key=prefix + "course_level_max").set_value(None).run()
    assert not page.radio and "manual_draft" not in page.session_state


def test_chat_number_range_updates_existing_widgets_and_preserves_other_manual_edits():
    page = editor("es")
    prefix = "profile_plan_1_"
    page.selectbox(key=prefix + "course_level_min").set_value("3000").run()
    page.radio(key=prefix + "course_level_mode").set_value("only").run()
    page.number_input(key=prefix + "lo").set_value(14).run()
    view = page.session_state["view"]
    page.session_state["view"] = dict(view, revision=2, draft=dict(
        view["draft"], course_level_min=None, course_level_max=6749, course_level_mode="prefer",
    ))
    page.run()
    prefix = "profile_plan_2_"
    assert not page.exception
    assert page.selectbox(key=prefix + "course_level_min").value is None
    high = page.selectbox(key=prefix + "course_level_max")
    assert high.value == 6749 and high.label == "Número de curso máximo"
    assert page.radio(key=prefix + "course_level_mode").value == "prefer"
    assert page.number_input(key=prefix + "lo").value == 14


def test_range_diagnostics_localize_the_course_and_pin_reason():
    msg = "Pinned course INFO 1300: INFO 1300 is outside the required course-number range."
    for lang in ("zh", "es"):
        localized = localize_reason(msg, lang)
        assert "INFO 1300" in localized and "outside the required" not in localized
