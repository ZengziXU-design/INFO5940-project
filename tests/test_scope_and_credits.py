import pytest
from fastapi.testclient import TestClient

from coursecompass.api import main
from coursecompass.data import catalog
from coursecompass.domain import Profile
from coursecompass.optimizer import engine

client = TestClient(main.app, base_url="http://test" + main.PREFIX + "/")


def post(path, view, **values):
    return client.post(path, json={"session_id": view["session_id"], "revision": view["revision"], **values})


@pytest.fixture
def live(monkeypatch):
    def roster(term, subjects):
        return catalog.load_demo().model_copy(update={"id": term + "/".join(subjects), "term": term})

    monkeypatch.setattr(catalog, "load_live", roster)
    result = client.post("sessions", json={"source_mode": "live", "model_mode": "mock", "term": "SP27", "subjects": ["INFO"]})
    assert result.status_code == 200
    return result.json()


def test_credit_target_is_unset_until_provided_in_chat_or_manually(live):
    assert live["draft"]["min_credits"] is None and live["draft"]["max_credits"] is None
    parsed = post("preferences/parse", live, message="I like painting").json()
    assert parsed["draft"]["interests"] and parsed["draft"]["min_credits"] is None
    assert post("preferences/confirm", parsed).json()["detail"] == "CREDIT_RANGE_REQUIRED"
    typed = dict(parsed["draft"], min_credits=12, max_credits=15, completed=["DEMO 600"])
    revised = post("preferences/parse", parsed, message="Fridays must be free", profile=typed).json()
    assert revised["draft"]["completed"] == ["DEMO 600"]
    assert revised["draft"]["min_credits"] == "12" and revised["draft"]["max_credits"] == "15"
    assert revised["draft"]["blocked"][0]["days"] == [4]
    assert post("preferences/parse", revised, message="Keep Mondays free", profile=dict(typed, term="SP22")).status_code == 422
    assert client.get("sessions/" + live["session_id"]).json() == revised


@pytest.mark.parametrize(("minimum", "maximum"), [(8, None), (None, 8), (8, 8)])
def test_one_sided_or_exact_target_yields_verified_nonempty_plan(live, minimum, maximum):
    draft = dict(live["draft"], min_credits=minimum, max_credits=maximum)
    confirmed = post("preferences/confirm", live, profile=draft).json()
    recommended = post("schedules/recommend", confirmed).json()
    schedule = recommended["schedule"]
    credits = float(schedule["credits"])
    assert schedule["picks"] and (minimum is None or minimum <= credits) and (maximum is None or credits <= maximum)
    profile = Profile.model_validate(draft)
    assert profile.accepts_credits(credits)
    assert engine.validate(profile, catalog.load_demo().model_copy(update={"term": "SP27"}), [])


def test_unconfirmed_scope_change_keeps_draft_clarification_and_model(live):
    edited = post("preferences/parse", live, message="At least 12 credits, keep DEMO 101 and Fridays free.").json()
    assert edited["question"]
    result = post("sessions/scope", edited, term="SP24", subjects=["CS", "INFO"]).json()
    assert result["session_id"] == edited["session_id"] and result["revision"] == edited["revision"] + 1
    assert result["subjects"] == ["CS", "INFO"] and result["snapshot"]["term"] == "SP24"
    assert result["draft"] == dict(edited["draft"], term="SP24")
    assert result["profile"] == dict(edited["profile"], term="SP24")
    assert result["question"] == edited["question"] and result["model_mode"] == edited["model_mode"]
    assert post("sessions/scope", result, term="SP24", subjects=["INFO", "CS"]).json() == result


def test_failed_or_stale_scope_keeps_active_timetable_and_preview(live, monkeypatch):
    confirmed = post("preferences/confirm", live, profile=dict(live["draft"], min_credits=12, max_credits=12)).json()
    timetable = post("schedules/recommend", confirmed).json()
    assert timetable["schedule"]
    preview = post("schedules/edits/preview", timetable, course_id="DEMO 315").json()
    assert preview["pending"]
    load_roster = catalog.load_live

    def failed(term, subjects):
        raise ValueError("network failure")

    monkeypatch.setattr(catalog, "load_live", failed)
    assert post("sessions/scope", preview, term="SP24", subjects=["CS"]).status_code == 503
    assert post("sessions/scope", live, term="SP24", subjects=["CS"]).status_code == 409
    assert client.get("sessions/" + live["session_id"]).json() == preview

    def change_during_fetch(term, subjects):
        assert post("preferences/parse", preview, message="At most 18 credits").status_code == 200
        return load_roster(term, subjects)

    monkeypatch.setattr(catalog, "load_live", change_during_fetch)
    assert post("sessions/scope", preview, term="SP24", subjects=["CS"]).status_code == 409
    current = client.get("sessions/" + live["session_id"]).json()
    assert current["snapshot"] == preview["snapshot"] and current["schedule"] == preview["schedule"]
    assert current["draft"]["max_credits"] == "18"
    monkeypatch.setattr(catalog, "load_live", load_roster)
    changed = post("sessions/scope", current, term="SP24", subjects=["CS"]).json()
    assert changed["schedule"] is changed["previous"] is changed["pending"] is None
    assert changed["alternatives"] == [] and not changed["confirmed"]
    assert changed["draft"]["max_credits"] == "18"
    assert post("schedules/recommend", changed).status_code == 409


def test_section_confirmation_is_scoped_to_one_semester(live):
    edited = dict(live["draft"], min_credits=3, eligible_packages=["INFO-1010-12345"])
    confirmed = post("preferences/confirm", live, profile=edited).json()
    expanded = post("sessions/scope", confirmed, term="SP27", subjects=["INFO", "CS"]).json()
    assert expanded["draft"]["eligible_packages"] == ["INFO-1010-12345"]
    changed_term = post("sessions/scope", expanded, term="FA26", subjects=["INFO", "CS"]).json()
    for key in ("draft", "profile"):
        assert changed_term[key]["eligible_packages"] == []
        assert changed_term[key]["min_credits"] == "3"


def test_new_term_requires_review_of_changed_course_conditions(monkeypatch):
    from coursecompass.domain import Course, Evidence, Snapshot

    def roster(term, subjects):
        def offering(code, condition):
            rule = Evidence(label="Published eligibility text", text=condition, source="Cornell Class Roster")
            return Course(id=code, title=code, eligibility="unknown", evidence=[rule])

        changing = "Instructor consent required." if term == "SP27" else "Department consent required."
        return Snapshot(id=term, term=term, source="Cornell Class Roster", courses=[
            offering("ECE 1000", "Prerequisite A"), offering("ECE 2000", changing),
        ])

    monkeypatch.setattr(catalog, "load_live", roster)
    live = client.post("sessions", json={"source_mode": "live", "model_mode": "mock",
                                         "term": "SP27", "subjects": ["ECE"]}).json()
    profile = dict(live["draft"], min_credits=3, eligible=["ECE 1000", "ECE 2000"])
    confirmed = post("preferences/confirm", live, profile=profile).json()
    changed = post("sessions/scope", confirmed, term="FA27", subjects=["ECE"]).json()
    for key in ("draft", "profile"):
        assert changed[key]["eligible"] == ["ECE 1000"]
