from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from coursecompass.api.main import app

client = TestClient(app)
base = "/api/v1"


def post(route, view, **extra):
    return client.post(
        base + route, json={"session_id": view["session_id"], "revision": view["revision"], **extra}
    )


def start_plan():
    initial = client.post(base + "/sessions", json={}).json()
    profile = {**initial["draft"], "pins": ["DEMO 101"], "blocked": [{"days": [4], "start": 0, "end": 1440}]}
    confirmed = post("/preferences/confirm", initial, profile=profile).json()
    response = post("/schedules/recommend", confirmed)
    assert response.status_code == 200
    result = response.json()
    assert {p["course_id"] for p in result["schedule"]["picks"]} == {"DEMO 101", "DEMO 210", "DEMO 240"}
    return result


def test_cancel_confirm_duplicate_and_isolation():
    first = start_plan()
    other = start_plan()
    preview = post("/schedules/edits/preview", first, course_id="DEMO 315").json()
    assert preview["pending"]["outgoing_id"] == "DEMO 210"
    assert preview["summary"] == first["summary"]
    cancel = post("/schedules/changes/" + preview["pending"]["id"] + "/cancel", preview).json()
    assert cancel["schedule"] == first["schedule"]
    new = post("/schedules/edits/preview", cancel, course_id="DEMO 315").json()
    url = "/schedules/changes/" + new["pending"]["id"] + "/confirm"
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda _: post(url, new), range(2)))
    assert sorted(r.status_code for r in replies) == [200, 409]
    actual = next(r.json() for r in replies if r.status_code == 200)
    assert {p["course_id"] for p in actual["schedule"]["picks"]} == {"DEMO 101", "DEMO 315", "DEMO 240"}
    selected = {item["course_id"]: item for item in actual["summary"]["selected"]}
    assert set(selected) == {"DEMO 101", "DEMO 315", "DEMO 240"}
    assert selected["DEMO 315"]["manual"] is True
    assert selected["DEMO 101"]["pinned"] is True
    assert all(item["course_id"] not in selected for item in actual["summary"]["highlights"])
    assert client.get(base + "/sessions/" + other["session_id"]).json()["schedule"] == first["schedule"]


def test_ambiguous_request_and_missing_course():
    initial = client.post(base + "/sessions", json={}).json()
    parsed = post(
        "/preferences/parse", initial, message="I want 12-15 credits and Fridays free. Keep DEMO 101."
    )
    assert parsed.status_code == 200
    draft = parsed.json()
    assert draft["question"] and draft["schedule"] is None
    assert post("/schedules/recommend", draft).status_code == 409
    assert client.get(base + "/courses/NOPE", params={"session_id": initial["session_id"]}).status_code == 404


def test_confirmed_hard_change_revalidates():
    active = start_plan()
    changed = {**active["profile"], "blocked": [{"days": [0, 4], "start": 0, "end": 1440}]}
    result = post("/preferences/confirm", active, profile=changed).json()
    assert result["schedule"] is None
    assert result["previous"] == active["schedule"]
    checked = post("/schedules/recommend", result).json()
    assert checked["schedule"] is None and "101" in checked["message"]


def test_superseded_preview_is_stale():
    active = start_plan()
    first = post("/schedules/edits/preview", active, course_id="DEMO 315").json()
    second = post("/schedules/edits/preview", first, course_id="DEMO 315").json()
    assert first["pending"]["id"] != second["pending"]["id"]
    assert post("/schedules/changes/" + first["pending"]["id"] + "/confirm", second).status_code == 409


def test_cornell_and_personal_openai_credentials_are_independent(monkeypatch):
    from coursecompass.api import main

    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "")
    monkeypatch.setenv("OPENAI_API_KEY", "personal-test-only")
    monkeypatch.setenv("COURSECOMPASS_ENABLE_LIVE_MODEL", "1")
    monkeypatch.setattr(main, "load_course_key", lambda: None)
    missing = client.post(base + "/sessions", json={"model_mode": "cornell"})
    assert missing.status_code == 200 and missing.json()["model_mode"] == "cornell"
    assert client.post(base + "/sessions", json={"model_mode": "live"}).status_code == 200

    monkeypatch.delenv("OPENAI_API_KEY")
    monkeypatch.setattr(main, "load_course_key", lambda: "course-test-only")
    ready = client.post(base + "/sessions", json={"model_mode": "cornell"})
    assert ready.status_code == 200 and ready.json()["model_mode"] == "cornell"
    assert "course-test-only" not in ready.text
    assert client.post(base + "/sessions", json={"model_mode": "live"}).status_code == 422


def test_shortfall_diagnostics_are_scoped_to_the_attempt_and_cleared_on_revision():
    initial = client.post(base + "/sessions", json={}).json()
    profile = {**initial["draft"], "min_credits": 80, "max_credits": 85}
    confirmed = post("/preferences/confirm", initial, profile=profile).json()
    failed = post("/schedules/recommend", confirmed).json()
    assert failed["schedule"] is None
    assert 0 < float(failed["diagnostics"]["max_verified_credits"]) < 80
    assert failed["profile"] == confirmed["profile"]
    again = client.get(base + "/sessions/" + failed["session_id"]).json()
    assert again["diagnostics"] == failed["diagnostics"]
    edited = post("/preferences/confirm", failed, profile=initial["draft"]).json()
    assert edited["diagnostics"] is None
    assert post("/schedules/recommend", edited).json()["schedule"]
