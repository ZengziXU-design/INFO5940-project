import pytest
from pydantic import ValidationError
from test_engine import course, ids, snapshot

from coursecompass.domain import Pick, Profile
from coursecompass.optimizer.engine import alternatives, preview_edit, recommend_detailed, validate


def test_range_overrides_degree_for_recommendations_and_alternatives():
    cat = snapshot(course("CS 1110"), course("CS 4999"), course("CS 5000"), course("CS 5999A"))
    profile = Profile(min_credits=4, max_credits=4, degree_level="undergraduate",
                      course_level_min=5000, course_level_max=5999)
    original = recommend_detailed(profile, cat).schedule
    assert ids(original) == ["CS 5000"]
    cards = alternatives(profile, cat, original)
    assert [card["course_id"] for card in cards] == ["CS 5999A", "CS 1110", "CS 4999"]
    # An explicit preference must leave a valid manual replacement available.
    swapped, errors, _ = preview_edit(profile, cat, original, "CS 1110")
    assert not errors and ids(swapped) == ["CS 1110"]
    # A week outside the preference is still valid if nothing inside it can fit.
    soft = profile.model_copy(update={"excluded": ["CS 5000", "CS 5999A"]})
    assert ids(recommend_detailed(soft, cat).schedule) == ["CS 1110"]
    old_profile = Profile.model_validate({"degree_level": "undergraduate", "min_credits": 4, "max_credits": 4})
    assert ids(recommend_detailed(old_profile, cat).schedule) == ["CS 1110"]


def test_required_range_filters_alternatives_and_rechecks_manual_requests():
    cat = snapshot(course("CS 1110"), course("CS 4999"), course("CS 5000"), course("CS 5100"), course("TBA"))
    profile = Profile(min_credits=4, max_credits=4, course_level_min=5000, course_level_mode="only")
    result = recommend_detailed(profile, cat)
    assert ids(result.schedule) == ["CS 5000"]
    assert [card["course_id"] for card in alternatives(profile, cat, result.schedule)] == ["CS 5100"]
    for course_id in ("CS 4999", "TBA"):
        _, errors, _ = preview_edit(profile, cat, result.schedule, course_id)
        invalid = Pick(course_id=course_id, package_id=f"{course_id}-01", credits=4)
        assert errors == validate(profile, cat, [invalid]) == [f"{course_id} is outside the required course-number range."]
    pin = profile.model_copy(update={"pins": ["CS 1110"]})
    result = recommend_detailed(pin, cat)
    assert result.status == "infeasible" and "Pinned course CS 1110" in result.message


def test_required_range_shortfall_diagnostics_stay_within_the_selected_range():
    unverified = course("CS 2110")
    unverified.packages = []
    needs_permission = course("CS 3110")
    needs_permission.eligibility = "unknown"
    cat = snapshot(unverified, needs_permission, course("CS 4410"), course("CS 6600"))
    profile = Profile(min_credits=8, course_level_min=5000, course_level_mode="only")
    result = recommend_detailed(profile, cat)
    assert result.status == "infeasible" and "required course-number range" in result.message
    assert result.diagnostics.max_verified_credits == 4
    assert result.diagnostics.eligible_course_ids == [] and result.diagnostics.missing_section_count == 0
    result = recommend_detailed(profile.model_copy(update={"course_level_min": 9000}), cat)
    assert result.schedule is None and "No courses in this catalog match" in result.message


@pytest.mark.parametrize(("minimum", "maximum", "expected"), [
    (5000, None, [False, True, True, False]),
    (None, 5000, [True, True, False, False]),
    (5000, 5000, [False, True, False, False]),
    (None, None, [True, True, True, True]),
])
def test_open_ends_and_boundaries(minimum, maximum, expected):
    p = Profile(course_level_min=minimum, course_level_max=maximum, course_level_mode="only")
    assert [p.permits_course_level(cid) for cid in ("INFO 4999", "INFO 5000", "INFO 9999", "DEMO 10")] == expected
    assert Profile.model_validate_json(p.model_dump_json()) == p


@pytest.mark.parametrize(("minimum", "maximum"), [(999, None), (None, 10000), (5050, 5049), (5000.5, None)])
def test_invalid_course_level_bounds_rejected(minimum, maximum):
    with pytest.raises(ValidationError):
        Profile(course_level_min=minimum, course_level_max=maximum)
