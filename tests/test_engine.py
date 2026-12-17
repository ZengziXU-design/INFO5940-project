from datetime import date, timedelta
from decimal import Decimal
from itertools import combinations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from coursecompass.domain import Course, Meeting, Package, Pick, Profile, Snapshot, TimetableSummary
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


def test_shortfall_distinguishes_missing_sections_from_practical_eligibility_checks():
    from coursecompass.optimizer.engine import recommend_detailed

    missing = Course(id="ECE 2100", title="Circuits", packages=[])
    monday = course("ECE 2400", credits="10")
    needs_consent = course("ECE 4000", (1,), credits="2")
    useful = course("ECE 5500", (2,), credits="3")
    useful.title = "Integrated circuit design"
    busy = course("ECE 3100", credits="4")
    future = course("ECE 6200", (3,), credits="6")
    future.packages[0].timing = "tba"
    for restricted in (needs_consent, useful, busy, future):
        restricted.eligibility = "unknown"
    first = course("A", (1,), credits="3")
    overlaps_first = course("B", (1,), credits="4.5")
    separate = course("C", (2,), credits="3")
    catalog = snapshot(missing, monday, first, overlaps_first, separate, needs_consent, useful, busy, future, complete=False)
    profile = Profile(min_credits=9, max_credits=10, blocked=[Meeting(days=[0], start=0, end=1440)])
    result = recommend_detailed(profile, catalog)
    assert result.schedule is None and result.status == "incomplete" and "ECE 2100" not in result.message
    assert result.diagnostics.max_verified_credits == Decimal("7.5")
    assert result.diagnostics.eligible_course_ids == ["ECE 4000", "ECE 5500"]
    assert result.diagnostics.missing_section_count == 2
    assert profile.eligible == [] and profile.min_credits == 9
    solved = recommend_detailed(profile.model_copy(update={"min_credits": Decimal("7.5")}), catalog)
    assert solved.schedule.credits == Decimal("7.5") and solved.diagnostics is None


def test_direction_prioritizes_exact_section_and_reports_a_credit_shortfall():
    from coursecompass.optimizer.engine import recommend_detailed

    specialized = course("ECE 6960", (1,), credits="3", topics=["Statistical Inference"])
    specialized.title = "Special Topics in Electrical and Computer Engineering"
    specialized.packages.append(
        course("chip", (2,), credits="3", topics=["Advanced ASIC Design"]).packages[0]
    )
    open_course = course("ECE 5999", (1,), credits="4")
    open_course.title = "Applied Probability"
    blocked = course("ECE 5744", (3,), credits="4")
    blocked.title = "Introduction to Digital (VLSI) Design"
    blocked.eligibility = "unknown"
    unnamed = course("ECE 6980", (4,), credits="3")
    unnamed.title = "Graduate Topics in Electrical and Computer Engineering"
    plan = snapshot(specialized, open_course, blocked, unnamed, complete=False)
    profile = Profile(min_credits=12, max_credits=15, interests=["芯片设计相关的课程"])

    result = recommend_detailed(profile, plan)
    assert result.schedule is None
    assert result.diagnostics.max_verified_credits == 3
    assert result.diagnostics.direction_course_ids == ["ECE 6960"]
    assert result.diagnostics.eligible_course_ids == ["ECE 5744"]

    result = recommend_detailed(profile, snapshot(open_course, blocked, unnamed, complete=False))
    assert result.schedule is None
    assert result.diagnostics.eligible_course_ids == ["ECE 5744"]

    capped = Profile(max_credits=2, interests=profile.interests)
    over = recommend_detailed(capped, plan)
    assert over.schedule is None
    assert not over.diagnostics.eligible_course_ids
    assert over.diagnostics.draft_schedule is None

    exact = Profile(max_credits=3, interests=profile.interests)
    result = recommend_detailed(exact, plan)
    assert result.schedule.credits == 3
    assert [pick.package_id for pick in result.schedule.picks] == ["chip-01"]
    assert validate(exact, plan, result.schedule.picks) == []
    assert validate(capped, plan, result.schedule.picks)
    assert validate(profile, plan, result.schedule.picks)


@given(first=st.integers(1, 9), second=st.integers(1, 9), limit=st.integers(1, 18))
@settings(max_examples=35)
def test_direction_credit_ceiling_matches_exhaustive_half_credit_choices(first, second, limit):
    a, b, cap = (Decimal(value) / 2 for value in (first, second, limit))
    one = course("ECE 4740", (0,), credits=str(a))
    two = course("ECE 4745", (1,), credits=str(b))
    one.title, two.title = "Digital VLSI Design", "Digital ASIC Design"
    roster = snapshot(one, two)
    profile = Profile(max_credits=cap, interests=["chip design"])
    week, _, _ = recommend(profile, roster)
    possible = {value for value in (a, b, a + b) if value <= cap}
    assert bool(week) == bool(possible)
    if week:
        assert week.credits in possible
        assert not validate(profile, roster, week.picks)
        if a + b <= cap:
            assert week.credits == a + b


def test_direction_credit_ceiling_blocks_oversized_swap_and_add():
    one = course("ECE 4740", (0,), credits="3.5")
    two = course("ECE 4745", (1,), credits="4")
    one.title, two.title = "Digital VLSI Design", "Digital ASIC Design"
    roster = snapshot(one, two)
    profile = Profile(min_credits="3.5", max_credits="3.5", interests=["chip design"])
    week, _, _ = recommend(profile, roster)
    assert ids(week) == [one.id]
    for outgoing in (None, one.id):
        proposed, errors, _ = preview_edit(profile, roster, week, two.id, outgoing_id=outgoing)
        assert proposed is None and errors
    assert ids(week) == [one.id]


def test_oversized_electives_do_not_consume_the_candidate_budget_or_hide_a_pin(monkeypatch):
    monkeypatch.setattr("coursecompass.optimizer.engine.MAX_PACKAGES", 1)
    large = course("ECE 4740", (0,), credits="4")
    small = course("ECE 4745", (1,), credits="3")
    large.title = small.title = "Digital ASIC Design"
    roster = snapshot(large, small)
    profile = Profile(max_credits=3, interests=["chip design"])
    week, status, _ = recommend(profile, roster)
    assert status == "feasible" and ids(week) == [small.id]
    pinned = profile.model_copy(update={"pins": [large.id]})
    assert recommend(pinned, roster)[0] is None


def test_a_topic_does_not_make_a_below_minimum_swap_valid():
    active = course("ECE 4745", (1,), credits="4")
    active.title = "Digital ASIC Design"
    replacement = course("ECE 3000", (1,), credits="3")
    replacement.title = "Introduction to VLSI Design"
    plan = snapshot(active, replacement)
    profile = Profile(min_credits=4, max_credits=6, interests=["chip design"])
    week, _, _ = recommend(profile, plan)
    assert week and ids(week) == [active.id]
    proposed, errors, _ = preview_edit(profile, plan, week, replacement.id, outgoing_id=active.id)
    assert proposed is None and errors


@given(credits=st.integers(1, 6), minimum=st.integers(1, 9))
@settings(max_examples=20)
def test_direction_keeps_minimum_and_summary_round_trips(credits, minimum):
    from coursecompass.optimizer.engine import recommend_detailed, summarize_timetable

    relevant = course("ECE 4745", credits=str(credits))
    relevant.title = "Digital ASIC Design"
    unrelated = course("ECE 5999", (1,), credits="9")
    unrelated.title = "Applied Probability"
    roster = snapshot(relevant, unrelated)
    profile = Profile(min_credits=minimum, interests=["chip design"])

    result = recommend_detailed(profile, roster)
    if credits < minimum:
        assert not result.schedule
        assert result.diagnostics.max_verified_credits == credits
    else:
        assert result.schedule.credits == credits
        assert not validate(profile, roster, result.schedule.picks)
        summary = summarize_timetable(profile, roster, result.schedule, [], set())
        assert [item.course_id for item in summary.selected] == [relevant.id]
        assert TimetableSummary.model_validate_json(summary.model_dump_json()) == summary


def test_shortfall_keeps_upper_bound_and_pins_and_never_claims_a_truncated_bound(monkeypatch):
    from coursecompass.optimizer.engine import recommend_detailed

    catalog = snapshot(course("A", (0,), credits="7"), course("B", (1,), credits="5"))
    goal = Profile(min_credits=8, max_credits=9, pins=["B"])
    assert recommend_detailed(goal, catalog).diagnostics.max_verified_credits == 5
    missing = recommend_detailed(goal.model_copy(update={"pins": ["X"]}), catalog)
    assert "Pinned course X" in missing.message and missing.diagnostics is None
    truncated = goal.model_copy(update={"pins": []})
    assert recommend_detailed(truncated, catalog, seconds=0).diagnostics is None
    monkeypatch.setattr("coursecompass.optimizer.engine.MAX_PACKAGES", 1)
    result = recommend_detailed(truncated, catalog)
    assert result.status == "search_limit" and result.diagnostics is None


def test_no_usable_courses_distinguishes_zero_from_conflicting_required_courses():
    from coursecompass.optimizer.engine import recommend_detailed

    catalog = snapshot(course("A"), course("B"))
    none = recommend_detailed(Profile(min_credits=1, blocked=[Meeting(days=[0], start=0, end=1440)]), catalog)
    assert none.diagnostics.max_verified_credits == 0
    pinned = recommend_detailed(Profile(min_credits=1, pins=["A", "B"]), catalog)
    assert pinned.diagnostics.max_verified_credits is None


def test_mixed_section_eligibility_is_independent_of_common_course_attestation():
    from coursecompass.optimizer.engine import recommend_detailed

    mixed = course("ECE 5999", (1,))
    mixed.eligibility = "unknown"
    first = mixed.packages[0]
    second = first.model_copy(update={"id": "ECE-5999-201"})
    first.enrollment_restrictions = ["Enrollment limited to: graduate students."]
    second.enrollment_restrictions = ["Instructor permission required."]
    mixed.packages.append(second)
    cat = snapshot(mixed)
    goal = Profile(min_credits=4, pins=[mixed.id])
    before = recommend_detailed(goal, cat)
    assert before.status == "clarification" and mixed.id in before.message
    assert before.diagnostics.eligible_course_ids == []
    assert before.diagnostics.eligible_package_ids == {mixed.id: sorted([first.id, second.id])}
    assert not goal.eligible and not goal.eligible_packages
    course_only = goal.model_copy(update={"eligible": [mixed.id]})
    pending = recommend_detailed(course_only, cat)
    assert pending.schedule is None and "section" in pending.message and pending.diagnostics.eligible_package_ids
    assert recommend_detailed(goal.model_copy(update={"eligible_packages": [second.id]}), cat).schedule is None
    both = course_only.model_copy(update={"eligible_packages": [second.id]})
    assert recommend_detailed(both, cat).schedule.picks[0].package_id == second.id
    other_pick = Pick(course_id=mixed.id, package_id=first.id, credits=4)
    assert "section" in validate(both, cat, [other_pick])[0]
    # An explicitly unrestricted sibling section may independently satisfy a course-level attestation.
    mixed.packages.append(first.model_copy(update={"id":"ECE-5999-301", "enrollment_restrictions":[]}))
    checks = recommend_detailed(goal, cat).diagnostics
    assert checks.eligible_course_ids == [mixed.id] and checks.eligible_package_ids == before.diagnostics.eligible_package_ids


def test_published_campus_restriction_survives_attestation_but_does_not_block_other_sections():
    from coursecompass.domain import Evidence
    from coursecompass.optimizer.engine import recommend_detailed

    restricted = course("ECE 5765")
    first = restricted.packages[0]
    first.enrollment_restrictions = ["Enrollment limited to: Cornell Tech students."]
    unknown = Profile(min_credits=4, pins=[restricted.id])
    assert recommend_detailed(unknown, snapshot(restricted)).diagnostics.eligible_package_ids == {restricted.id: [first.id]}
    checked = unknown.model_copy(update={"eligible_packages": [first.id]})
    assert recommend_detailed(checked, snapshot(restricted)).schedule is not None
    ithaca = checked.model_copy(update={"campus": "Ithaca"})
    blocked = recommend_detailed(ithaca, snapshot(restricted))
    assert blocked.schedule is None and blocked.status == "infeasible" and "Cornell Tech" in blocked.message
    no_pin = ithaca.model_copy(update={"pins": []})
    assert recommend_detailed(no_pin, snapshot(restricted)).diagnostics.eligible_package_ids == {}
    second = first.model_copy(update={"id":"ITHACA-LAB", "enrollment_restrictions":[]})
    restricted.packages.append(second)
    assert recommend_detailed(ithaca, snapshot(restricted)).schedule.picks[0].package_id == second.id
    # The shared restriction applies to every section, including if the user changed campuses after approving.
    restricted.eligibility = "unknown"
    restricted.evidence = [Evidence(label="Published eligibility text", source="Cornell",
                                    text="Enrollment limited to: Cornell Tech students.")]
    confirmed = ithaca.model_copy(update={"eligible": [restricted.id]})
    assert recommend_detailed(confirmed, snapshot(restricted)).status == "infeasible"
    restricted.evidence[0].text = "Cornell Tech students may wish to take this class."
    assert recommend_detailed(confirmed, snapshot(restricted)).schedule is not None
