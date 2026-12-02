import pytest
from hypothesis import given
from hypothesis import strategies as st
from test_engine import course, ids, snapshot

from coursecompass.agent import intake
from coursecompass.agent.academic import extract_background, suggest_subject
from coursecompass.domain import Profile
from coursecompass.optimizer.engine import alternatives, preview_edit, recommend
from coursecompass.scoring.ranking import level_penalty


@pytest.mark.parametrize(
    ("message", "major", "level", "subtype"),
    [
        (
            "I’m a Cornell undergraduate majoring in Computer Science",
            "Computer Science",
            "undergraduate",
            None,
        ),
        ("我是一个本科学生，专业是计算机科学", "Computer Science", "undergraduate", None),
        ("我是本科生，主修心理学", "Psychology", "undergraduate", None),
        ("我是Cornell的CS本科学生", "Computer Science", "undergraduate", None),
        ("I am a Biology undergraduate at Cornell.", "Biology", "undergraduate", None),
        ("I'm a mechanical engineering undergraduate.", "Mechanical Engineering", "undergraduate", None),
        ("I'm an Art History doctoral student.", "Art History", "doctoral", None),
        ("I'm a Supply Chain Management master's student.", "Supply Chain Management", "masters", None),
        ("I'm an undergraduate in Environmental Studies.", "Environmental Studies", "undergraduate", None),
        ("I'm an undergraduate taking Economics courses.", None, "undergraduate", None),
        ("I'm an international undergraduate student interested in Biology", None, "undergraduate", None),
        ("我在康奈尔大学读计算机工程硕士", "Computer Engineering", "masters", None),
        ("我是计算机专业的工程硕士", "Computer Science", "masters", "M.Eng."),
        ("我在康奈尔大学读化学工程硕士", "Chemical Engineering", "masters", None),
        ("我是本科学生，主修材料科学与工程", "Materials Science and Engineering", "undergraduate", None),
        ("我是生物学专业的本科生", "Biological Sciences", "undergraduate", None),
        ("I’m a CS major", "Computer Science", None, None),
        ("我是信息科学专业的硕士生，想看 CS 的课。", "Information Science", "masters", None),
        ("Soy estudiante de maestría en psicología", "Psychology", "masters", None),
        ("I'm a student in CS", "Computer Science", None, None),
        ("My major is Applied Economics and Management", "Applied Economics and Management", None, None),
        (
            "I'm a CS M.Eng. student; how many credits does a doctoral student need?",
            "Computer Science",
            "masters",
            "M.Eng.",
        ),
        ("My major is Psychology. I'm a doctoral student.", "Psychology", "doctoral", None),
        ("I'm an Information Science MPS student", "Information Science", "masters", "M.P.S."),
        ("我是文理学院的数学本科生", "Mathematics", "undergraduate", None),
        (
            "I am pursuing a Bachelor of Science in Applied Mathematics",
            "Applied Mathematics",
            "undergraduate",
            "B.S.",
        ),
        ("What does a CS master's student need to take?", None, None, None),
        ("If I'm an M.Eng. student, are the requirements different?", None, None, None),
        ("I’m asking about the Computer Science master’s degree", None, None, None),
        ("I am taking CS courses", None, None, None),
        ("I'm not a master's student in mathematics.", None, None, None),
        ("My friend is a doctoral student in Economics", None, None, None),
        ("I am asking for my friend, a CS undergraduate", None, None, None),
        ("我在考虑申请康奈尔的信息科学硕士", None, None, None),
    ],
)
def test_self_report(message, major, level, subtype):
    parsed = extract_background(message, Profile())
    assert (parsed.major, parsed.degree_level, parsed.degree_program) == (major, level, subtype)
    assert not parsed.interests and parsed.min_credits is None


def test_background_corrections_and_directory_offer():
    base = extract_background("I’m a CS M.Eng. student in the College of Engineering", Profile())
    assert base.college == "College of Engineering"
    updated = extract_background("My major is now Psychology. I'm an undergraduate.", base)
    assert updated.major == "Psychology" and updated.degree_level == "undergraduate"
    assert updated.degree_program is None
    assert extract_background("How many credits does an M.Eng. require?", updated) == updated
    assert suggest_subject("心理学", [{"name": "Psychology", "code": "PSYCH"}]) == "PSYCH"
    assert suggest_subject("心理学", [{"name": "Chemistry", "code": "CHEM"}]) is None


@pytest.mark.parametrize("mode", ["mock", "cornell", "live"])
def test_mode_compatibility(monkeypatch, mode):
    monkeypatch.setattr(intake, "_hosted", lambda message, profile, *args: (profile, None, "OK"))
    parsed, _, _ = intake.interpret("I'm a PSYCH undergraduate", Profile(), None, mode, snapshot())
    assert parsed.major == "Psychology" and parsed.degree_level == "undergraduate"


@pytest.mark.parametrize(
    ("level", "first", "alternative"),
    [
        ("undergraduate", "CS 1300", "CS 2300"),
        ("masters", "CS 5300", "CS 6300"),
        ("doctoral", "CS 5300", "CS 6300"),
    ],
)
def test_scheduled_and_alternative_level_preference(level, first, alternative):
    catalog = snapshot(*(course(f"CS {n}") for n in (1300, 2300, 5300, 6300, 9000)))
    profile = Profile(min_credits=4, max_credits=4, degree_level=level)
    week, _, _ = recommend(profile, catalog)
    assert ids(week) == [first]
    cards = alternatives(profile, catalog, week)
    assert cards[0]["course_id"] == alternative
    opposite = "CS 5300" if level == "undergraduate" else "CS 1300"
    swapped, errors, _ = preview_edit(profile, catalog, week, opposite)
    assert not errors and ids(swapped) == [opposite]
    pinned, _, _ = recommend(profile.model_copy(update={"pins": [opposite]}), catalog)
    assert ids(pinned) == [opposite]


@given(st.integers(1100, 4999), st.integers(5000, 7999))
def test_standard_course_levels(undergrad, grad):
    assert level_penalty("undergraduate", f"CS {undergrad}") < level_penalty("undergraduate", f"CS {grad}")
    assert level_penalty("masters", f"CS {grad}") < level_penalty("masters", f"CS {undergrad}")


@pytest.mark.parametrize(
    ("message", "campus", "major"),
    [
        ("I am a Computer Science M.Eng. student in Ithaca.", "Ithaca", "Computer Science"),
        ("我是康奈尔科技校区的信息科学硕士生。", "Cornell Tech", "Information Science"),
        ("我在伊萨卡校区读计算机硕士。", "Ithaca", "Computer Science"),
        ("Soy estudiante de informática en Cornell Tech.", "Cornell Tech", "Computer Science"),
        ("我是信息科学 MPS 学生，在 Ithaca 就读", "Ithaca", "Information Science"),
        ("My campus is Ithaca.", "Ithaca", None),
    ],
)
def test_self_reported_campus_and_follow_up(message, campus, major):
    base = extract_background(message, Profile(college="College of Engineering"))
    assert base.campus == campus and base.major == major and base.college == "College of Engineering"
    assert extract_background("What are the Cornell Tech M.Eng. requirements?", base) == base
    assert extract_background("What are my semester requirements?", base) == base
    assert extract_background("I'm comparing Ithaca and Cornell Tech", base) == base
