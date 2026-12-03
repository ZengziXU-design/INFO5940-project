"""Preference scoring over supported evidence on a common zero-to-one scale."""

import re
from dataclasses import dataclass
from math import isfinite

from coursecompass.domain import Course, Package, Profile, course_number

DIMENSIONS = ("interest", "relevance", "teaching", "workload", "difficulty", "convenience")


@dataclass
class Assessment:
    score: float | None
    coverage: int
    dimensions: dict[str, float]


def normalized_weights(weights: dict[str, float]) -> dict[str, float]:
    if any(not isfinite(v) or v < 0 for v in weights.values()):
        raise ValueError("Preference weights must be finite and nonnegative.")
    total = sum(weights.get(key, 0) for key in DIMENSIONS)
    if not isfinite(total) or total <= 0:
        raise ValueError("Choose at least one positive preference weight.")
    return {key: weights.get(key, 0) / total for key in DIMENSIONS}


def level_penalty(degree_level: str | None, course_id: str) -> int:
    """Prefer courses at the student's level. Course numbering does not grant permission."""
    if not degree_level:
        return 0
    number = course_number(course_id)
    if number is None:
        return 1
    # Cornell Registrar, University Catalog / General Information / Course Numbering.
    # 5000s also serve some advanced five-year undergraduates. The matching is soft.
    if 1100 <= number < 5000:
        return 0 if degree_level == "undergraduate" else 2
    if 5000 <= number < 8000:
        return 0 if degree_level in {"masters", "doctoral"} else 2
    if 8000 <= number < 10000:
        research_level = "masters" if number < 9000 else "doctoral"
        return 0 if degree_level == research_level else 2
    return 3


def profile_level_penalty(profile: Profile, course_id: str) -> int:
    if profile.has_course_level_range:
        return 0 if profile.matches_course_level(course_id) else 1
    return level_penalty(profile.degree_level, course_id)


# These broad student terms share a meaning across the interface languages.
# More specific requests (for example, analog IC design) retain their qualifiers.
_IC_DESIGN_GOAL = re.compile(
    r"(?:(?:我想|希望|想要|想)?(?:攻读|学习|研究|从事)?\s*(?:ic|芯片|集成电路)\s*设计"
    r"|(?:ic|integrated[- ]circuit|chip) design|diseño de (?:chips|circuitos integrados))",
    re.IGNORECASE,
)
_IC_DESIGN_EVIDENCE = re.compile(
    r"\b(?:(?:ic|chip|integrated circuit|vlsi|asic) design"
    r"|design (?:of|for) (?:integrated circuits|chips|asics))\b"
)


def topic_fit(course: Course, targets: list[str]) -> float | None:
    def words(text):
        return set(re.findall(r"\w+", text.casefold()))

    terms = [(term.strip(), tokens) for term in targets if (tokens := words(term))]
    description = " ".join([course.title, course.description, *course.tags])
    source = words(description)
    if not terms or not source:
        return None
    matches = 0
    for term, tokens in terms:
        if tokens <= source:
            matches += 1
        elif _IC_DESIGN_GOAL.fullmatch(term):
            evidence = re.sub(r"[^\w]+", " ", description.casefold())
            matches += bool(_IC_DESIGN_EVIDENCE.search(evidence))
    return matches / len(terms)


def assess(profile: Profile, selections: list[tuple[Course, Package]]) -> Assessment:
    weights = normalized_weights(profile.weights)
    sample: dict[str, list[float]] = {k: [] for k in DIMENSIONS}
    workload = []
    for course, package in selections:
        for key, targets in (("interest", profile.interests), ("relevance", profile.goals)):
            fit = topic_fit(course, targets)
            if fit is not None:
                sample[key].append(fit)
        for key in ("teaching", "difficulty"):
            value = course.fits.get(key)
            if value is not None and course.evidence and isfinite(value) and 0 <= value <= 1:
                sample[key].append(value)
        if course.workload_hours is not None and course.workload_hours >= 0:
            workload.append(course.workload_hours)
        if profile.preferred_free_days:
            for meeting in package.meetings:
                sample["convenience"].extend(
                    float(day not in profile.preferred_free_days) for day in meeting.days
                )
    if selections and len(workload) == len(selections) and profile.weekly_hours is not None:
        budget = profile.weekly_hours
        overage = max(0.0, sum(workload) - budget)
        sample["workload"].append(max(0.0, 1 - overage / max(1.0, budget)))
    dimensions = {k: sum(v) / len(v) for k, v in sample.items() if v and weights[k] > 0}
    coverage = sum(len(sample[k]) for k in dimensions)
    divisor = sum(weights[k] for k in dimensions)
    score = sum(weights[k] * v for k, v in dimensions.items()) / divisor if divisor else None
    return Assessment(score, coverage, dimensions)
