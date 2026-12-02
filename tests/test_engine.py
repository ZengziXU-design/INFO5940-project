from datetime import date, timedelta
from decimal import Decimal
from itertools import combinations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from coursecompass.domain import Course, Meeting, Package, Pick, Profile, Snapshot
from coursecompass.optimizer.engine import alternatives, overlaps, preview_edit, recommend, validate
from coursecompass.scoring.ranking import assess, normalized_weights


def course(name, days=(0,), start=540, end=590, credits="4", **options):
    package = Package(
        id=f"{name}-01",
        meetings=[Meeting(days=list(days), start=start, end=end)],
        credit_min=Decimal(credits),
        credit_max=Decimal(credits),
        **options,
    )
    return Course(id=name, title=name, packages=[package])


def snapshot(*courses, complete=True):
    return Snapshot(
        id="fixture-v1", term="DEMO", source="synthetic", courses=list(courses), complete=complete
    )


def example():
    return snapshot(
        course("101", (0, 2)),
        course("210", (1, 3), 660, 710),
        course("240", (0, 2), 840, 890),
        course("315", (1, 3), 660, 710),
    )


def ids(schedule):
    return [p.course_id for p in schedule.picks]


def test_initial_swap_and_unchanged_preview():
    catalog = example()
    profile = Profile(min_credits=12, max_credits=15, pins=["101"], blocked=[Meeting(days=[4], start=0, end=1440)])
    original, status, _ = recommend(profile, catalog)
    assert status == "feasible" and ids(original) == ["101", "210", "240"]
    candidates = alternatives(profile, catalog, original)
    assert [(x["course_id"], x["conflicts"]) for x in candidates] == [("315", ["210"])]
    revised, errors, removed = preview_edit(profile, catalog, original, "315")
    assert errors == [] and removed == "210" and ids(revised) == ["101", "240", "315"]
    assert revised.credits == original.credits == 12 and "210" in ids(original)
    assert validate(profile, catalog, revised.picks) == []
    result, errors, _ = preview_edit(profile, catalog, original, "315", outgoing_id="101")
    assert result is None and "Pinned" in errors[0]


def test_multiple_conflicts_and_credit_only_choice():
    catalog = example()
    p = Profile(min_credits=12, max_credits=15, pins=["101"])
    original, _, _ = recommend(p, catalog)
    c = course("390", (0,), 540, 890)
    catalog.courses.append(c)
    assert "multiple courses" in preview_edit(p, catalog, original, "390")[1][0]
    c.packages[0].meetings = [Meeting(days=[4], start=660, end=710)]
    assert "Choose one" in preview_edit(p, catalog, original, "390")[1][0]
    assert preview_edit(p, catalog, original, "390", outgoing_id="210")[0].credits == 12


def test_card_prefers_actionable_section_and_groups_subjects_by_feasibility():
    cat = example()
    p = Profile(min_credits=12, max_credits=15, pins=["101"])
    active, _, _ = recommend(p, cat)
    blocked = course("001", (0, 2))
    # This is the highest scoring course but collides with the pinned 101.
    p.interests = ["001"]
    candidate = course("320", (0, 2))
    candidate.packages.append(course("320-B", (1, 3), 660, 710).packages[0])
    choice = course("340", (4,))
    cat.courses.extend([blocked, candidate, choice])
    cards = alternatives(p, cat, active)
    by_id = {c["course_id"]: c for c in cards}
    assert [c["action"] for c in cards] == ["swap", "swap", "choose", "blocked"]
    assert by_id["320"]["package_id"] == "320-B-01"
    assert by_id["320"]["replacement_options"] == ["210"]
    assert by_id["340"]["replacement_options"] == ["210", "240"]
    assert "Pinned" in by_id["001"]["reason"] or "pinned" in by_id["001"]["reason"]
    for card in cards:
        args = (p, cat, active, card["course_id"], card["package_id"])
        if card["action"] == "swap":
            proposed, errors, outgoing = preview_edit(*args)
            assert proposed and not errors and [outgoing] == card["replacement_options"]
        elif card["action"] == "choose":
            assert preview_edit(*args)[0] is None
            assert all(preview_edit(*args, outgoing_id=cid)[0] for cid in card["replacement_options"])


def test_package_budget_preserves_distinct_courses(monkeypatch):
    monkeypatch.setattr("coursecompass.optimizer.engine.MAX_PACKAGES", 3)
    first = course("101", (0,))
    first.packages.extend(first.packages[0].model_copy(update={"id": f"101-extra-{i}"}) for i in range(10))
    cat = snapshot(first, course("102", (1,)), course("103", (2,)))
    plan, status, _ = recommend(Profile(pins=["101"], min_credits=12, max_credits=12), cat)
    assert status == "search_limit"
    assert plan and ids(plan) == ["101", "102", "103"]


def test_credit_selection_async_and_incomplete():
    c = course("VAR")
    pkg = c.packages[0]
    pkg.timing, pkg.meetings = "async", []
    pkg.credit_min, pkg.credit_max, pkg.credit_step = Decimal(".5"), Decimal(2), Decimal(".5")
    p = Profile(min_credits="1.5", max_credits="1.5", pins=["VAR"])
    catalog = snapshot(c)
    assert recommend(p, catalog)[1] == "clarification"
    p.credit_choices = {"VAR": Decimal("1.75")}
    assert recommend(p, catalog)[1] == "clarification"
    p.credit_choices = {"VAR": Decimal("1.5")}
    result, _, _ = recommend(p, catalog)
    assert result.credits == Decimal("1.5") and not validate(p, catalog, result.picks)
    assert Pick.model_validate_json(result.picks[0].model_dump_json()) == result.picks[0]
    pkg.credit_step = None
    assert recommend(p, catalog)[1] == "clarification"
    pkg.credit_step = Decimal(".5")
    pkg.timing = "tba"
    assert recommend(p, catalog)[1] == "incomplete"


def test_infeasible_vs_missing_vs_time_limit():
    p = Profile(min_credits=4, max_credits=4, pins=["101"], blocked=[Meeting(days=[0], start=535, end=600)])
    assert recommend(p, example())[1] == "infeasible"
    assert recommend(p, snapshot(complete=False))[1] == "incomplete"
    assert recommend(Profile(min_credits=12), example(), seconds=0)[1] == "search_limit"
    c = course("PREREQ")
    c.eligibility = "unknown"
    assert (
        recommend(Profile(min_credits=4, max_credits=4, pins=["PREREQ"]), snapshot(c))[1] == "clarification"
    )
    assert (
        recommend(Profile(min_credits=4, max_credits=4, pins=["PREREQ"], eligible=["PREREQ"]), snapshot(c))[1]
        == "feasible"
    )


@given(a=st.integers(0, 1438), b=st.integers(0, 1438), d=st.integers(0, 6))
def test_overlap_symmetry_and_adjacency(a, b, d):
    first = Meeting(days=[d], start=a, end=a + 1)
    second = Meeting(days=[d], start=b, end=b + 1)
    assert overlaps(first, second) == overlaps(second, first) == (a == b)
    adjacent = Meeting(days=[d], start=a + 1, end=a + 2)
    assert not overlaps(first, adjacent)


def test_disjoint_calendar_dates_and_common_weekday():
    monday = date(2026, 12, 7)
    a = Meeting(days=[0], start=540, end=590, start_date=monday, end_date=monday)
    b = a.model_copy(update={"start_date": monday + timedelta(days=7), "end_date": None})
    assert not overlaps(a, b)
    early = a.model_copy(update={"end_date": monday + timedelta(days=4)})
    late = b.model_copy(update={"start_date": monday + timedelta(days=2)})
    assert not overlaps(early, late)


@settings(deadline=None, max_examples=16)
@given(days=st.lists(st.integers(0, 4), min_size=1, max_size=5), target=st.integers(1, 4))
def test_small_search_matches_exhaustive_enumeration(days, target):
    courses = [course(str(i), (d,), credits="1") for i, d in enumerate(days)]
    p = Profile(min_credits=target, max_credits=target)
    cat = snapshot(*courses)
    choices = [
        tuple(c.id for c in combo)
        for combo in combinations(courses, target)
        if len({c.packages[0].meetings[0].days[0] for c in combo}) == target
    ]
    plan, status, _ = recommend(p, cat)
    if choices:
        assert tuple(ids(plan)) == min(choices) and not validate(p, cat, plan.picks)
    else:
        assert plan is None and status == "infeasible"


def test_evidence_aware_ranking_and_workload_coverage():
    light, heavy = course("Studio"), course("Lab")
    light.workload_hours, heavy.workload_hours = 4, 15
    profile = Profile(min_credits=4, max_credits=4, weekly_hours=5)
    assert ids(recommend(profile, snapshot(light, heavy))[0]) == ["Studio"]
    heavy.workload_hours = None
    rating = assess(profile, [(light, light.packages[0]), (heavy, heavy.packages[0])])
    assert "workload" not in rating.dimensions and rating.score is None
    with pytest.raises(ValueError):
        normalized_weights({"workload": 0})


@pytest.mark.parametrize(("low", "high", "action"), [(None, 12, "choose"), (12, None, "add")])
def test_manual_course_addition_or_replacement_respects_each_supplied_limit(low, high, action):
    classes = example()
    profile = Profile(min_credits=12, max_credits=12, pins=["101"])
    schedule, _, _ = recommend(profile, classes)
    classes.courses.append(course("400", (4,)))
    profile = Profile(min_credits=low, max_credits=high, pins=["101"])
    card = next(item for item in alternatives(profile, classes, schedule) if item["course_id"] == "400")
    assert card["action"] == action
    outgoing = card["replacement_options"][0] if action == "choose" else None
    changed, errors, _ = preview_edit(profile, classes, schedule, "400", outgoing_id=outgoing)
    assert not errors and not validate(profile, classes, changed.picks)
    assert changed.credits == (12 if high is not None else 16)
