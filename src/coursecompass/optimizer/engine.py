"""Enumerate feasible CP-SAT assignments and independently validate before publishing."""

import re
from decimal import Decimal
from itertools import combinations, islice, zip_longest
from time import monotonic
from typing import NamedTuple

from ortools.sat.python import cp_model

from coursecompass.domain import (
    Course,
    Meeting,
    Package,
    Pick,
    Profile,
    Schedule,
    ScheduleDiagnostics,
    Snapshot,
    SummaryCourse,
    TimetableSummary,
)
from coursecompass.scoring.ranking import (
    assess,
    campus_penalty,
    matched_topics,
    normalized_weights,
    profile_level_penalty,
    topic_fit,
    topic_strengths,
)

MAX_PACKAGES = 90
SEARCH_SECONDS = 3.0
NEED_CREDITS = "Enter a minimum or maximum credit target before generating a timetable."
NO_DIRECTION_MATCH = "No verified sections match your course direction. Review matching courses and their enrollment requirements."


def overlaps(a: Meeting, b: Meeting) -> bool:
    if a.start >= b.end or b.start >= a.end:
        return False
    weekdays = set(a.days).intersection(b.days)
    if not weekdays:
        return False
    first = max((d for d in (a.start_date, b.start_date) if d), default=None)
    last = min((d for d in (a.end_date, b.end_date) if d), default=None)
    if first is None or last is None:
        return True
    return any((last - first).days >= (day - first.weekday()) % 7 for day in weekdays)


def _credit(profile: Profile, course: Course, package: Package) -> Decimal | None:
    low, high = package.credit_min, package.credit_max
    if low == high:
        return low
    chosen = profile.credit_choices.get(course.id)
    if chosen is None or not (low <= chosen <= high):
        return None
    step = package.credit_step
    if step is None and chosen not in (low, high):
        # The published endpoints establish those two choices. Intermediate
        # values need a documented increment before they can be verified.
        return None
    if step is not None and (step <= 0 or (chosen - low) % step != 0):
        return None
    return chosen


def _meeting_valid(meeting: Meeting) -> bool:
    return (
        bool(meeting.days)
        and all(0 <= d < 7 for d in meeting.days)
        and 0 <= meeting.start < meeting.end <= 1440
        and (not meeting.start_date or not meeting.end_date or meeting.start_date <= meeting.end_date)
    )


# Only a positive, exclusive enrollment rule can contradict the recorded campus.
# A location in the title, an instructor address or a recommendation is insufficient.
_CAMPUS_RULE = re.compile(
    r"(?:^|[.;\n]\s*)enrollment (?:is )?(?:limited|restricted) to\s*:?\s*"
    r"(Cornell Tech|Ithaca)(?: campus)? students(?: only)?(?=[.;\n]|$)",
    re.IGNORECASE,
)


def _incompatible_campus(profile: Profile, course: Course, package: Package) -> str | None:
    campus = (profile.campus or "").strip().casefold().removesuffix(" campus")
    if campus not in {"ithaca", "cornell tech"}:
        return None
    restrictions = [e.text for e in course.evidence if e.label == "Published eligibility text"]
    for note in [*restrictions, *package.enrollment_restrictions]:
        for match in _CAMPUS_RULE.finditer(note):
            required = match[1].casefold()
            if required != campus:
                return "Cornell Tech" if required == "cornell tech" else "Ithaca"
    return None


def _problem(profile: Profile, course: Course, package: Package) -> tuple[str, str] | None:
    if not profile.permits_course_level(course.id):
        return "blocked", f"{course.id} is outside the required course-number range."
    if course.id in profile.excluded or course.eligibility == "ineligible":
        return "blocked", f"{course.id} is excluded or ineligible."
    other_campus = _incompatible_campus(profile, course, package)
    if other_campus:
        return "blocked", f"Section {package.id} requires students at {other_campus}."
    if not course.enrollment_advisory:
        if course.eligibility != "eligible" and course.id not in profile.eligible:
            return "clarification", f"Confirm prerequisite or repeat eligibility for {course.id}."
        if package.enrollment_restrictions and package.id not in profile.eligible_packages:
            return "clarification", f"Confirm the published enrollment restrictions for section {package.id}."
    if not package.complete:
        return "incomplete", f"{course.id} has an unverified required section pairing."
    known_async = package.timing == "async" and not package.meetings
    timed = (
        package.timing == "scheduled"
        and package.meetings
        and all(_meeting_valid(m) for m in package.meetings)
    )
    if not (known_async or timed):
        return "incomplete", f"A required meeting time for {course.id} is TBA or incomplete."
    if _credit(profile, course, package) is None:
        if package.credit_step is None and course.id in profile.credit_choices:
            return (
                "clarification",
                f"Only the credit endpoints {package.credit_min} and {package.credit_max} are verified for {course.id}. Confirm an allowed increment to use an intermediate amount.",
            )
        return (
            "clarification",
            f"Select permitted credits for {course.id} ({package.credit_min}–{package.credit_max}).",
        )
    if any(overlaps(a, b) for a, b in combinations(package.meetings, 2)):
        return "blocked", f"Required meetings overlap within {course.id}."
    if any(overlaps(a, b) for a in package.meetings for b in profile.blocked):
        return "blocked", f"{course.id} meets during your unavailable time."
    return None


def _clashes(a: Package, b: Package) -> bool:
    return any(overlaps(x, y) for x in a.meetings for y in b.meetings)


def validate(profile: Profile, snapshot: Snapshot, picks: list[Pick]) -> list[str]:
    errors = []
    courses = {c.id: c for c in snapshot.courses}
    seen: set[str] = set()
    resolved: list[tuple[str, Package]] = []
    total = Decimal(0)
    if profile.term != snapshot.term:
        errors.append("The catalog and profile refer to different terms.")
    for pick in picks:
        if pick.course_id in seen:
            errors.append(f"{pick.course_id} occurs more than once.")
        seen.add(pick.course_id)
        course = courses.get(pick.course_id)
        package = next((p for p in course.packages if p.id == pick.package_id), None) if course else None
        if course is None or package is None:
            errors.append(f"{pick.course_id} or section {pick.package_id} is absent from this snapshot.")
            continue
        reason = _problem(profile, course, package)
        if reason:
            errors.append(reason[1])
        if _credit(profile, course, package) != pick.credits:
            errors.append(f"The selected credits for {course.id} do not match the confirmed value.")
        total += pick.credits
        for other_id, other in resolved:
            if _clashes(package, other):
                errors.append(f"{course.id} overlaps {other_id}.")
        resolved.append((course.id, package))
    for pin in sorted(set(profile.pins) - seen):
        errors.append(f"Pinned course {pin} must remain in the timetable.")
    if profile.min_credits is None and profile.max_credits is None:
        errors.append(NEED_CREDITS)
    elif not picks:
        errors.append("Select at least one course for the timetable.")
    elif (profile.min_credits is not None and total < profile.min_credits
          or not profile.direction_topics and not profile.accepts_credits(total)):
        errors.append(
            f"{total} credits fall outside the confirmed {profile.credit_range_label()} range."
        )
    return errors


def _schedule(picks: list[Pick]) -> Schedule:
    return Schedule(
        picks=sorted(picks, key=lambda p: (p.course_id, p.package_id)),
        credits=sum((p.credits for p in picks), Decimal(0)),
    )


def _pick(profile: Profile, course: Course, package: Package) -> Pick:
    return Pick(course_id=course.id, package_id=package.id, credits=_credit(profile, course, package))


class Recommendation(NamedTuple):
    schedule: Schedule | None
    status: str
    message: str
    diagnostics: ScheduleDiagnostics | None = None


def _diagnostics(profile: Profile, courses: list[Course], *, direction_only: bool = False) -> ScheduleDiagnostics:
    # Assess each section independently with its potential confirmations enabled.
    # Other limits, including a known campus mismatch, still apply. No student
    # attestation or change to their timetable is made during this check.
    candidates = []
    missing = 0
    targets = profile.direction_topics
    for course in courses:
        if course.id in profile.excluded or course.eligibility == "ineligible":
            continue
        needs_course = (not course.enrollment_advisory and course.eligibility == "unknown"
                        and course.id not in profile.eligible)
        unchecked_sections = {
            p.id for p in course.packages
            if not course.enrollment_advisory and p.enrollment_restrictions and p.id not in profile.eligible_packages
        }
        hypothetical = profile.model_copy(update={
            "eligible": [*profile.eligible, course.id],
            "eligible_packages": [*profile.eligible_packages, *unchecked_sections],
        })
        packages = [
            package for package in course.packages
            if not direction_only or topic_fit(course, targets, package)
        ]
        if direction_only and not packages:
            continue
        problems = [_problem(hypothetical, course, package) for package in packages]
        if all(problem is not None and problem[0] == "incomplete" for problem in problems):
            missing += 1
        usable_sections = {
            package.id for package, problem in zip(packages, problems)
            if not problem and (direction_only or profile.max_credits is None
                                or _credit(hypothetical, course, package) <= profile.max_credits)
        }
        can_confirm_course = needs_course and bool(usable_sections - unchecked_sections)
        can_confirm_sections = sorted(usable_sections & unchecked_sections)
        if can_confirm_course or can_confirm_sections:
            fit = max((topic_fit(course, targets, package) or 0 for package in packages), default=0)
            candidates.append((-fit, profile_level_penalty(profile, course.id), course.id,
                               can_confirm_course, can_confirm_sections))
    ordered = sorted(candidates)
    return ScheduleDiagnostics(
        eligible_course_ids=[cid for _, _, cid, course_only, _ in ordered if course_only],
        eligible_package_ids={cid: sections for _, _, cid, _, sections in ordered if sections},
        missing_section_count=missing,
    )


def recommend_detailed(
    profile: Profile, snapshot: Snapshot, *, seconds: float | None = None, draft: Schedule | None = None,
) -> Recommendation:
    if profile.min_credits is None and profile.max_credits is None:
        return Recommendation(None, "clarification", NEED_CREDITS)
    if snapshot.term != profile.term:
        return Recommendation(None, "incomplete", "Choose a catalog snapshot matching the confirmed term.")
    try:
        normalized_weights(profile.weights)
    except ValueError as error:
        return Recommendation(None, "clarification", str(error))
    targets = profile.direction_topics
    fixed_sections = {pick.course_id: pick.package_id for pick in draft.picks} if draft else {}
    pinned_ids = set(profile.pins) | fixed_sections.keys()
    options = []
    fits = {}
    matches = {}
    supplementary = {}
    direction_blockers = {}
    unresolved = False
    by_id = {c.id: c for c in snapshot.courses}
    for pin in sorted(pinned_ids):
        if pin not in by_id:
            status = "infeasible" if snapshot.complete else "incomplete"
            return Recommendation(None, status, f"Pinned course {pin} is absent from this term snapshot.")
        if not profile.permits_course_level(pin):
            return Recommendation(None, "infeasible", f"Pinned course {pin}: {pin} is outside the required course-number range.")
    courses = [course for course in snapshot.courses if profile.permits_course_level(course.id)]
    if snapshot.courses and not courses:
        status = "infeasible" if snapshot.complete else "incomplete"
        return Recommendation(None, status, "No courses in this catalog match the required course-number range.")
    for course in courses:
        pinned = course.id in pinned_ids
        issues = []
        valid = []
        for package in sorted(course.packages, key=lambda p: p.id):
            if course.id in fixed_sections and package.id != fixed_sections[course.id]:
                continue
            key = (course.id, package.id)
            core = topic_strengths(course, targets, package)
            extra = matched_topics(course, profile.optional_topics, package)
            if not pinned and (not draft and targets and not (core or extra)
                               or course.has_generic_topic_title and not package.topics):
                continue
            problem = _problem(profile, course, package)
            if problem:
                issues.append(problem)
            else:
                valid.append((course, package))
                fits[key] = sum(max(0, score - 1) for score in core.values())
                matches[key] = core
                supplementary[key] = extra
        if not course.packages:
            issues.append(("incomplete", f"No complete section data is available for {course.id}."))
        if targets and not valid and issues and any(topic_fit(course, targets, p) for p in course.packages):
            direction_blockers[course.id] = issues[0][1]
        if not valid and pinned:
            if not issues:
                issues.append(("incomplete", f"No complete section data is available for {course.id}."))
            reason = next((i for i in issues if i[0] in {"clarification", "incomplete"}), issues[0])
            diagnostics = _diagnostics(profile, [course]) if reason[0] == "clarification" else None
            actionable = diagnostics and (diagnostics.eligible_course_ids or diagnostics.eligible_package_ids)
            return Recommendation(
                None,
                ("infeasible" if reason[0] == "blocked" else reason[0]),
                f"Pinned course {course.id}: {reason[1]}",
                diagnostics if actionable else None,
            )
        if course.id not in profile.excluded and course.eligibility != "ineligible":
            unresolved = unresolved or any(issue[0] in {"clarification", "incomplete"} for issue in issues)
        options.extend(valid)
    truncated = len(options) > MAX_PACKAGES
    options.sort(key=lambda option: (
        option[0].id not in pinned_ids,
        not matches[option[0].id, option[1].id],
        -fits[option[0].id, option[1].id],
        campus_penalty(profile.preferred_campus, option[1]),
        profile_level_penalty(profile, option[0].id),
        option[0].id,
        option[1].id,
    ))
    if truncated:
        # Give distinct courses a chance before spending the budget on their
        # second or third lecture/lab combinations. Pinned courses come first.
        grouped = {}
        for course, package in options:
            grouped.setdefault(course.id, []).append((course, package))
        rounds = zip_longest(*grouped.values())
        options = list(islice((item for batch in rounds for item in batch if item), MAX_PACKAGES))
    model = cp_model.CpModel()
    variables = [model.new_bool_var(f"p{i}") for i in range(len(options))]
    by_course: dict[str, list] = {}
    credits = []
    for i, (course, package) in enumerate(options):
        by_course.setdefault(course.id, []).append(variables[i])
        credits.append(_credit(profile, course, package))
    for course_id, group in by_course.items():
        if course_id in pinned_ids:
            model.add_exactly_one(group)
        else:
            model.add_at_most_one(group)
    if pinned_ids - by_course.keys():
        return Recommendation(None, "search_limit", "The package limit excluded at least one pinned offering.")
    for i, (_, a) in enumerate(options):
        for j in range(i):
            if options[i][0].id != options[j][0].id and _clashes(a, options[j][1]):
                model.add(variables[i] + variables[j] <= 1)
    amounts = [v for v in [*credits, profile.min_credits, profile.max_credits] if v is not None]
    places = max(0, *(-v.normalize().as_tuple().exponent for v in amounts))
    if places > 8 or any(abs(v) > 1_000_000 for v in amounts):
        return Recommendation(
            None,
            "incomplete",
            "The credit precision or range exceeds the supported solver representation.",
        )
    scale = 10**places
    total = sum(int(v * scale) * bit for v, bit in zip(credits, variables))
    model.add(sum(variables) >= 1)
    for topic in dict.fromkeys(profile.optional_topics):
        elective = [bit for (course, package), bit in zip(options, variables)
                    if course.id not in profile.pins and not matches[course.id, package.id]
                    and topic in supplementary[course.id, package.id]]
        model.add_at_most_one(elective)
    if profile.min_credits is not None:
        # The diagnostic solve can relax only the required minimum.
        require_minimum = model.new_bool_var("require_minimum")
        model.add(total >= int(profile.min_credits * scale)).only_enforce_if(require_minimum)
        model.add_assumption(require_minimum)
    if targets:
        # Among direction-matching timetables, prefer the requested upper target.
        upper_bound = sum(int(v * scale) for v in credits)
        low = int(profile.min_credits * scale) if profile.min_credits is not None else 0
        high = int(profile.max_credits * scale) if profile.max_credits is not None else upper_bound
        credit_gap = model.new_int_var(0, max(low, upper_bound), "credit_target_gap")
        model.add_max_equality(credit_gap, [low - total, total - high, 0])
    if (not targets or draft) and profile.max_credits is not None:
        model.add(total <= int(profile.max_credits * scale))

    penalties = {course.id: profile_level_penalty(profile, course.id) for course, _ in options}
    covered = []
    for i, topic in enumerate(targets):
        covering = [bit for (c, p), bit in zip(options, variables) if topic in matches[c.id, p.id]]
        if covering:
            hit = model.new_bool_var(f"topic_{i}")
            model.add_max_equality(hit, covering)
            covered.append(hit)
    quality = [fits[c.id, p.id] for c, p in options]
    priority = (sum(quality) + 1) * sum(covered) + sum(fit * bit for fit, bit in zip(quality, variables))

    class BestVerified(cp_model.CpSolverSolutionCallback):
        def __init__(self):
            super().__init__()
            self.best = None
            self.key = None
            self.count = 0
            self.scored = False

        def on_solution_callback(self):
            selected = [o for o, v in zip(options, variables) if self.value(v)]
            self.consider(selected)

        def consider(self, selected):
            result = assess(profile, selected)
            amount = sum((_credit(profile, course, package) for course, package in selected), Decimal(0))
            key = (
                amount if draft else 0,
                _credit_distance(profile, amount) if targets else 0,
                -len({topic for c, p in selected for topic in matches[c.id, p.id]}),
                -sum(fits[c.id, p.id] for c, p in selected),
                sum(campus_penalty(profile.preferred_campus, p) for _, p in selected),
                sum(not fits[c.id, p.id] and not supplementary[c.id, p.id] for c, p in selected),
                -len({topic for c, p in selected for topic in supplementary[c.id, p.id]}),
                sum(penalties[c.id] for c, _ in selected),
                -(result.score if result.score is not None else -1),
                -result.coverage,
                tuple(sorted((c.id, p.id) for c, p in selected)),
            )
            self.count += 1
            if self.key is None or key < self.key:
                picks = [_pick(profile, c, p) for c, p in selected]
                if not validate(profile, snapshot, picks):
                    self.best, self.key = _schedule(picks), key
                    self.scored = (result.score is not None or bool(profile.degree_level)
                                   or (profile.has_course_level_range and profile.course_level_mode == "prefer"))

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    budget = max(0.0, SEARCH_SECONDS if seconds is None else seconds)
    deadline = monotonic() + budget
    callback = BestVerified()
    if draft or targets or any(penalties.values()):
        # Seed the bounded enumeration with a feasible week containing the fewest
        # level mismatches. Otherwise early search can visit junior courses only.
        distance = total if draft else (
            credit_gap if targets else sum(penalties[c.id] * bit for (c, _), bit in zip(options, variables))
        )
        model.minimize(distance)
        solver.parameters.max_time_in_seconds = min(.5, budget / 3)
        if solver.solve(model) in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            selected = [o for o, bit in zip(options, variables) if solver.value(bit)]
            callback.consider(selected)
            model.add(distance <= solver.value(distance))
        model.clear_objective()
    if covered:
        model.maximize(priority)
        solver.parameters.max_time_in_seconds = min(budget / 3, max(0.0, deadline - monotonic()))
        if solver.solve(model) in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            selected = [o for o, bit in zip(options, variables) if solver.value(bit)]
            callback.consider(selected)
            model.add(priority >= solver.value(priority))
        model.clear_objective()
    solver.parameters.enumerate_all_solutions = True
    solver.parameters.max_time_in_seconds = max(0.0, deadline - monotonic())
    status = solver.solve(model, callback)
    limited = truncated or status not in (cp_model.OPTIMAL, cp_model.INFEASIBLE)
    if callback.best is not None:
        diagnostics = None
        if targets and _credit_distance(profile, callback.best.credits):
            candidates = _diagnostics(profile, courses, direction_only=True)
            if candidates.eligible_course_ids or candidates.eligible_package_ids:
                diagnostics = candidates
        msg = (
            "Verified timetable."
            if callback.scored
            else "Verified timetable; no supported preference score was available."
        )
        if limited:
            return Recommendation(
                callback.best,
                "search_limit",
                msg + " Search stopped at its limit; other choices may score higher.",
                diagnostics,
            )
        if not snapshot.complete or unresolved:
            msg += " Ranking covers verified offerings in the available catalog."
        return Recommendation(callback.best, "feasible", msg, diagnostics)
    if limited:
        return Recommendation(None, "search_limit", "Search reached its time or package limit without a verified timetable.")
    maximum = None
    draft_schedule = None
    if profile.min_credits is not None:
        model.clear_assumptions()
        model.add(require_minimum == 0)
        model.maximize(total)
        solver.parameters.enumerate_all_solutions = False
        solver.parameters.max_time_in_seconds = max(0.0, deadline - monotonic())
        relaxed_status = solver.solve(model)
        if relaxed_status == cp_model.OPTIMAL:
            picks = [_pick(profile, c, p) for (c, p), bit in zip(options, variables) if solver.value(bit)]
            relaxed = profile.model_copy(update={"min_credits": Decimal(0)})
            if not validate(relaxed, snapshot, picks):
                draft_schedule = _schedule(picks)
                maximum = draft_schedule.credits
        elif relaxed_status == cp_model.INFEASIBLE and not profile.pins:
            # No nonempty schedule fits the other constraints, even at a zero minimum.
            maximum = Decimal(0)

    diagnostics = _diagnostics(profile, courses, direction_only=bool(targets))
    if targets:
        diagnostics.direction_course_ids = list(dict.fromkeys(
            course.id for course, package in options
            if fits[course.id, package.id] or supplementary[course.id, package.id]
        ))[:MAX_PACKAGES]
        diagnostics.direction_blockers = dict(list(direction_blockers.items())[:3])
    if maximum is not None and maximum < profile.min_credits:
        diagnostics.max_verified_credits = maximum
        diagnostics.draft_schedule = draft_schedule
    return Recommendation(
        None,
        "incomplete" if unresolved or not snapshot.complete else "infeasible",
        ("No timetable meets the minimum credits within your course direction." if targets and options
         else NO_DIRECTION_MATCH if targets
         else "No timetable meets the confirmed requirements within the required course-number range."
         if profile.course_level_mode == "only" and profile.has_course_level_range
         else "No timetable meets the confirmed requirements using the currently verified sections."),
        diagnostics,
    )


def recommend(
    profile: Profile, snapshot: Snapshot, *, seconds: float | None = None
) -> tuple[Schedule | None, str, str]:
    """Return the schedule, status and message used by existing Python callers."""
    return recommend_detailed(profile, snapshot, seconds=seconds)[:3]


def _active_packages(snapshot: Snapshot, schedule: Schedule):
    selected = {(p.course_id, p.package_id) for p in schedule.picks}
    return [(c, p) for c in snapshot.courses for p in c.packages if (c.id, p.id) in selected]


def _credit_distance(profile: Profile, amount: Decimal) -> Decimal:
    low = profile.min_credits if profile.min_credits is not None else amount
    high = profile.max_credits if profile.max_credits is not None else amount
    return max(low - amount, amount - high, Decimal(0))


def _edit_options(profile, course, package, schedule, current_packages):
    """Classify a package against the verified week before ranking its card."""
    conflicts = sorted(c.id for c, active in current_packages if _clashes(package, active))
    problem = _problem(profile, course, package)
    if problem:
        return "blocked", [], conflicts, problem[1]
    if len(conflicts) > 1:
        return (
            "blocked",
            [],
            conflicts,
            (f"{course.id} overlaps multiple courses: {', '.join(conflicts)}. One swap cannot resolve them."),
        )
    if conflicts and conflicts[0] in profile.pins:
        return "blocked", [], conflicts, f"{course.id} overlaps pinned course {conflicts[0]}."

    added_credits = schedule.credits + _credit(profile, course, package)
    current_gap = _credit_distance(profile, schedule.credits) if profile.direction_topics else None

    def permits_edit_total(amount):
        if profile.min_credits is not None and amount < profile.min_credits:
            return False
        if current_gap is not None:
            return _credit_distance(profile, amount) <= current_gap
        return profile.accepts_credits(amount)

    possible = sorted(
        pick.course_id
        for pick in schedule.picks
        if pick.course_id not in profile.pins
        and (not conflicts or pick.course_id in conflicts)
        and permits_edit_total(added_credits - pick.credits)
    )
    if not conflicts and permits_edit_total(added_credits):
        return "add", possible, conflicts, "Fits the confirmed times and credit range."
    if len(possible) == 1:
        return "swap", possible, conflicts, f"Preview replacing {possible[0]}."
    if possible:
        return "choose", possible, conflicts, "Choose one course to replace: " + ", ".join(possible) + "."
    reason = (
        f"Adding {course.id} would give {added_credits} credits. "
        f"No permitted one-course replacement keeps the total within "
        f"{profile.credit_range_label()} credits."
    )
    return "blocked", [], conflicts, reason


def preview_edit(
    profile: Profile,
    snapshot: Snapshot,
    schedule: Schedule,
    course_id: str,
    package_id: str | None = None,
    outgoing_id: str | None = None,
) -> tuple[Schedule | None, list[str], str | None]:
    course = next((c for c in snapshot.courses if c.id == course_id), None)
    active_ids = {p.course_id for p in schedule.picks}
    if not course or course_id in active_ids:
        return None, ["Choose an available individual course outside the active timetable."], None
    if not profile.permits_course_level(course_id):
        return None, [f"{course_id} is outside the required course-number range."], outgoing_id
    if outgoing_id in profile.pins:
        return None, [f"Pinned course {outgoing_id} cannot be replaced."], outgoing_id
    if outgoing_id and outgoing_id not in active_ids:
        return None, [f"{outgoing_id} is absent from the active timetable."], outgoing_id
    packages = sorted(
        (p for p in course.packages if not package_id or p.id == package_id), key=lambda p: p.id
    )
    current = _active_packages(snapshot, schedule)
    swaps = {}
    reasons = []
    for package in packages:
        action, removals, _, reason = _edit_options(profile, course, package, schedule, current)
        if action == "blocked":
            reasons.append(reason)
            continue
        incoming = _pick(profile, course, package)
        if outgoing_id is None and action == "add":
            picks = [*schedule.picks, incoming]
            errors = validate(profile, snapshot, picks)
            if not errors:
                return _schedule(picks), [], None
            reasons.extend(errors)
        if outgoing_id:
            if outgoing_id not in removals:
                reasons.append(f"Removing {outgoing_id} does not produce a valid plan for {course.id}.")
                continue
            removals = [outgoing_id]
        for remove in removals:
            if remove in swaps:
                continue
            picks = [p for p in schedule.picks if p.course_id != remove] + [incoming]
            errors = validate(profile, snapshot, picks)
            if errors:
                reasons.extend(errors)
            else:
                swaps[remove] = _schedule(picks)
    if len(swaps) == 1:
        remove, result = next(iter(swaps.items()))
        return result, [], remove
    if swaps:
        return None, ["Choose one course to replace: " + ", ".join(sorted(swaps)) + "."], None
    return None, list(dict.fromkeys(reasons)) or ["No supported package can be previewed."], outgoing_id


# The first two actions can open a concrete, valid preview in one step.
ACTION_ORDER = {"add": 0, "swap": 0, "choose": 1, "blocked": 2}


def _card_key(card, penalty=0, fit=0):
    return (
        ACTION_ORDER[card["action"]],
        -fit,
        penalty,
        -(card["score"] if card["score"] is not None else -1),
        -card["coverage"],
        card["course_id"],
        card["action"] != "add",
        card["package_id"] or "",
    )


def alternatives(profile: Profile, snapshot: Snapshot, schedule: Schedule) -> list[dict]:
    current = _active_packages(snapshot, schedule)
    active_ids = {p.course_id for p in schedule.picks}
    cards = []
    fits = {}
    for course in snapshot.courses:
        if (course.id in active_ids or course.id in profile.excluded or course.eligibility == "ineligible"
                or not profile.permits_course_level(course.id)):
            continue
        choices = []
        for package in course.packages:
            fits[course.id, package.id] = topic_fit(course, profile.direction_topics, package) or 0
            action, options, conflicts, reason = _edit_options(profile, course, package, schedule, current)
            rank = assess(profile, [(course, package)])
            choices.append(
                {
                    "course_id": course.id,
                    "package_id": package.id,
                    "action": action,
                    "replacement_options": options if action in {"swap", "choose"} else [],
                    "conflicts": conflicts,
                    "reason": reason,
                    "score": rank.score,
                    "coverage": rank.coverage,
                    "dimensions": rank.dimensions,
                }
            )
        if choices:
            cards.append(min(choices, key=lambda card: _card_key(card, fit=fits[course.id, card["package_id"]])))
        else:
            cards.append(
                {
                    "course_id": course.id,
                    "package_id": None,
                    "action": "blocked",
                    "replacement_options": [],
                    "conflicts": [],
                    "reason": "Section data is unavailable.",
                    "score": None,
                    "coverage": 0,
                    "dimensions": {},
                }
            )
    return sorted(cards, key=lambda card: _card_key(
        card, profile_level_penalty(profile, card["course_id"]),
        fits.get((card["course_id"], card["package_id"]), 0),
    ))


def summarize_timetable(
    profile: Profile, snapshot: Snapshot, schedule: Schedule, cards: list[dict], manual_courses: set[str],
) -> TimetableSummary:
    targets = profile.direction_topics
    optional = profile.optional_topics
    selected = []
    campus_unknown, campus_mismatch = [], []
    selected_titles = set()
    for course, package in _active_packages(snapshot, schedule):
        strengths = topic_strengths(course, targets, package)
        selected_titles.add(tuple(package.topics) or (course.title.casefold().strip(),))
        selected.append(SummaryCourse(
            course_id=course.id, package_id=package.id,
            topics=[topic for topic, strength in strengths.items() if strength > 1],
            supporting_topics=[topic for topic, strength in strengths.items() if strength == 1],
            optional_topics=matched_topics(course, optional, package),
            pinned=course.id in profile.pins, manual=course.id in manual_courses,
        ))
        penalty = campus_penalty(profile.preferred_campus, package)
        if penalty == 1:
            campus_unknown.append(course.id)
        elif penalty == 2:
            campus_mismatch.append(course.id)

    highlights = []
    by_id = {course.id: course for course in snapshot.courses}
    selected_ids = {course.course_id for course in selected}
    for card in cards:
        course = by_id.get(card["course_id"])
        if not course or course.id in selected_ids:
            continue
        package = next((package for package in course.packages if package.id == card["package_id"]), None)
        if not package:
            continue
        signature = tuple(package.topics) or (course.title.casefold().strip(),)
        if signature in selected_titles:
            continue
        strengths = topic_strengths(course, targets, package)
        core = list(strengths)
        extra = matched_topics(course, optional, package)
        if not (core or extra or not (targets or optional) and card["action"] != "blocked"):
            continue
        highlights.append((sum(strengths.values()), len(extra), signature, SummaryCourse(
            course_id=course.id, package_id=package.id, optional_topics=extra,
            topics=[topic for topic, strength in strengths.items() if strength > 1],
            supporting_topics=[topic for topic, strength in strengths.items() if strength == 1],
            reason=card["reason"],
        )))
    highlights.sort(key=lambda item: (-item[0], -item[1]))
    unique = {}
    for _, _, signature, item in highlights:
        unique.setdefault(signature, item)
    return TimetableSummary(
        selected=selected,
        highlights=list(islice(unique.values(), 3)),
        uncovered_topics=[topic for topic in targets
                          if not any(topic in item.topics or topic in item.supporting_topics for item in selected)],
        uncovered_optional_topics=[topic for topic in optional if not any(topic in item.optional_topics for item in selected)],
        campus_unknown=campus_unknown,
        campus_mismatch=campus_mismatch,
    )
