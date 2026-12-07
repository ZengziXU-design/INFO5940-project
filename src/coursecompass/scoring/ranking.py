"""Preference scoring over supported evidence on a common zero-to-one scale."""

import re
from dataclasses import dataclass
from math import isfinite

from coursecompass.domain import Course, Package, Profile, course_number
from coursecompass.i18n import intake_language as grammar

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


_EXAMPLES = re.compile(r"\s*[（(]\s*(?:including\b|such as\b|e\.g\.|例如|包括|包含)[^)）]*[)）]", re.IGNORECASE)
_OPTIONAL_AI = re.compile(r"\b(?:ai|artificial intelligence)\b", re.IGNORECASE)
_INTRO = re.compile(r"\b(?:intro(?:duction|ductory)?|foundations?|fundamentals?|basics)\b", re.IGNORECASE)
_RTL = re.compile(r"\b(?:rtl|register transfer level|verilog|systemverilog|vhdl)\b", re.IGNORECASE)
_PROCESSOR = re.compile(r"\b(?:cpu|gpu|processor|microprocessor|microarchitecture)s?\b", re.IGNORECASE)
_DESIGN = re.compile(r"\b(?:design|architecture|microarchitecture)\b", re.IGNORECASE)
_PROCESSOR_DESIGN = re.compile(
    r"\b(?:(?:cpu|gpu|processor|microprocessor|microarchitecture) designs?"
    r"|design(?:ing)? (?:of )?(?:(?:a|the|modern|digital) )?(?:cpus?|gpus?|processors?|microprocessors?)"
    r"|(?:cpu|gpu|processor) microarchitecture)\b"
)
_TOPIC_STOPWORDS = {"a", "an", "and", "of", "the", "to", "in", "for", "on"}


def _topic_words(value: str) -> set[str]:
    words = set(re.findall(r"\w+", value.casefold()))
    return {word[:-1] if len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us", "is"))
            else word for word in words - _TOPIC_STOPWORDS}


def topic_strengths(course: Course, targets: list[str], package: Package | None = None) -> dict[str, int]:
    """Prefer topics in the title or opening description over incidental mentions."""
    topics = package.topics if package else []
    title = " ".join(topics) if course.has_generic_topic_title else " ".join([course.title, *topics])
    description = "" if course.has_generic_topic_title else course.description
    if not targets or not (title.strip() or description.strip()):
        return {}
    sentences = re.split(r"(?<=[.!?;])\s+|\n+", description)
    sources = [(4, title), *((2 if i < 2 else 1, sentence) for i, sentence in enumerate(sentences))]
    hits = {}
    for target in targets:
        term = _EXAMPLES.sub("", target).strip()
        tokens = _topic_words(term)
        if not tokens:
            continue
        for strength, text in sources:
            normalized = re.sub(r"[^\w]+", " ", text.casefold())
            if grammar.IC_DESIGN_GOAL.fullmatch(term):
                matches = grammar.IC_DESIGN_EVIDENCE.search(normalized)
            elif _OPTIONAL_AI.search(term) and _INTRO.search(term):
                matches = (
                    strength == 4 and _INTRO.search(normalized) and _OPTIONAL_AI.search(normalized)
                    or re.search(r"\bintro(?:duction|ductory) to (?:the (?:field|study) of )?(?:ai|artificial intelligence)\b",
                                 normalized)
                )
            elif re.fullmatch(r"(?:rtl|register[- ]transfer[- ]level) design", term, re.IGNORECASE):
                matches = _RTL.search(normalized)
            elif _PROCESSOR.search(term) and _DESIGN.search(term):
                matches = _PROCESSOR_DESIGN.search(normalized) or (
                    strength == 4 and re.search(r"\b(?:computer architecture|processor architecture)\b", normalized)
                )
            else:
                matches = tokens <= _topic_words(text)
            if matches:
                hits[target] = strength
                break
    return hits


def matched_topics(course: Course, targets: list[str], package: Package | None = None) -> list[str]:
    return list(topic_strengths(course, targets, package))


def topic_fit(course: Course, targets: list[str], package: Package | None = None) -> float | None:
    terms = [term for term in targets if _topic_words(term)]
    return len(matched_topics(course, terms, package)) / len(terms) if terms else None


def campus_penalty(preferred: str | None, package: Package) -> int:
    if not preferred:
        return 0
    if not package.campuses:
        return 1
    matches = [preferred.casefold() in campus.casefold() for campus in package.campuses]
    return 0 if all(matches) else 2


def assess(profile: Profile, selections: list[tuple[Course, Package]]) -> Assessment:
    weights = normalized_weights(profile.weights)
    sample: dict[str, list[float]] = {k: [] for k in DIMENSIONS}
    workload = []
    for course, package in selections:
        for key, targets in (("interest", profile.interests), ("relevance", profile.goals)):
            fit = topic_fit(course, targets, package)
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
