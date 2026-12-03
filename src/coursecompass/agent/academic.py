"""Recognize a student's own academic background without narrowing their search scope."""

import re

from coursecompass.domain import Profile
from coursecompass.i18n import academic_language as grammar
from coursecompass.i18n.academic_language import canonical_major, mentioned_degree, mentioned_major

__all__ = ["canonical_major", "extract_background", "mentioned_degree", "mentioned_major", "suggest_subject"]


def suggest_subject(major, subjects):
    if not major:
        return None
    name = canonical_major(major).casefold()
    for row in subjects:
        if name in {row["name"].casefold(), canonical_major(row["code"]).casefold()}:
            return row["code"]
    return None


def extract_background(message: str, profile: Profile) -> Profile:
    changes = {}
    stated_background = False
    for clause in grammar.CLAUSES.split(message.replace("’", "'")):
        clause = grammar.normalize_clause(clause, stated_background)
        if (
            not grammar.SELF_REPORT.match(clause)
            or grammar.NEGATED.match(clause)
            or re.search(grammar.UNRELATED_BACKGROUND, clause, re.IGNORECASE)
        ):
            continue
        stated_background = True
        # A campus belongs to the student's own statement, independently of college.
        campuses = [
            (campus, pattern)
            for campus, pattern in grammar.CAMPUSES.items()
            if re.search(pattern, clause, re.IGNORECASE)
        ]
        if len(campuses) == 1:
            campus, pattern = campuses[0]
            changes["campus"] = campus
            clause = re.sub(
                r"(?:\b(?:on|at|in|en) (?:the )?)?(?:" + pattern + ")", "", clause, flags=re.IGNORECASE
            )
        # Extract college and degree first so their names never become the major.
        for college, names in grammar.COLLEGES.items():
            alias = next((a for a in names if re.search(grammar.phrase(a), clause, re.IGNORECASE)), None)
            if alias:
                changes["college"] = college
                clause = re.sub(grammar.phrase(alias), "", clause, flags=re.IGNORECASE)
                break
        level, program = mentioned_degree(clause)
        if program:
            pattern = next(pattern for _, name, pattern in grammar.PROGRAMS if name == program)
            degree_word = grammar.degree_word(level, clause)
            clause = re.sub(pattern, " " + degree_word + " ", clause, count=1, flags=re.IGNORECASE)
        elif not level and not re.search(grammar.STUDENT_ROLE, clause, re.IGNORECASE):
            continue
        if level:
            if level != changes.get("degree_level", profile.degree_level):
                changes["degree_program"] = None
            changes["degree_level"] = level
        if program:
            changes["degree_program"] = program
        major = grammar.major_from_statement(clause, level)
        if major:
            changes["major"] = major
    return profile.model_copy(update=changes) if changes else profile
