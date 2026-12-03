"""Course-number preferences are explicit, multilingual and independent of the installed gateway."""

import pytest

from coursecompass.agent import intake
from coursecompass.agent.course_levels import CourseLevelRangeError, extract_course_levels, read_course_levels
from coursecompass.data.catalog import load_demo
from coursecompass.domain import Profile


@pytest.mark.parametrize(("utterance", "expected"), [
    ("I prefer 5000-level courses", (5000, 5999, "prefer")),
    ("Only courses numbered 5000–6999", (5000, 6999, "only")),
    ("between 1000 and 4000 levels", (1000, 4999, "prefer")),
    ("only courses below 5000", (None, 4999, "only")),
    ("Only 5,000+ courses", (5000, None, "only")),
    ("I want 12 credits and only 5000+ courses", (5000, None, "only")),
    ("Prefer 2xxx through 4xxx", (2000, 4999, "prefer")),
    ("I want 5k courses", (5000, 5999, "prefer")),
    ("Prefiero cursos de nivel 5000 o superior", (5000, None, "prefer")),
    ("Solo cursos entre los niveles 1000 y 4000", (1000, 4999, "only")),
    ("只选五千加以上的课程", (5000, None, "only")),
    ("优先一千级到四千级", (1000, 4999, "prefer")),
    ("课程编号不高于4000", (None, 4000, "prefer")),
    ("course numbers at most 4000", (None, 4000, "prefer")),
    ("课程编号至少1500，最高4500", (1500, 4500, "prefer")),
    ("Only course numbers at least 1500 and at most 4500", (1500, 4500, "only")),
    ("No courses below 5000", (5000, None, "only")),
    ("不要5000级以上的课", (None, 4999, "only")),
])
def test_spoken_course_number_ranges(utterance, expected):
    draft = extract_course_levels(utterance, Profile())
    assert (draft.course_level_min, draft.course_level_max, draft.course_level_mode) == expected


@pytest.mark.parametrize("message", [
    "No 5000-level courses", "Keep INFO 5940", "I only want CS 5000", "I am a master's student.", "I need 12 credits.",
    "How difficult are 6000-level courses?", "I have completed several 5000-level courses.",
    "本科生能上5000级课程吗？", "我去年上过5000级课程", "我的学费五千元", "in the 2026-2027 academic year",
    "I am a student, 2026–2027", "Which 5000-level courses have labs?", "¿Puedo tomar cursos de nivel 5000?",
])
def test_other_numbers_and_queries_preserve_the_explicit_range(message):
    profile = Profile(course_level_min=4000, course_level_mode="only")
    assert extract_course_levels(message, profile) is profile


@pytest.mark.parametrize("message", ["any course level", "课程级别不要限制", "不要限制课程级别", "cualquier nivel"])
def test_clear_returns_new_profile_even_on_repeated_turn(message):
    profile = Profile(course_level_min=4000, course_level_mode="only")
    changed = extract_course_levels(message, profile)
    assert (changed.course_level_min, changed.course_level_max, changed.course_level_mode) == (None, None, "prefer")
    assert extract_course_levels(message, changed) is not changed


@pytest.mark.parametrize("message", ["只选6000级到3000级", "course numbers at least 6000 and at most 4000"])
def test_reversed_bounds_preserve_previous_draft(message):
    profile = Profile(course_level_min=4000, course_level_mode="only")
    with pytest.raises(CourseLevelRangeError, match="COURSE_LEVEL_RANGE_INVALID"):
        extract_course_levels(message, profile)
    assert profile.course_level_min == 4000 and profile.course_level_max is None


@pytest.mark.parametrize("mode", ["mock", "cornell", "live"])
def test_level_only_turn_does_not_answer_pending_question_or_need_model(monkeypatch, mode):
    question = intake._question(4)
    monkeypatch.setattr(intake, "_hosted", lambda *args: pytest.fail("Unnecessary hosted request"))
    draft, pending, _ = intake.interpret("Only 5000+ courses", Profile(), question, mode, load_demo())
    assert not draft.blocked and not draft.preferred_free_days and pending == question
    assert draft.course_level_min == 5000 and draft.course_level_mode == "only"
    assert read_course_levels("Only course numbers at least 1500 and at most 4500", Profile())[1] == ""


def test_level_clause_stays_out_of_existing_gateway_schema(monkeypatch):
    def record(message, profile, pending, snapshot, mode, personal_key):
        assert message == "我想要12学分" and mode == "cornell"
        return profile.model_copy(update={"min_credits": 12}), None, "Review the interpreted profile before confirmation."

    monkeypatch.setattr(intake, "_hosted", record)
    profile, _, _ = intake.interpret("只选5000级以上，我想要12学分", Profile(), None, "cornell", load_demo())
    assert (profile.min_credits, profile.course_level_min, profile.course_level_mode) == (12, 5000, "only")


def test_compound_mock_turn_keeps_credit_and_pin_separate():
    profile, pending, _ = intake.interpret(
        "At least 12 credits and only 5000-level courses and keep INFO 5940", Profile(), None, "mock", load_demo(),
    )
    assert profile.min_credits == 12 and profile.pins == ["INFO 5940"] and pending is None
    assert (profile.course_level_min, profile.course_level_max, profile.course_level_mode) == (5000, 5999, "only")
