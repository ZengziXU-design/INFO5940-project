"""Cornell Class Roster adapter and clearly identified classroom fixture."""

import asyncio
import hashlib
import json
import re
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from itertools import islice, product
from pathlib import Path

import httpx

from coursecompass.data import store
from coursecompass.domain import Course, Evidence, Meeting, Package, Snapshot

API = "https://classes.cornell.edu/api/2.0"
FIXTURE = Path(__file__).resolve().parents[3] / "fixtures" / "demo-term.json"
DAY_CODES = "MTWRFSU"
MAX_SUBJECTS = 4
MAX_COURSES_PER_SUBJECT = 180
MAX_PACKAGES_PER_COURSE = 32


def load_demo() -> Snapshot:
    return Snapshot.model_validate_json(FIXTURE.read_text(encoding="utf-8"))


async def _download(path, params, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Cornell roster time budget exhausted.")
    # wait_for the whole streaming operation as well as bounding individual socket reads.
    async with asyncio.timeout(remaining):
        timeout = httpx.Timeout(min(7, remaining), connect=min(3, remaining))
        async with (
            httpx.AsyncClient(
                timeout=timeout, headers={"User-Agent": "Cornell-INFO5940-CourseCompass/1.0"}
            ) as client,
            client.stream("GET", API + path, params=params) as response,
        ):
            response.raise_for_status()
            payload = bytearray()
            async for chunk in response.aiter_bytes():
                if len(payload) + len(chunk) > 12_000_000:
                    raise ValueError("Roster response exceeded the supported size.")
                payload.extend(chunk)
            return payload


def _official(path, params, cache_key, deadline=None, *, normalize=None):
    if deadline is None:
        deadline = time.monotonic() + 30
    entry = store.cached(cache_key)
    if entry and datetime.now(UTC) - datetime.fromisoformat(entry[1]) < timedelta(hours=12):
        return entry[0], entry[1], "cached"
    try:
        payload = asyncio.run(_download(path, params, deadline))
        parsed = json.loads(payload)
        if (
            not isinstance(parsed, dict)
            or parsed.get("status") != "success"
            or not isinstance(parsed.get("data"), dict)
        ):
            raise ValueError("Cornell did not return a valid roster.")
        data = normalize(parsed["data"]) if normalize is not None else parsed["data"]
        return data, store.put(cache_key, data), "live"
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError) as error:
        if entry:
            return entry[0], entry[1], "stale cache after retrieval failure"
        raise ValueError(
            "Cornell roster unavailable for the requested scope. Retry or select the synthetic classroom term."
        ) from error


def _term_directory(data):
    # Winter starts in December of the previous calendar year, before Spring.
    seasons = {"WI": 0, "SP": 1, "SU": 2, "FA": 3}
    rows = data.get("rosters")
    if not isinstance(rows, list):
        raise TypeError("Cornell returned no term directory.")
    terms = {
        row["slug"] for row in rows if isinstance(row, dict)
        and isinstance(row.get("slug"), str) and re.fullmatch(r"(?:SP|SU|FA|WI)[0-9]{2}", row["slug"])
    }
    if not terms:
        raise ValueError("Cornell returned no published terms.")
    return {"terms": sorted(terms, key=lambda term: (int(term[2:]), seasons[term[:2]]), reverse=True)}


def published_terms() -> list[str]:
    result, _, _ = _official(
        "/config/rosters.json", {}, "terms-v1", time.monotonic() + 5, normalize=_term_directory
    )
    if "rosters" in result:  # Existing installs may have a raw directory cached.
        result = _term_directory(result)
    return result["terms"]


def _subject_directory(data):
    rows = data.get("subjects")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Cornell returned no subject directory.")
    names = {}
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("Malformed Cornell subject.")
        code = row.get("value")
        name = row.get("descrformal") or row.get("descr")
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{2,8}", code):
            raise ValueError("Unexpected Cornell subject code.")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Missing Cornell subject name.")
        names[code] = name.strip()
    return {"subjects": [{"code": code, "name": names[code]} for code in sorted(names)]}


def published_subjects(term: str) -> dict:
    data, _, mode = _official(
        "/config/subjects.json",
        {"roster": term},
        f"subjects-v1:{term}",
        time.monotonic() + 5,
        normalize=_subject_directory,
    )
    return {
        "subjects": data["subjects"],
        "source": "live" if mode == "live" else "cached",
        "stale": mode == "stale cache after retrieval failure",
    }


def _date(s):
    return datetime.strptime(s, "%m/%d/%Y").date() if s else None


def _minutes(s):
    d = datetime.strptime(s.strip(), "%I:%M%p")
    return d.hour * 60 + d.minute


def _slot(record, section):
    pattern = record.get("pattern", "")
    if not pattern or any(x not in DAY_CODES for x in pattern):
        return None
    try:
        return Meeting(
            days=sorted({DAY_CODES.index(day) for day in pattern}),
            start=_minutes(record["timeStart"]),
            end=_minutes(record["timeEnd"]),
            start_date=_date(record.get("startDt") or section.get("startDt")),
            end_date=_date(record.get("endDt") or section.get("endDt")),
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


# Section notes also contain room, textbook, and help-desk announcements.
# Keep explicit enrollment conditions and application/permission requirements.
_ENROLLMENT_NOTE = re.compile(
    r"\b(?:enrol{1,2}ment (?:is )?(?:limited|restricted|reserved|open only) to|"
    r"(?:open|available) only to|only open to|reserved (?:for|exclusively)|"
    r"(?:permission|consent|approval) (?:is )?required|"
    r"(?:by|with|requires?) (?:the )?(?:(?:instructor|department)(?:al|'s)? )?(?:permission|consent|approval)|"
    r"(?:application|audition) (?:is )?required|(?:must|required to) (?:apply|register under|obtain permission)|"
    r"permission of (?:the )?(?:instructor|department)|(?:students|majors) only|prerequisites?\s*:|corequisites?\s*:|"
    r"must submit [^.]{0,120}\b(?:application|form)\b|see https?://\S+ to apply\b)",
    re.IGNORECASE,
)


def _section_restrictions(section):
    result = []
    consent = section.get("addConsent")
    if consent not in (None, "", "N"):
        authority = {"I": "Instructor", "D": "Department"}.get(consent, "Enrollment")
        result.append(f"{authority} consent required.")
    for note in section.get("notes") or []:
        text = note.get("descrlong") if isinstance(note, dict) else None
        if isinstance(text, str) and _ENROLLMENT_NOTE.search(text):
            result.append(" ".join(text.split()))
    return result


def _component_packages(group, course_id):
    required = group.get("componentsRequired") or []
    sections = group.get("classSections") or []
    if not required or not sections:
        return []
    buckets = [
        [s for s in sections if s.get("ssrComponent") == component and s.get("classNbr")]
        for component in required
    ]
    if not all(buckets):
        return []
    # With multiple choices in two component types this feed does not establish all pairings.
    if sum(len(options) > 1 for options in buckets) > 1:
        return []
    try:
        lo, hi = (Decimal(str(group[k])) for k in ("unitsMinimum", "unitsMaximum"))
        if not (lo.is_finite() and hi.is_finite() and 0 <= lo <= hi):
            return []
    except (KeyError, InvalidOperation):
        return []
    packages = []
    for parts in islice(product(*buckets), MAX_PACKAGES_PER_COURSE):
        meetings, unknown = [], False
        for section in parts:
            records = section.get("meetings") or []
            mode = str(section.get("instrModeDescr", "")).casefold()
            async_declared = bool(re.search(r"\basynchronous\b", mode)) and not re.search(
                r"\b(?:synchronous|hybrid|mixed|blended|partially|optional)\b", mode
            )
            if not records and not async_declared:
                unknown = True
            for record in records:
                slot = _slot(record, section)
                if slot is not None:
                    meetings.append(slot)
                elif not async_declared or any(record.get(k) for k in ("pattern", "timeStart", "timeEnd")):
                    unknown = True
        timing = "tba" if unknown else ("scheduled" if meetings else "async")
        notes = dict.fromkeys(note for part in parts for note in _section_restrictions(part))
        topics = list(dict.fromkeys(
            topic.strip() for part in parts
            if isinstance(topic := part.get("topicDescription"), str) and topic.strip()
        ))
        campuses = list(dict.fromkeys(
            campus.strip() for part in parts
            if isinstance(campus := part.get("campusDescr"), str) and campus.strip()
        ))
        package_id = course_id.replace(" ", "-") + "-" + "+".join(str(s["classNbr"]) for s in parts)
        packages.append(
            Package(
                id=package_id, meetings=meetings, timing=timing, complete=True, credit_min=lo, credit_max=hi,
                enrollment_restrictions=list(notes), topics=topics, campuses=campuses,
            )
        )
    return packages


def _course(raw, term, stamp):
    subject, number = raw.get("subject", ""), raw.get("catalogNbr", "")
    if not re.fullmatch(r"[A-Z]{2,8}", subject) or not re.fullmatch(r"[0-9]{4}[A-Z]?", number):
        return None
    course_id = f"{subject} {number}"
    url = f"https://classes.cornell.edu/browse/roster/{term}/class/{subject}/{number}"
    groups = raw.get("enrollGroups") or []
    packages = [p for group in groups for p in _component_packages(group, course_id)]
    unique = {p.id: p for p in packages}
    sections = [s for group in groups for s in (group.get("classSections") or [])]
    names = sorted(
        {
            name
            for section in sections
            for m in section.get("meetings", [])
            for teacher in m.get("instructors", [])
            if (name := " ".join(x for x in [teacher.get("firstName"), teacher.get("lastName")] if x))
        }
    )
    description = (raw.get("description") or "").strip()
    evidence = (
        [Evidence(label="Official course description", text=description, source=url, date=stamp[:10])]
        if description
        else []
    )
    restrictions = [
        str(raw[k]).strip()
        for k in (
            "catalogPrereqCoreq",
            "catalogPrereq",
            "catalogCoreq",
            "catalogPermission",
            "catalogEnrollmentPriority",
            "catalogForbiddenOverlaps",
        )
        if raw.get(k)
    ]
    if restrictions:
        evidence.append(
            Evidence(
                label="Published eligibility text",
                text=" ".join(dict.fromkeys(restrictions)),
                source=url,
                date=stamp[:10],
            )
        )
    # A shared rule can be confirmed for the course. A rule applying only to
    # one lecture/lab combination must stay with that exact package.
    offered = list(unique.values())
    usable = [p for p in offered if p.timing != "tba" and p.complete] or offered
    restrictions_by_package = [{r.casefold() for r in p.enrollment_restrictions} for p in usable]
    common = set.intersection(*restrictions_by_package) if restrictions_by_package else set()
    if common:
        for note in usable[0].enrollment_restrictions:
            if note.casefold() in common:
                evidence.append(Evidence(label="Published eligibility text", text=note, source=url, date=stamp[:10]))
        for package in offered:
            package.enrollment_restrictions = [r for r in package.enrollment_restrictions if r.casefold() not in common]
    title = raw.get("titleLong") or raw.get("titleShort") or course_id
    tags = list(dict.fromkeys([subject.lower()] + re.findall(r"[a-z]{4,}", title.lower())))
    return Course(
        id=course_id,
        title=title,
        description=description or "Official description unavailable.",
        instructor=", ".join(names) or "Instructor unavailable",
        tags=tags,
        packages=offered[:MAX_PACKAGES_PER_COURSE],
        eligibility="unknown" if restrictions or common else "eligible",
        enrollment_advisory=True,
        evidence=evidence,
        source=url,
    )


def is_roster_term(term: str) -> bool:
    return re.fullmatch(r"(?:SP|SU|FA|WI)[0-9]{2}", term) is not None


def load_live(term: str, subjects: list[str]) -> Snapshot:
    term = term.strip().upper()
    subjects = sorted({s.strip().upper() for s in subjects if s.strip()})
    if (
        not is_roster_term(term)
        or not 1 <= len(subjects) <= MAX_SUBJECTS
        or any(not re.fullmatch(r"[A-Z]{2,8}", s) for s in subjects)
    ):
        raise ValueError("Choose a published term and one to four subject codes, such as FA24 and INFO.")
    courses, provenance = {}, []
    deadline = time.monotonic() + 30
    for subject in subjects:
        blob, stamp, mode = _official(
            "/search/classes.json",
            {"roster": term, "subject": subject},
            f"catalog-v1:{term}:{subject}",
            deadline,
        )
        provenance.append(f"{subject}: {mode} {stamp}")
        for raw in blob.get("classes", [])[:MAX_COURSES_PER_SUBJECT]:
            if raw.get("subject") == subject:
                course = _course(raw, term, stamp)
                if course:
                    courses.setdefault(course.id, course)
    if not courses:
        raise ValueError(f"No published courses returned for {term} and {', '.join(subjects)}.")
    source = "Cornell Class Roster (selected subjects)\n" + "\n".join(provenance)
    digest = hashlib.sha256("|".join(c.model_dump_json() for c in courses.values()).encode()).hexdigest()[:16]
    return Snapshot(
        term=term,
        courses=list(courses.values()),
        source=source,
        complete=False,
        id=f"{term}-{'-'.join(subjects)}-{digest}",
    )
