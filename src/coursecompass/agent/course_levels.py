"""Read explicitly stated Cornell course-number ranges independently of the chat provider."""

import re

from coursecompass.domain import Profile
from coursecompass.i18n import course_level_language as grammar


class CourseLevelRangeError(ValueError):
    def __init__(self):
        super().__init__("COURSE_LEVEL_RANGE_INVALID")


def _bounds(match, name, band_context=False):
    token = match[name].lower()
    base = int(token.replace("xxx", "000").replace("k", "000"))
    band = base % 1000 == 0 and (band_context or match[name + "_band"] or token.endswith(("xxx", "k")))
    return base, base + 999 if band else base


def _range_in(clause):
    context = grammar.CONTEXT.search(clause)
    band_context = bool(grammar.BAND_CUE.search(clause))
    for pattern in (grammar.RANGE, grammar.SPAN, grammar.SUFFIX, grammar.PREFIX, grammar.SINGLE):
        for hit in pattern.finditer(clause):
            if grammar.UNIT.match(clause[hit.end():]):
                continue
            rest = clause[:hit.start()] + " " + clause[hit.end():]
            a, top = _bounds(hit, "a", band_context)
            if hit["a"].lower().endswith("k") and not (context or grammar.CUES.search(clause)):
                continue
            if not (context or hit["a_band"] or grammar.CUES.search(clause) or not grammar.FILLER.sub("", rest).strip()):
                continue
            if pattern in (grammar.RANGE, grammar.SPAN):
                # A stated course *number* is exact. A stated level/band ends in 999.
                b, maximum = _bounds(hit, "b", band_context)
                if not context and not grammar.CUES.search(clause) and 1900 <= a <= 2100 and 1900 <= b <= 2100:
                    continue  # A bare academic year is not a course range.
                if b < a:
                    raise CourseLevelRangeError()
                minimum = a
            elif pattern is grammar.SINGLE:
                # "Keep INFO 5940" and "I want CS 5000" are course selections.
                # A single numeric band needs a level marker directly adjacent to it.
                prefix = clause[:hit.start()]
                if not (hit["a_band"] or hit["a"].lower().endswith(("xxx", "k"))
                        or re.search(grammar.LEVEL_PREFIX, prefix, re.IGNORECASE)
                        or re.match(r"nivel(?:es)?\s", hit[0], re.IGNORECASE)):
                    continue
                minimum, maximum = a, top
            else:
                op = hit["op"].lower()
                if op in grammar.STRICT_UPPER:
                    minimum, maximum = None, a - 1
                elif op in grammar.STRICT_LOWER:
                    minimum, maximum = top + 1, None
                elif re.search(grammar.INCLUSIVE_UPPER, op):
                    minimum, maximum = None, top
                else:
                    minimum, maximum = a, None
            if (minimum is not None and minimum > 9999) or (maximum is not None and maximum < 1000):
                raise CourseLevelRangeError()
            return minimum, maximum, rest
    return None


def read_course_levels(message: str, profile: Profile) -> tuple[Profile, str]:
    """Return the reviewed range and the rest of the turn for other preference parsing."""
    draft = profile
    grouped_numbers = re.sub(grammar.GROUPED_NUMBER, r"\1\2", message)
    parts = grammar.CLAUSES.split(grouped_numbers)
    previous = None
    for index in range(0, len(parts), 2):
        clause = grammar.normalize(parts[index])
        if grammar.ASKING.search(clause) or grammar.HISTORY.search(clause):
            continue
        clear = grammar.CLEAR.search(clause)
        if clear:
            minimum, maximum, mode = None, None, "prefer"
            rest = clause[:clear.start()] + " " + clause[clear.end():]
        else:
            bounds = _range_in(clause)
            if not bounds:
                continue
            minimum, maximum, rest = bounds
            hard, soft = grammar.HARD.search(clause), grammar.SOFT.search(clause)
            mode = "only" if hard and not soft else "prefer"
            if grammar.NEGATED.search(clause):
                if minimum is not None and maximum is not None:
                    continue  # Excluding an entire middle band cannot be represented by one range.
                if minimum is None:
                    minimum, maximum = maximum + 1, None
                else:
                    minimum, maximum = None, minimum - 1
                if (minimum is not None and minimum > 9999) or (maximum is not None and maximum < 1000):
                    raise CourseLevelRangeError()
                mode = "prefer" if soft else "only"
            # "At least 1500, at most 4500" states two limits for one range.
            if previous and ((minimum is None and previous[1] is None) or (maximum is None and previous[0] is None)):
                minimum = minimum if minimum is not None else previous[0]
                maximum = maximum if maximum is not None else previous[1]
                if not hard and not soft:
                    mode = draft.course_level_mode
            if minimum is not None and maximum is not None and minimum > maximum:
                raise CourseLevelRangeError()
        previous = (minimum, maximum) if minimum is not None or maximum is not None else None
        draft = draft.model_copy(update={"course_level_min": minimum, "course_level_max": maximum,
                                         "course_level_mode": mode})
        parts[index] = rest if grammar.FILLER.sub("", rest).strip() else ""
    if draft is profile:
        return profile, message
    remaining = [i for i in range(0, len(parts), 2) if parts[i].strip()]
    return draft, "".join((parts[i - 1] if pos else "") + parts[i] for pos, i in enumerate(remaining)).strip()


def extract_course_levels(message: str, profile: Profile) -> Profile:
    return read_course_levels(message, profile)[0]
