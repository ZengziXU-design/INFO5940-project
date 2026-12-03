"""Read Cornell's program index and answer credit questions with explicitly scoped evidence."""

import asyncio
import re
from datetime import UTC, datetime, timedelta
from html import unescape

import httpx

from coursecompass.agent import academic
from coursecompass.data import store
from coursecompass.i18n import program_language as grammar
from coursecompass.i18n.program_messages import text as _text

DIRECTORY = "https://www.cornell.edu/academics/fields.cfm"
CATALOG = "https://catalog.cornell.edu/programs/"
ENROLLMENT = "https://catalog.cornell.edu/enrollment-credit-requirements/course-enrollment-credits/"
GRAD_SCHOOL = "https://catalog.cornell.edu/graduate-school/"
CS_MS = "https://www.cs.cornell.edu/master-science-computer-science/academic-planning"
REVIEWED = "2026-12-02"
DIRECTORY_SOURCE = {"title": "Cornell Fields of Study", "url": DIRECTORY}
REG_SOURCE = {"title": "Cornell course enrollment and credits", "url": ENROLLMENT}
GRAD_SOURCE = {"title": "Research degrees at Cornell Graduate School", "url": GRAD_SCHOOL}

# Reviewed program links also work on a first run without access to the directory.
_KNOWN = (
    ("Electrical and Computer Engineering (EENG-MEng)", "electrical-computer-engineering-meng", "Duffield College of Engineering", "masters"),
    ("Electrical and Computer Engineering (NYEE-MEng)", "electrical-computer-engineering-nyee-meng", "Duffield College of Engineering", "masters"),
    ("Computer Science (BA)", "computer-science-ba", "College of Arts and Sciences", "undergraduate"),
    ("Computer Science (BS)", "computer-science-bs", "Duffield College of Engineering", "undergraduate"),
    ("Computer Science (CSCN-MEng)", "computer-science-cscn-meng", "Duffield College of Engineering", "masters"),
    ("Computer Science (NYCS-MEng)", "computer-science-nysc-meng", "Duffield College of Engineering", "masters"),
    ("Computer Science (MS)", "computer-science-ms", "Graduate School", "masters"),
    ("Computer Science (PhD)", "computer-science-phd", "Graduate School", "doctoral"),
    ("Information Science (BA)", "information-science-ba", "College of Arts and Sciences", "undergraduate"),
    ("Information Science (BS)", "information-science-bs", "College of Agriculture and Life Sciences", "undergraduate"),
    ("Information Science (ISCI-MPS)", "information-science-isci-mps", "Graduate School", "masters"),
    ("Information Science (PhD)", "information-science-phd", "Graduate School", "doctoral"),
)


def asks_about_requirements(message):
    credit = re.search(grammar.CREDIT_WORD, message, re.IGNORECASE)
    inquiry = re.search(grammar.CREDIT_INQUIRY, message, re.IGNORECASE)
    return bool(credit and inquiry or re.search(grammar.DEGREE_REQUIREMENTS, message, re.IGNORECASE))


def is_lookup_followup(message):
    stripped = message.strip().strip(grammar.SENTENCE_ENDINGS).casefold()
    if len(stripped) > 110 or re.search(grammar.PLANNING_INTENT, stripped):
        return False
    level, _ = academic.mentioned_degree(stripped)
    if level or academic.mentioned_major(stripped):
        return True
    return bool(re.fullmatch(grammar.CAMPUS_OR_COLLEGE, stripped))


def _clean(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).replace("\u200b", "").split())


def _parse_directory(page):
    rows = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", page, re.IGNORECASE | re.DOTALL):
        anchors = re.findall(r"<a\s+([^>]+)>(.*?)</a>", row, re.IGNORECASE | re.DOTALL)
        if not anchors:
            continue
        attrs, label = anchors[0]
        kind = re.search(r'aria-describedby="(majors|grad-fields)"', attrs)
        path = re.search(r'href="https://catalog\.cornell\.edu/programs/([a-z0-9-]+)/"', attrs)
        if not kind or not path:
            continue
        name = _clean(label)
        subtype = _subtype(name)
        if "minor" in name.casefold() or not subtype:
            continue
        level = "undergraduate" if kind[1] == "majors" else ("doctoral" if subtype == "PHD" else "masters" if subtype.startswith("M") else "professional")
        college = _clean(anchors[1][1]) if len(anchors) > 1 else ""
        entry = [name, path[1], college, level]
        if entry not in rows:
            rows.append(entry)
    if not rows:
        raise ValueError("Empty Cornell program directory.")
    return rows


def _subtype(name):
    code = re.search(r"\(([^()]*)\)$", name)
    return code[1].split("-")[-1].replace(".", "").upper() if code else ""


async def _download(url):
    # URL selection is restricted to the directory or a validated program slug.
    async with (
        asyncio.timeout(4),
        httpx.AsyncClient(timeout=3, follow_redirects=False) as client,
        client.stream("GET", url, headers={"User-Agent": "CourseCompass/1.0"}) as response,
    ):
        if response.status_code != 200:
            raise ValueError("Cornell page unavailable.")
        body = bytearray()
        async for chunk in response.aiter_bytes():
            body.extend(chunk)
            if len(body) > 1_200_000:
                raise ValueError("Cornell page exceeds the read limit.")
        return body.decode("utf-8", errors="replace")


def _official_data(url, parse):
    key = "academic-directory-v1:" + url if url == DIRECTORY else "academic-credit-evidence-v2:" + url
    cached = store.cached(key)
    if cached and datetime.now(UTC) - datetime.fromisoformat(cached[1]) < timedelta(days=1):
        return cached[0], cached[1][:10], "cached"
    try:
        data = parse(asyncio.run(_download(url)))
    except (ValueError, TimeoutError, httpx.HTTPError, OSError):
        if cached:
            return cached[0], cached[1][:10], "cached"
        return None, None, "unavailable"
    return data, store.put(key, data)[:10], "live"


def _program_numbers(page):
    """Extract direct program metadata and strict, unconditional course-load sentences."""
    stripped = re.sub(r"<sup\b[^>]*>.*?</sup>", "", page, flags=re.IGNORECASE | re.DOTALL)
    labeled = re.sub(r"</(?:li|p|h[1-6])>", " | ", stripped, flags=re.IGNORECASE)
    text = _clean(labeled)
    total = re.search(r"Minimum Credits for Degree:\s*(\d{1,3})(?![\d.])\b", text, re.IGNORECASE)
    result = {"total": int(total[1])} if total else {}
    headings = list(re.finditer(r"<h([1-6])\b[^>]*>(.*?)</h\1>", stripped, re.IGNORECASE | re.DOTALL))
    part = None
    for index, heading in enumerate(headings):
        if _clean(heading[2]).casefold() in {"program requirements", "credit requirements", "degree requirements"}:
            depth = int(heading[1])
            end = next((h.start() for h in headings[index + 1:] if int(h[1]) <= depth or
                        re.search(r"university graduation|college requirements|graduation requirements for", _clean(h[2]), re.IGNORECASE)), len(stripped))
            part = stripped[heading.end():end]
            break
    if part:
        # No recommendations, averages, subcategory minima, conditional permissions, or single-term milestones.
        units = r"(?:academic |course |credit-bearing |credit bearing )?(?:credits?|credit hours?|hours?)"
        period = r"(?:each|per|every) semester"
        starts = r"(?:full[- ]time )?students (?:must|are required to) (?:enroll in|register for|complete|take|maintain (?:a course load of )?)"
        markers = {"minimum": r"at least|a minimum of", "maximum": r"at most|no more than|a maximum of"}
        preparation = re.sub(r"</(?:li|p|h[1-6]|tr)>", " | ", part, flags=re.IGNORECASE)
        sentences = re.split(r"[.!?;|]", _clean(preparation).lower())
        for key, marker in markers.items():
            patterns = [rf"{starts} (?:{marker}) (\d{{1,2}}) {units} {period}",
                        rf"(?:a )?(?:{marker}) (\d{{1,2}}) {units} (?:is |are )?required {period}"]
            if key == "maximum":
                patterns.extend([rf"students may not (?:enroll in|take) more than (\d{{1,2}}) {units} {period}",
                                 rf"no more than (\d{{1,2}}) {units} (?:may|can) be taken in (?:one|a) semester"])
            matches = {int(m[1]) for sentence in sentences for pat in patterns
                       if (m := re.fullmatch(pat, sentence.strip()))}
            if len(matches) == 1:
                result[key] = matches.pop()
    if not result:
        raise ValueError("No unambiguous program-level credit rule.")
    return result


def _in_message(value, message):
    return bool(re.search(r"(?<![\w])" + re.escape(value) + r"(?![\w])", message, re.IGNORECASE | re.ASCII))


def _college(message):
    for token, pattern in grammar.COLLEGES:
        if re.search(pattern, message, re.IGNORECASE):
            return token
    return None


def _label(row):
    title, slug, college, _ = row
    if slug in {"computer-science-cscn-meng", "electrical-computer-engineering-meng"}:
        return title.split(" (")[0] + " M.Eng., Ithaca"
    if slug in {"computer-science-nysc-meng", "electrical-computer-engineering-nyee-meng"}:
        return title.split(" (")[0] + " M.Eng., Cornell Tech (NYC)"
    return f"{title}, {college}" if college else title


def _named_unknown(text):
    # A specific field outside the directory cannot borrow the student's saved program.
    for pattern in grammar.NAMED_PROGRAM:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            candidate = re.split(r"\b(?:requires?|credits?|at|program|degree|per|please)\b", match[1], flags=re.IGNORECASE)[0].strip()
            if candidate.casefold() not in grammar.GENERIC_PROGRAM_NAMES:
                return candidate or None
    return None


def _query_matches(message, profile, rows):
    # Appended clarifications are processed in chronological order. The explicitly
    # asked program supersedes a saved background, without overwriting that profile.
    major, level, degree = profile.major, profile.degree_level, profile.degree_program
    college = _college(profile.college or "")
    saved_campus = (profile.campus or profile.college or "").casefold()
    campus = {"cornell tech": "tech", "ithaca": "ithaca"}.get(saved_campus)
    names = sorted({row[0].rsplit(" (", 1)[0] for row in rows}, key=len, reverse=True)
    for turn in message.splitlines():
        # The question can be about a different program to the speaker's introduction.
        parts = re.split(grammar.QUESTION_CLAUSES, turn, flags=re.IGNORECASE)
        for clause in reversed(parts):
            if clause.strip() and (academic.mentioned_major(clause) or any(_in_message(n, clause) for n in names)):
                if clause != turn and asks_about_requirements(clause):
                    turn = clause
                break
        explicit_major = next((name for name in names if _in_message(name, turn)), None) or academic.mentioned_major(turn) or _named_unknown(turn)
        new_level, new_degree = academic.mentioned_degree(turn)
        if explicit_major and (not major or academic.canonical_major(major).casefold() != explicit_major.casefold()):
            # Asking about another program should not inherit a different degree/college.
            major, level, degree, college, campus = explicit_major, None, None, None, None
        if new_level:
            if new_level != level or (new_degree and new_degree != degree):
                degree = new_degree
                college, campus = None, None
            level = new_level
        college = _college(turn) or college
        if re.search(grammar.TECH_CAMPUS, turn, re.IGNORECASE):
            campus = "tech"
        elif re.search(grammar.ITHACA_CAMPUS, turn, re.IGNORECASE):
            campus = "ithaca"
    if not major:
        return [], level, None
    major = academic.canonical_major(major)
    filtered = [row for row in rows if row[0].rsplit(" (", 1)[0].casefold() == major.casefold()
                and (not level or row[3] == level)]
    code = (degree or "").replace(".", "").upper()
    if code:
        filtered = [row for row in filtered if code in [part.strip() for part in _subtype(row[0]).split(",")]]
    if college and (not level or level == "undergraduate"):
        filtered = [row for row in filtered if college in row[2].casefold()]
    if campus and major in {"Computer Science", "Electrical and Computer Engineering"}:
        if campus == "tech":
            filtered = [row for row in filtered if "Cornell Tech (NYC)" in _label(row)]
        else:
            filtered = [row for row in filtered if "Cornell Tech (NYC)" not in _label(row)]
    return filtered, level, major


def lookup_requirements(message, profile, language="en"):
    directory, directory_date, origin = _official_data(DIRECTORY, _parse_directory)
    rows, level, major = _query_matches(message, profile, directory or _KNOWN)
    lines, sources = [], []
    status, as_of, basis = "partial", REVIEWED, "reviewed"
    if level == "undergraduate":
        lines.append(_text("undergrad", language))
        sources.append(REG_SOURCE)
    if not major:
        status = "clarify"
        lines.append(_text("ask_major", language))
        sources.append(DIRECTORY_SOURCE)
    elif len(rows) > 1:
        status = "clarify"
        lines.append(_text("choose", language))
        for row in rows[:8]:
            title = _label(row)
            lines.append("• " + title)
            sources.append({"title": title, "url": CATALOG + row[1] + "/"})
    elif not rows:
        status = "unavailable" if not directory else "partial"
        lines.append(_text("unmatched", language))
        sources.append(DIRECTORY_SOURCE)
    else:
        row = rows[0]
        title, slug, _, found_level = row
        url = CATALOG + slug + "/"
        sources.append({"title": _label(row), "url": url})
        lines.insert(0, _label(row))
        if level is None and found_level == "undergraduate":
            lines.append(_text("undergrad", language))
            sources.append(REG_SOURCE)
        if _subtype(title) in {"MS", "MA", "PHD"} and "Graduate School" in row[2]:
            lines.append(_text("research", language))
            sources.extend([REG_SOURCE, GRAD_SOURCE])
        tracked = {
            "computer-science-cscn-meng": "ithaca", "computer-science-nysc-meng": "tech",
            "computer-science-ms": "ms_cs", "information-science-isci-mps": "info_mps",
            "electrical-computer-engineering-meng": "ece_ithaca",
            "electrical-computer-engineering-nyee-meng": "ece_tech",
        }
        if slug in tracked:
            status = "verified"
            lines.append(_text(tracked[slug], language))
            if slug == "electrical-computer-engineering-meng":
                sources.append({"title": "Ithaca M.Eng. requirements at Cornell Engineering",
                                "url": "https://catalog.cornell.edu/engineering/"})
            if slug == "computer-science-ms":
                sources.append({"title": "Computer Science M.S. at Cornell Bowers", "url": CS_MS})
            if slug == "computer-science-nysc-meng":
                sources.append({"title": "Cornell Tech Student & Academic Affairs",
                                "url": "https://admissions.tech.cornell.edu/admitted/student-academic-affairs/"})
        else:
            numbers, fetched, page_origin = _official_data(url, _program_numbers)
            numbers = numbers or {}
            total = numbers.get("total")
            if total is None:
                total = {
                    "computer-science-ba": 120, "computer-science-bs": 123,
                    "information-science-ba": 120, "information-science-bs": 120,
                }.get(slug)
            if fetched:
                as_of, basis = min(REVIEWED, fetched) if len(sources) > 1 else fetched, page_origin
            if total is not None:
                lines.append(_text("degree_min", language, total=total))
            if "minimum" in numbers or "maximum" in numbers:
                status = "verified"
                for key, template in (("minimum", "term_min"), ("maximum", "term_max")):
                    if key in numbers:
                        lines.append(_text(template, language, amount=numbers[key]))
            else:
                lines.append(_text("no_term", language))
    # Date applies to the rules, not the roster term, cohort, or directory fetch.
    if re.fullmatch(r"(?:FA|SP|SU|WI)\d{2}", profile.term) and (int(profile.term[-2:]), profile.term[:2] == "FA") < (26, True):
        lines.append(_text("older", language))
    if status in {"clarify", "unavailable"} and REG_SOURCE not in sources:
        as_of, basis = None, None
    return {"text": "\n".join(lines), "sources": sources, "status": status, "as_of": as_of,
            "basis": basis, "directory_origin": origin, "directory_as_of": directory_date}
