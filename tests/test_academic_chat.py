"""The student record and a Cornell reference question have independent effects."""

from fastapi.testclient import TestClient

from coursecompass.api import main
from coursecompass.data import program_requirements

client = TestClient(main.app, base_url="http://test" + main.PREFIX + "/")


def session():
    response = client.post("sessions", json={"term": "SP27", "source_mode": "live", "model_mode": "cornell"})
    assert response.status_code == 200
    return response.json()


def chat(view, message, **settings):
    return client.post("preferences/parse", json={
        "session_id": view["session_id"], "revision": view["revision"], "message": message, **settings,
    })


def advice(status="verified"):
    return {"text": "Example policy from the university.", "status": status,
            "sources": [{"title": "Cornell catalog", "url": "https://catalog.cornell.edu/"}], "as_of": None}


def test_official_lookup_without_gateway_never_sets_student_credit_target(monkeypatch):
    monkeypatch.setattr(main.intake, "interpret", lambda *args: (_ for _ in ()).throw(AssertionError("Model call")))
    calls = []

    def reference(query, profile, language):
        calls.append((query, profile.major, profile.degree_level, language))
        return advice()

    monkeypatch.setattr(program_requirements, "lookup_requirements", reference)
    start = session()
    result = chat(start, "我是计算机科学专业的本科生。我的项目每学期至少需要 12 学分吗？", language="zh", reference_only=True)
    assert result.status_code == 200, result.text
    updated = result.json()
    assert updated["draft"]["major"] == "Computer Science"
    assert updated["draft"]["degree_level"] == "undergraduate"
    assert updated["program_advice"]["sources"] and calls[0][-1] == "zh"
    assert updated["draft"]["min_credits"] is None and updated["draft"]["max_credits"] is None
    assert updated["subjects"] == [] and updated["revision"] == start["revision"] + 1


def test_short_clarification_retains_queried_program_not_student_identity(monkeypatch):
    calls = []

    def reference(query, profile, language):
        calls.append(query)
        return advice("clarify" if len(calls) == 1 else "verified")

    monkeypatch.setattr(program_requirements, "lookup_requirements", reference)
    start = session()
    first = chat(start, "How many credits per semester are required for a master's in Computer Science?")
    assert first.status_code == 200, first.text
    other = session()
    assert other["program_advice"] is None
    last = chat(first.json(), "M.Eng., Ithaca", reference_only=True)
    assert last.status_code == 200, last.text
    assert "Computer Science" in calls[-1] and "Ithaca" in calls[-1]
    assert last.json()["draft"]["major"] is None
    stale = chat(first.json(), "M.S.", reference_only=True)
    assert stale.status_code == 409


def test_local_background_and_unrelated_offline_messages(monkeypatch):
    monkeypatch.setattr(main.intake, "interpret", lambda *args: (_ for _ in ()).throw(AssertionError("Model call")))
    start = session()
    first = chat(start, "I am a computer science undergraduate.", reference_only=True)
    assert first.status_code == 200, first.text
    view = first.json()
    assert view["draft"]["degree_level"] == "undergraduate" and view["subjects"] == []
    assert view["program_advice"] is None
    other = chat(view, "What do you think of these classes?", reference_only=True)
    assert other.status_code == 503 and other.json()["detail"] == "AI_CONNECTION_REQUIRED"
    assert client.get("sessions/" + view["session_id"]).json() == view


def test_lookup_with_a_separate_personal_target_keeps_only_the_declared_target(monkeypatch):
    monkeypatch.setattr(program_requirements, "lookup_requirements", lambda *_: advice())
    view = chat(session(), "Does my program require 12 credits each semester? I want 15 credits.", reference_only=True).json()
    assert view["program_advice"] and view["draft"]["min_credits"] == view["draft"]["max_credits"] == "15"
