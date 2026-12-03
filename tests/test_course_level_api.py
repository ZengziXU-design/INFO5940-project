"""Exercise course-number changes at the same session boundary as the planner."""

from fastapi.testclient import TestClient

from coursecompass.api import main

client = TestClient(main.app, base_url="http://test" + main.PREFIX + "/")


def send(path, view, **values):
    return client.post(path, json={"session_id": view["session_id"], "revision": view["revision"], **values})


def test_chat_confirmation_timetable_and_manual_change(monkeypatch):
    snapshot = main.catalog.load_demo()
    for course, number in zip(snapshot.courses, (1200, 3100, 5100, 6100), strict=True):
        course.id = f"DEMO {number}"
    monkeypatch.setattr(main.catalog, "load_demo", lambda: snapshot)
    start = client.post("sessions", json={}).json()
    assert start["draft"]["course_level_min"] is None
    profile = {**start["draft"], "min_credits": 4, "max_credits": 4, "degree_level": "undergraduate"}
    result = send("preferences/parse", start, profile=profile, message="只选5000级及以上的课程。", language="zh")
    assert result.status_code == 200, result.text
    draft = result.json()
    assert draft["draft"]["course_level_min"] == 5000 and draft["draft"]["course_level_mode"] == "only"
    assert draft["profile"]["course_level_min"] is None
    confirmed = send("preferences/confirm", draft).json()
    plan = send("schedules/recommend", confirmed).json()
    assert plan["schedule"]
    assert all(int(p["course_id"].split()[1]) >= 5000 for p in plan["schedule"]["picks"])
    blocked = send("schedules/edits/preview", plan, course_id="DEMO 1200").json()
    assert blocked["pending"]["errors"] and blocked["schedule"] == plan["schedule"]
    low = {**plan["draft"], "course_level_mode": "only", "course_level_min": None, "course_level_max": 3999}
    changed = send("preferences/confirm", blocked, profile=low).json()
    next_plan = send("schedules/recommend", changed).json()
    assert all(int(p["course_id"].split()[1]) < 4000 for p in next_plan["schedule"]["picks"])


def test_disconnected_chat_invalid_range_and_clear(monkeypatch):
    start = client.post("sessions", json={"term": "SP27", "source_mode": "live", "model_mode": "cornell"}).json()
    def model_unavailable(*args, **kwargs):
        raise main.intake.ProviderUnavailable("cornell", OSError("offline"))
    monkeypatch.setattr(main.intake, "interpret", model_unavailable)
    result = send("preferences/parse", start, message="Prefer 5000-level courses and above.")
    assert result.status_code == 200, result.text
    changed = result.json()
    assert changed["draft"]["course_level_min"] == 5000 and changed["draft"]["course_level_mode"] == "prefer"
    invalid = send("preferences/parse", changed, message="Only courses between 8000 and 4000.", reference_only=True)
    assert invalid.status_code == 422 and invalid.json()["detail"] == "COURSE_LEVEL_RANGE_INVALID"
    assert client.get("sessions/" + changed["session_id"]).json()["revision"] == changed["revision"]
    clear = send("preferences/parse", changed, message="Clear my course level preference.", reference_only=True)
    assert clear.status_code == 200, clear.text
    assert clear.json()["draft"]["course_level_min"] is None and clear.json()["draft"]["course_level_max"] is None


def test_saved_soft_range_respects_an_existing_hard_range(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path))
    start = client.post("sessions", json={}).json()
    prefer = {**start["draft"], "course_level_min": 3000, "course_level_max": 4999}
    confirmed = send("preferences/confirm", start, profile=prefer).json()
    assert send("preferences/save", confirmed).status_code == 200
    other = client.post("sessions", json={}).json()
    restored = send("preferences/restore", other).json()
    assert restored["draft"]["course_level_min"] == 3000
    hard = {**restored["draft"], "course_level_min": 5000, "course_level_max": None, "course_level_mode": "only"}
    strict = send("preferences/confirm", restored, profile=hard).json()
    restored_again = send("preferences/restore", strict).json()
    assert restored_again["draft"]["course_level_min"] == 5000 and restored_again["draft"]["course_level_max"] is None


def test_program_policy_question_keeps_reported_level_out_of_preferences(monkeypatch):
    monkeypatch.setattr(main.program_requirements, "lookup_requirements", lambda *_: {
        "text": "Consult the program's published requirements.", "sources": [], "status": "partial",
    })
    start = client.post("sessions", json={"term": "SP27", "source_mode": "live", "model_mode": "cornell"}).json()
    query = "Does my program require 12 credits in 5000-level courses?"
    view = send("preferences/parse", start, message=query, reference_only=True).json()
    assert view["program_advice"] and view["draft"]["course_level_min"] is None
    combined = send("preferences/parse", view, message=query + " I prefer 3000-level courses.", reference_only=True)
    assert combined.status_code == 200, combined.text
    draft = combined.json()["draft"]
    assert (draft["course_level_min"], draft["course_level_max"]) == (3000, 3999)
    assert draft["min_credits"] is None
