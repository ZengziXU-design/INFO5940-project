from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from coursecompass.data import catalog, store
from coursecompass.domain import Profile, Snapshot
from coursecompass.optimizer.engine import recommend_detailed, validate
from coursecompass.ui.board import course_details


def section(number, kind, *, day="MW", start="09:00AM", end="09:50AM", mode="In Person"):
    return {
        "classNbr": number,
        "ssrComponent": kind,
        "instrModeDescr": mode,
        "meetings": [
            {
                "pattern": day,
                "timeStart": start,
                "timeEnd": end,
                "startDt": "08/26/2024",
                "endDt": "12/09/2024",
                "instructors": [],
            }
        ],
    }


def record():
    return {
        "subject": "INFO",
        "catalogNbr": "1300",
        "titleLong": "Web Design",
        "description": "Official syllabus.",
        "enrollGroups": [
            {
                "unitsMinimum": 3.5,
                "unitsMaximum": 4,
                "componentsRequired": ["LEC", "DIS"],
                "classSections": [section(101, "LEC"), section(201, "DIS", day="F")],
            }
        ],
    }


def test_demo_identity_and_source():
    term = catalog.load_demo()
    assert term.term == "DEMO" and "synthetic" in term.source.lower()
    by_id = {c.id: c for c in term.courses}
    assert by_id["DEMO 210"].packages[0].meetings == by_id["DEMO 315"].packages[0].meetings
    assert all(c.workload_hours is None for c in term.courses)


def test_live_group_requires_all_components_and_keeps_date_range():
    c = catalog._course(record(), "FA24", "2026-12-02")
    package = c.packages[0]
    assert package.credit_min == Decimal("3.5")
    assert [m.days for m in package.meetings] == [[0, 2], [4]]
    assert package.meetings[1].start_date.isoformat() == "2024-08-26"
    assert c.source.endswith("/FA24/class/INFO/1300")
    incomplete = record()
    incomplete["enrollGroups"][0]["classSections"].pop()
    assert catalog._course(incomplete, "FA24", "2026-12-02").packages == []


def test_ambiguous_pairing_and_missing_evidence():
    group = record()["enrollGroups"][0]
    group["classSections"] += [section(102, "LEC"), section(202, "DIS")]
    assert catalog._component_packages(group, "INFO 1300") == []
    raw = record()
    raw["catalogPrereqCoreq"] = "Instructor permission"
    c = catalog._course(raw, "FA24", "2026-12-02")
    assert c.eligibility == "unknown" and not c.fits and c.workload_hours is None


@pytest.mark.parametrize(
    ("mode", "timing"),
    [("Online", "tba"), ("Online Asynchronous", "async"), ("Mixed synchronous/asynchronous", "tba")],
)
def test_tba_and_async(mode, timing):
    group = record()["enrollGroups"][0]
    group["componentsRequired"] = ["LEC"]
    group["classSections"] = [section(101, "LEC", day="", start="", end="", mode=mode)]
    p = catalog._component_packages(group, "INFO 1300")[0]
    assert p.timing == timing and not p.meetings


def test_term_scope_and_stable_snapshot(monkeypatch):
    raw = record()
    other = deepcopy(raw)
    other["subject"] = "MATH"

    def mock_official(path, params, key, deadline):
        assert params == {"roster": "FA24", "subject": "INFO"}
        return {"classes": [raw, other]}, "2026-12-02", "live"

    monkeypatch.setattr(catalog, "_official", mock_official)
    snap = catalog.load_live("fa24", ["info"])
    assert not snap.complete
    assert [c.id for c in snap.courses] == ["INFO 1300"]
    assert snap.id == catalog.load_live("FA24", ["INFO"]).id


def test_cache_and_explicit_preferences(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path))
    assert store.load_preferences() is None
    weights = Profile().weights
    store.save_preferences({"weights": weights, "interests": ["policy"]})
    assert store.load_preferences() == {"weights": weights, "interests": ["policy"]}
    with pytest.raises(ValueError):
        store.save_preferences({"completed": ["INFO 1300"]})
    assert store.load_preferences()["interests"] == ["policy"]


def test_expired_cache_labels_network_failure(monkeypatch):
    then = (datetime.now(UTC) - timedelta(days=3)).isoformat()
    monkeypatch.setattr(store, "cached", lambda key: ({"prior": "term"}, then))

    def unavailable(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "AsyncClient", unavailable)
    payload, stamp, mode = catalog._official("/test", {}, "unused")
    assert payload == {"prior": "term"} and stamp == then and "stale" in mode


def test_multiple_subjects_share_one_deadline(monkeypatch):
    deadlines = []

    def reply(path, params, key, deadline):
        deadlines.append(deadline)
        raw = record()
        raw["subject"] = params["subject"]
        return {"classes": [raw]}, "2026-12-02", "live"

    monkeypatch.setattr(catalog, "_official", reply)
    catalog.load_live("FA24", ["INFO", "MATH"])
    assert len(deadlines) == 2 and deadlines[0] == deadlines[1]


def test_network_budget_bounds_slow_stream(monkeypatch):
    import asyncio
    import time

    original_client = httpx.AsyncClient

    class SlowBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            while True:
                await asyncio.sleep(0.008)
                yield b"x"

    async def handler(request):
        return httpx.Response(200, stream=SlowBody())

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        asyncio.run(catalog._download("/test", {}, started + 0.05))
    assert time.monotonic() - started < 1


def test_cornell_tech_note_shared_by_all_packages_keeps_course_evidence():
    raw = record()
    raw["enrollGroups"][0]["classSections"][0]["notes"] = [
        {"descrlong": "Enrollment limited to: Cornell Tech students."},
        {"descrlong": "Please bring a laptop and check the website for enrollment help."},
    ]
    raw["enrollGroups"][0]["classSections"].append(section(202, "DIS", day="W"))
    course = catalog._course(raw, "SP27", "2026-12-02")
    assert len(course.packages) == 2 and course.eligibility == "unknown"
    assert [(e.text, e.source) for e in course.evidence if e.label == "Published eligibility text"] == [
        ("Enrollment limited to: Cornell Tech students.", course.source)
    ]
    assert all(not p.enrollment_restrictions for p in course.packages)


def test_cornell_enrollment_conditions_are_advisory_for_planning():
    raw = record()
    raw["catalogPrereq"] = "INFO 1200."
    group = raw["enrollGroups"][0]
    group["classSections"][1]["addConsent"] = "I"
    group["classSections"].append(section(202, "DIS", day="R"))
    course = catalog._course(raw, "SP27", "2026-12-02")
    restricted = next(package for package in course.packages if package.enrollment_restrictions)
    single_section = course.model_copy(update={"packages": [restricted]})
    snapshot = Snapshot(id="advisory", term="SP27", courses=[single_section], source="Test roster")
    profile = Profile(term="SP27", min_credits=restricted.credit_min, max_credits=restricted.credit_max,
                      credit_choices={course.id: restricted.credit_max})

    result = recommend_detailed(profile, snapshot)
    assert result.schedule.picks[0].package_id == restricted.id
    assert not validate(profile, snapshot, result.schedule.picks)
    assert profile.eligible == profile.eligible_packages == []
    details = course_details(course.model_dump(mode="json"), "", restricted.id)
    assert "Instructor consent required." in details
    assert "INFO 1200." in details
    assert "Check the published enrollment conditions before registering." in details


def test_enrollment_notes_and_consent_are_specific_to_selected_component():
    raw = record()
    group = raw["enrollGroups"][0]
    group["classSections"][0]["notes"] = [{"descrlong": "Please see the help desk for enrollment issues."}]
    restricted = section(202, "DIS", day="R")
    restricted["notes"] = [{"descrlong": "Enrollment limited to: Systems Engineering Distance Learning Students."}]
    restricted["addConsent"] = "I"
    group["classSections"].append(restricted)
    course = catalog._course(raw, "SP27", "2026-12-02")
    assert course.eligibility == "eligible"
    assert [p.enrollment_restrictions for p in course.packages] == [
        [],
        ["Instructor consent required.", "Enrollment limited to: Systems Engineering Distance Learning Students."],
    ]


def test_shared_consent_and_section_specific_notes_are_kept_separate():
    raw = record()
    group = raw["enrollGroups"][0]
    group["classSections"][0]["addConsent"] = "D"
    group["classSections"][1]["notes"] = [{"descrlong": "Application required. See course website."}]
    group["classSections"].append(section(202, "DIS", day="R"))
    course = catalog._course(raw, "SP27", "2026-12-02")
    assert course.eligibility == "unknown"
    assert [e.text for e in course.evidence if e.label == "Published eligibility text"] == [
        "Department consent required."
    ]
    assert [p.enrollment_restrictions for p in course.packages] == [["Application required. See course website."], []]
