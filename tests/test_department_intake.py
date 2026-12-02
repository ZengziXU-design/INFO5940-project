import pytest
from test_scope_and_credits import client, post

from coursecompass.agent import subject_intent
from coursecompass.api import main
from coursecompass.data import catalog


@pytest.fixture
def directory(monkeypatch):
    subjects = {
        "CS": "Computer Science",
        "INFO": "Information Science",
        "MATH": "Mathematics",
        "PSYCH": "Psychology",
        "ECE": "Electrical and Computer Engineering",
    }
    monkeypatch.setattr(
        catalog,
        "published_subjects",
        lambda term: {"subjects": [{"code": code, "name": name} for code, name in subjects.items()]},
    )


@pytest.mark.parametrize(
    ("prompt", "old", "expected"),
    [
        ("CS", [], ["CS"]),
        ("cs and info", [], ["CS", "INFO"]),
        ("I'd like to take Electrical and Computer Engineering courses.", [], ["ECE"]),
        ("我想选计算机和心理学的课。", [], ["CS", "PSYCH"]),
        ("我想选 CS 和 INFO 的课，一共 12 到 15 学分，周五必须没课", [], ["CS", "INFO"]),
        ("I'm a CS major, but I'd like to take psychology courses for 12 credits.", [], ["PSYCH"]),
        ("院系选 CS 和 INFO", [], ["CS", "INFO"]),
        ("añade cursos de psicología", ["INFO"], ["INFO", "PSYCH"]),
        ("Also add MATH and remove CS", ["CS", "INFO"], ["INFO", "MATH"]),
        ("不要选CS，改成心理学", ["CS"], ["PSYCH"]),
        ("只看数学的课", ["CS", "INFO"], ["MATH"]),
        ("clear all departments", ["INFO"], []),
        ("我是 CS 学生，对心理学感兴趣", [], []),
        ("I am a CS major interested in math.", [], []),
        ("Keep CS 1110, I completed INFO 1300.", [], []),
        ("I like Computer Science and Psychology", ["INFO"], ["INFO"]),
        ("我是数学专业，周五没课", ["INFO"], ["INFO"]),
    ],
)
def test_explicit_intent_only(directory, prompt, old, expected):
    assert subject_intent.requested_subjects(prompt, old, "SP27")[0] == expected


def test_empty_chat_selection_and_clear_are_transactional(monkeypatch, directory):
    loads = []

    def roster(term, codes):
        assert codes  # A blank session or a cleared scope does not read the course feed.
        loads.append((term, codes))
        if codes == ["ECE"]:
            raise ValueError("Cornell unavailable")
        return catalog.load_demo().model_copy(update={"term": term, "id": term + "-".join(codes)})

    monkeypatch.setattr(catalog, "load_live", roster)
    empty = client.post("sessions", json={"source_mode": "live", "term": "SP27"}).json()
    assert empty["subjects"] == empty["snapshot"]["courses"] == [] and not loads
    typed = dict(empty["draft"], min_credits=12)
    assert post("preferences/confirm", empty, profile=typed).json()["detail"] == "SUBJECTS_REQUIRED"
    message = "我想选 CS 和 INFO 的课，一共 12 到 15 学分，周五必须没课"
    chosen = post("preferences/parse", empty, message=message).json()
    assert chosen["subjects"] == ["CS", "INFO"] and chosen["draft"]["min_credits"] == "12"
    assert chosen["snapshot"]["courses"] and chosen["session_id"] == empty["session_id"]
    confirmed = post("preferences/confirm", chosen, profile=chosen["draft"]).json()
    recommended = post("schedules/recommend", confirmed).json()
    assert recommended["schedule"]
    assert post("preferences/parse", recommended, message="Only ECE").status_code == 503
    assert client.get("sessions/" + recommended["session_id"]).json() == recommended
    cleared = post("sessions/scope", recommended, term="SP27", subjects=[]).json()
    assert cleared["subjects"] == cleared["snapshot"]["courses"] == []
    assert cleared["draft"] == recommended["draft"] and cleared["schedule"] is None
    assert not cleared["confirmed"] and cleared["session_id"] == recommended["session_id"]
    assert post("sessions/scope", cleared, term="SP24", subjects=[]).json()["draft"]["term"] == "SP24"
    assert loads == [("SP27", ["CS", "INFO"]), ("SP27", ["ECE"])]


def test_reject_partial_or_stale_selection(monkeypatch, directory):
    start = client.post("sessions", json={"source_mode": "live", "term": "SP27"}).json()
    assert (
        post("preferences/parse", start, message="Departments: CS and UNKNOWN").json()["detail"]
        == "SUBJECT_UNKNOWN"
    )
    assert (
        post("preferences/parse", start, message="CS, INFO, MATH, PSYCH, ECE").json()["detail"]
        == "SUBJECT_LIMIT"
    )
    assert client.get("sessions/" + start["session_id"]).json() == start

    def concurrent(term, codes):
        assert post("preferences/parse", start, message="12 credits").status_code == 200
        return catalog.load_demo().model_copy(update={"term": term})

    monkeypatch.setattr(catalog, "load_live", concurrent)
    assert post("preferences/parse", start, message="CS").status_code == 409
    current = client.get("sessions/" + start["session_id"]).json()
    assert current["subjects"] == [] and current["draft"]["min_credits"] == "12"


def test_hosted_model_failure_preserves_scope_and_draft(monkeypatch, directory):
    start = client.post(
        "sessions", json={"source_mode": "live", "term": "SP24", "model_mode": "cornell"}
    ).json()
    monkeypatch.setattr(
        catalog, "load_live", lambda term, codes: catalog.load_demo().model_copy(update={"term": term})
    )

    def unavailable(*args):
        raise main.intake.ProviderUnavailable("cornell", RuntimeError())

    monkeypatch.setattr(main.intake, "interpret", unavailable)
    assert post("preferences/parse", start, message="Select CS").status_code == 503
    assert client.get("sessions/" + start["session_id"]).json() == start


@pytest.mark.parametrize(
    ("request_text", "old_topics", "returned", "expected"),
    [
        (
            "我想选 INFO 的课，12 到 15 学分，周五必须没有课。",
            ["design"],
            ["INFO", "Information Science"],
            ["design"],
        ),
        ("我想选 INFO 的课，12 到 15 学分。", ["INFO"], ["INFO"], ["INFO"]),
        (
            "Add INFO courses. I also like Information Science and robotics.",
            [],
            ["INFO", "robotics"],
            ["INFO", "robotics"],
        ),
        ("我想选 INFO 的课，我对信息科学感兴趣。", [], ["INFO"], ["INFO"]),
    ],
)
def test_department_selection_is_not_a_model_generated_interest(
    monkeypatch, directory, request_text, old_topics, returned, expected
):
    view = client.post(
        "sessions", json={"source_mode": "live", "term": "SP27", "model_mode": "cornell"}
    ).json()
    monkeypatch.setattr(
        catalog, "load_live", lambda term, codes: catalog.load_demo().model_copy(update={"term": term})
    )

    def patch(schema, instruction, *args):
        assert "department selection separately" in instruction
        return schema(
            **{
                **dict.fromkeys(("min_credits", "max_credits", "weekly_hours", "clarification")),
                **{k: [] for k in schema.model_fields if k.endswith(("_add", "_remove", "_days", "_set"))},
                "interests_to_add": returned,
            }
        )

    monkeypatch.setattr(main.intake, "_parsed", patch)
    updated = post(
        "preferences/parse", view, message=request_text, profile=dict(view["draft"], interests=old_topics)
    ).json()
    assert updated["subjects"] == ["INFO"] and updated["draft"]["interests"] == expected
    cleared = post("sessions/scope", updated, term="SP27", subjects=[]).json()
    assert cleared["subjects"] == [] and cleared["draft"]["interests"] == expected
