"""Enumerate feasible CP-SAT assignments and independently validate before publishing."""

from decimal import Decimal
from itertools import combinations, islice, zip_longest
from time import monotonic

from ortools.sat.python import cp_model

from coursecompass.domain import Course, Meeting, Package, Pick, Profile, Schedule, Snapshot
from coursecompass.scoring.ranking import assess, level_penalty, normalized_weights

MAX_PACKAGES = 90
SEARCH_SECONDS = 3.0
NEED_CREDITS = "Enter a minimum or maximum credit target before generating a timetable."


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


def _problem(profile: Profile, course: Course, package: Package) -> tuple[str, str] | None:
    if course.id in profile.excluded or course.eligibility == "ineligible":
        return "blocked", f"{course.id} is excluded or ineligible."
    if course.eligibility != "eligible" and course.id not in profile.eligible:
        return "clarification", f"Confirm prerequisite or repeat eligibility for {course.id}."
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
    elif not profile.accepts_credits(total):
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


def recommend(
    profile: Profile, snapshot: Snapshot, *, seconds: float | None = None
) -> tuple[Schedule | None, str, str]:
    if profile.min_credits is None and profile.max_credits is None:
        return None, "clarification", NEED_CREDITS
    if snapshot.term != profile.term:
        return None, "incomplete", "Choose a catalog snapshot matching the confirmed term."
    try:
        normalized_weights(profile.weights)
    except ValueError as error:
        return None, "clarification", str(error)
    options = []
    unresolved = []
    by_id = {c.id: c for c in snapshot.courses}
    for pin in profile.pins:
        if pin not in by_id:
            status = "infeasible" if snapshot.complete else "incomplete"
            return None, status, f"Pinned course {pin} is absent from this term snapshot."
    by_priority = sorted(snapshot.courses, key=lambda c: (c.id not in profile.pins, level_penalty(profile.degree_level, c.id), c.id))
    for course in by_priority:
        issues = []
        valid = []
        for package in sorted(course.packages, key=lambda p: p.id):
            problem = _problem(profile, course, package)
            if problem:
                issues.append(problem)
            else:
                valid.append((course, package))
        if not course.packages:
            issues.append(("incomplete", f"No complete section data is available for {course.id}."))
        if not valid and course.id in profile.pins:
            reason = next((i for i in issues if i[0] in {"clarification", "incomplete"}), issues[0])
            return (
                None,
                ("infeasible" if reason[0] == "blocked" else reason[0]),
                f"Pinned course {course.id}: {reason[1]}",
            )
        if course.id not in profile.excluded and course.eligibility != "ineligible":
            unresolved.extend(i[1] for i in issues if i[0] in {"clarification", "incomplete"})
        options.extend(valid)
    truncated = len(options) > MAX_PACKAGES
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
        if course_id in profile.pins:
            model.add_exactly_one(group)
        else:
            model.add_at_most_one(group)
    if set(profile.pins) - by_course.keys():
        return None, "search_limit", "The package limit excluded at least one pinned offering."
    for i, (_, a) in enumerate(options):
        for j in range(i):
            if options[i][0].id != options[j][0].id and _clashes(a, options[j][1]):
                model.add(variables[i] + variables[j] <= 1)
    amounts = [v for v in [*credits, profile.min_credits, profile.max_credits] if v is not None]
    places = max(0, *(-v.normalize().as_tuple().exponent for v in amounts))
    if places > 8 or any(abs(v) > 1_000_000 for v in amounts):
        return (
            None,
            "incomplete",
            "The credit precision or range exceeds the supported solver representation.",
        )
    scale = 10**places
    total = sum(int(v * scale) * bit for v, bit in zip(credits, variables))
    model.add(sum(variables) >= 1)
    if profile.min_credits is not None:
        model.add(total >= int(profile.min_credits * scale))
    if profile.max_credits is not None:
        model.add(total <= int(profile.max_credits * scale))

    penalties = {course.id: level_penalty(profile.degree_level, course.id) for course, _ in options}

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
            key = (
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
                    self.scored = result.score is not None or bool(profile.degree_level)

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    budget = max(0.0, SEARCH_SECONDS if seconds is None else seconds)
    deadline = monotonic() + budget
    callback = BestVerified()
    if any(penalties.values()):
        # Seed the bounded enumeration with a feasible week containing the fewest
        # level mismatches. Otherwise early search can visit junior courses only.
        distance = sum(penalties[c.id] * bit for (c, _), bit in zip(options, variables))
        model.minimize(distance)
        solver.parameters.max_time_in_seconds = min(.5, budget / 3)
        if solver.solve(model) in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            selected = [o for o, bit in zip(options, variables) if solver.value(bit)]
            callback.consider(selected)
            model.add(distance <= sum(penalties[c.id] for c, _ in selected))
        model.clear_objective()
    solver.parameters.enumerate_all_solutions = True
    solver.parameters.max_time_in_seconds = max(0.0, deadline - monotonic())
    status = solver.solve(model, callback)
    limited = truncated or status not in (cp_model.OPTIMAL, cp_model.INFEASIBLE)
    if callback.best is not None:
        msg = (
            "Verified timetable."
            if callback.scored
            else "Verified timetable; no supported preference score was available."
        )
        if limited:
            return (
                callback.best,
                "search_limit",
                msg + " Search stopped at its limit; other choices may score higher.",
            )
        if not snapshot.complete or unresolved:
            msg += " Ranking covers verified offerings in the available catalog."
        return callback.best, "feasible", msg
    if limited:
        return None, "search_limit", "Search reached its time or package limit without a verified timetable."
    if unresolved or not snapshot.complete:
        detail = unresolved[0] if unresolved else "The term catalog has partial coverage."
        return None, "incomplete", f"No verified timetable in the available data. {detail}"
    return (
        None,
        "infeasible",
        f"No complete combination satisfies the pins, availability and {profile.credit_range_label()} credits in this catalog.",
    )


def _active_packages(snapshot: Snapshot, schedule: Schedule):
    selected = {(p.course_id, p.package_id) for p in schedule.picks}
    return [(c, p) for c in snapshot.courses for p in c.packages if (c.id, p.id) in selected]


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
    possible = sorted(
        pick.course_id
        for pick in schedule.picks
        if pick.course_id not in profile.pins
        and (not conflicts or pick.course_id in conflicts)
        and profile.accepts_credits(added_credits - pick.credits)
    )
    if not conflicts and profile.accepts_credits(added_credits):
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


def _card_key(card, degree_level=None):
    return (
        ACTION_ORDER[card["action"]],
        level_penalty(degree_level, card["course_id"]),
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
    for course in snapshot.courses:
        if course.id in active_ids or course.id in profile.excluded or course.eligibility == "ineligible":
            continue
        choices = []
        for package in course.packages:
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
            cards.append(min(choices, key=_card_key))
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
    return sorted(cards, key=lambda card: _card_key(card, profile.degree_level))
