"""Read Cornell's program index and answer credit questions with explicitly scoped evidence."""

import asyncio
import re
from datetime import UTC, datetime, timedelta
from html import unescape

import httpx

from coursecompass.agent import academic
from coursecompass.data import store

DIRECTORY = "https://www.cornell.edu/academics/fields.cfm"
CATALOG = "https://catalog.cornell.edu/programs/"
ENROLLMENT = "https://catalog.cornell.edu/enrollment-credit-requirements/course-enrollment-credits/"
GRAD_SCHOOL = "https://catalog.cornell.edu/graduate-school/"
CS_MS = "https://www.cs.cornell.edu/master-science-computer-science/academic-planning"
REVIEWED = "2026-12-02"
DIRECTORY_SOURCE = {"title": "Cornell Fields of Study", "url": DIRECTORY}
REG_SOURCE = {"title": "Cornell · Course Enrollment and Credits", "url": ENROLLMENT}
GRAD_SOURCE = {"title": "Cornell Graduate School · Research Degrees", "url": GRAD_SCHOOL}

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
# An entry belongs to a particular campus and track. These reviewed statements are
# deliberately separate from the student's own planning bounds.
_MESSAGES = {
    "ask_major": (
        "Which major and degree should I look up? For example, reply “Computer Science, B.A.” or “CS M.Eng., Ithaca”.",
        "你想查哪个专业、哪种学位？可以回复“计算机科学 B.A.”或“CS M.Eng.，Ithaca”。",
        "¿Qué especialidad y título quieres consultar? Por ejemplo, «Computer Science, B.A.» o «CS M.Eng., Ithaca».",
    ),
    "choose": (
        "Which program do you mean? Reply with the degree, college or campus shown below.",
        "你指的是哪个项目？请回复下列选项中的学位、学院或校区。",
        "¿A qué programa te refieres? Responde con el título, la facultad o el campus que aparece abajo.",
    ),
    "undergrad": (
        "Cornell generally expects full-time undergraduates to enroll in at least 12 college-approved academic credits per semester. Your college can approve exceptions.",
        "Cornell 通常要求全日制本科生每学期注册至少 12 个本学院认可的学术学分。例外由所在学院批准。",
        "Cornell espera que los estudiantes de grado a tiempo completo se inscriban en al menos 12 créditos académicos aprobados por su facultad por semestre. La facultad puede autorizar excepciones.",
    ),
    "research": (
        "For full-time research degrees, Cornell generally uses 12 enrollment credits in fall and spring and 6 in summer. Research registration can count; 12 is not a minimum of 12 taught-course credits.",
        "Cornell 的研究型学位通常以秋、春各 12 个注册学分及夏季 6 个注册学分认定全日制。研究注册可计入，因此不能把 12 当成每学期必须修的授课学分。",
        "En titulaciones de investigación, Cornell suele considerar tiempo completo 12 créditos de inscripción en otoño y primavera y 6 en verano. Pueden incluir investigación; los 12 no son exclusivamente de clases.",
    ),
    "ithaca": (
        "Ithaca CS M.Eng. lists 12–20 credit-bearing hours per semester for the standard full-time program and at least 30 credits for the degree. The catalog identifies exceptions for certain enrollment pathways.",
        "Ithaca 校区 CS M.Eng. 的标准全日制项目每学期修 12–20 学分，整个学位至少 30 学分。个别注册路径有例外，详见项目目录。",
        "El M.Eng. en CS de Ithaca establece 12–20 créditos por semestre en la modalidad ordinaria a tiempo completo y al menos 30 para el título. El catálogo contempla excepciones en algunas modalidades.",
    ),
    "tech": (
        "Cornell Tech's full-time CS M.Eng. requires at least 12 enrollment credits each semester and 30 credits for the degree. Cornell Tech recommends an average of 15 per semester in the full-time track.",
        "Cornell Tech 校区全日制 CS M.Eng. 每学期至少注册 12 学分，整个学位至少 30 学分。该校区建议全日制学生平均每学期修 15 学分。",
        "El CS M.Eng. de Cornell Tech a tiempo completo requiere al menos 12 créditos por semestre y 30 para el título. El campus aconseja una media de 15 por semestre.",
    ),
    "ms_cs": (
        "The Ithaca CS M.S. requires 34 degree credits, including 6–12 thesis research credits. The department does not divide this total into a required number of lecture credits per semester.",
        "Ithaca 的计算机科学 M.S. 整个学位要求 34 学分，其中 6–12 学分用于论文研究。系里的要求没有把学位总数拆成每学期固定的授课学分。",
        "El M.S. en CS de Ithaca requiere 34 créditos para el título, incluidos 6–12 de investigación de tesis. El departamento no distribuye ese total en una cuota semestral de clases.",
    ),
    "info_mps": (
        "The Ithaca Information Science MPS lists at least 30 course credits on the two-semester track or 39 on the three-semester track, with a maximum of 19 each semester. The catalog does not give a track-specific semester minimum here.",
        "Ithaca 的 Information Science MPS 两学期路径至少修 30 个课程学分，三学期路径至少修 39 个，每学期最多 19 个。此处未列这两条路径每学期必须修的最低学分。",
        "El MPS en Information Science de Ithaca exige al menos 30 créditos de cursos en la vía de dos semestres o 39 en la de tres, con un máximo de 19 por semestre. La ficha no especifica un mínimo semestral por vía.",
    ),
    "ece_ithaca": (
        "The regular Ithaca ECE M.Eng. follows Engineering’s full-time load of 12–20 credits per semester, subject to published pathway exceptions. The two-semester program requires 30 degree credits; the optional third-semester extension requires 36 in total.",
        "Ithaca 的全日制 ECE M.Eng. 一般每学期修 12–20 学分，特定注册路径有例外。标准两学期项目共需 30 学分，选择延期至三学期则共需 36 学分。",
        "El ECE M.Eng. ordinario de Ithaca sigue la carga de 12–20 créditos semestrales a tiempo completo, con excepciones según la modalidad. Exige 30 créditos en dos semestres o 36 si se prolonga a tres.",
    ),
    "ece_tech": (
        "Cornell Tech lists a 12-credit minimum each semester for full-time ECE M.Eng. students. Exceeding 18 credits requires approval. The recommended average of 15 is a planning guide.",
        "Cornell Tech 的全日制 ECE M.Eng. 每学期至少注册 12 学分，超过 18 学分需获批准。每学期平均 15 学分是项目建议的进度。",
        "El ECE M.Eng. de Cornell Tech fija un mínimo de 12 créditos por semestre a tiempo completo. Superar 18 requiere autorización. Una media de 15 es una recomendación.",
    ),
    "term_min": (
        "The program lists a minimum load of {amount} credits per semester.",
        "项目页明确列出每学期的最低修读学分为 {amount}。",
        "El programa especifica una carga mínima de {amount} créditos por semestre.",
    ),
    "term_max": (
        "The program lists a maximum load of {amount} credits per semester.",
        "项目页明确列出每学期的最高修读学分为 {amount}。",
        "El programa especifica una carga máxima de {amount} créditos por semestre.",
    ),
    "degree_min": (
        "The program page lists {total} as the minimum credits for the entire degree. Individual tracks may require more.",
        "项目页列出的整个学位最低学分是 {total}，具体路径可能要求更多。",
        "La ficha publica {total} como mínimo para todo el título. Algunas vías pueden exigir más.",
    ),
    "no_term": (
        "I couldn't verify a semester course-credit rule specific to this program. Open its curriculum or ask the program advisor before using a number in your plan.",
        "我未能核实这个项目特有的每学期授课学分要求。可打开项目课程要求，或向项目顾问确认后再设置排课学分。",
        "No pude verificar una carga semestral de clases específica del programa. Revisa el plan de estudios o consulta a su asesor antes de fijar tu meta.",
    ),
    "unmatched": (
        "I couldn't match the requested program and degree in the Cornell index available to me. Check its official name in Fields of Study and enter the major and degree together.",
        "我在当前可用的 Cornell 目录里没有匹配到该专业和学位。请在官方专业目录核对名称，再输入专业和学位全称。",
        "No encontré una coincidencia para ese programa y título en el índice disponible. Revisa su nombre en Fields of Study e indica la especialidad y el título completos.",
    ),
    "older": (
        "These sources describe current published policy. For a past term or a different entering cohort, check the archived catalog for that academic year.",
        "这些来源说明目前公开的规定。若查历史学期或不同入学年级，请核对对应年度的历史目录。",
        "Las fuentes describen normas publicadas actualmente. Para otro curso o cohorte, consulta el catálogo archivado del año correspondiente.",
    ),
}


def _text(key, lang, **values):
    return _MESSAGES[key][{"zh": 1, "es": 2}.get(lang, 0)].format(**values)


def asks_about_requirements(message):
    credit = re.search(r"credits?|credit hours?|学分|學分|créditos?", message, re.IGNORECASE)
    inquiry = re.search(
        r"how many|how much|what (?:is|are) (?:the |my )?(?:minimum|maximum|credit|course load)|look up|official|minimum required|"
        r"(?:degree|program|college) require|according to|do i (?:need|have) to|degree requirements?|credit requirements?|"
        r"(?:项目|专业|学位|学院).{0,35}(?:需要|要求|规定).{0,12}学分(?:吗|么|[?？])|"
        r"多少|学分(?:要求|规定)|要求的学分|查(?:一下|询)?|需要几|至少几|cuánt[oa]s?|requisitos?|consulta",
        message, re.IGNORECASE,
    )
    return bool(credit and inquiry or re.search(
        r"graduation requirements|degree requirements|program requirements|毕业要求|学位要求|项目要求|requisitos de graduación",
        message, re.IGNORECASE,
    ))


def is_lookup_followup(message):
    stripped = message.strip().strip(".。!！").casefold()
    if len(stripped) > 110 or re.search(
        r"学分|credits?|curso|课程|classes|schedule|周五|friday|推荐|想选|加上|排除|"
        r"\b(?:add|remove|show|suggest|recommend|prefer|take|schedule|avoid|drop)\b", stripped
    ):
        return False
    level, _ = academic.mentioned_degree(stripped)
    if level or academic.mentioned_major(stripped):
        return True
    return bool(re.fullmatch(r"(?:the |in |at |在)?(?:ithaca(?: campus)?|伊萨卡|伊萨卡校区|cornell tech|nyc|纽约(?:校区)?|"
                             r"a&s|arts (?:and|&) sciences|文理学院|cals|(?:college of )?engineering|工学院|工程学院)", stripped))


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
    for token, pattern in (
        ("arts and sciences", r"arts\s*(?:&|and)\s*sciences|\ba\s*&\s*s\b|文理学院"),
        ("agriculture and life sciences", r"agriculture and life sciences|\bcals\b|农业与生命科学学院"),
        ("engineering", r"college of engineering|engineering college|^engineering$|工学院|工程学院"),
    ):
        if re.search(pattern, message, re.IGNORECASE):
            return token
    return None


def _label(row):
    title, slug, college, _ = row
    if slug in {"computer-science-cscn-meng", "electrical-computer-engineering-meng"}:
        return title.split(" (")[0] + " M.Eng. · Ithaca"
    if slug in {"computer-science-nysc-meng", "electrical-computer-engineering-nyee-meng"}:
        return title.split(" (")[0] + " M.Eng. · Cornell Tech (NYC)"
    return f"{title} · {college}" if college else title


def _named_unknown(text):
    # A specific field outside the directory cannot borrow the student's saved program.
    patterns = (
        r"(?:degree (?:in|for)|program (?:in|for)|masters?['’]?s? in|doctorate in)\s+([A-Za-z][A-Za-z &-]{2,64})",
        r"(?:for|about|of)\s+(?:a |the )?([A-Za-z][A-Za-z &-]{2,55}?)\s+(?:program|master['’]?s?|m\.?eng|ph\.?d|m\.?s|b\.?a|b\.?s)\b",
        r"(?:想查|查一下|查询|请查|想知道|请问|了解)(?:一下)?(?:康奈尔(?:大学)?的?)?([\u4e00-\u9fff]{2,18}?)(?:专业|硕士|本科|博士)",
        r"^([\u4e00-\u9fff]{2,12}?)(?:专业|硕士|本科|博士)(?:项目|每学期|要求)",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            candidate = re.split(r"\b(?:requires?|credits?|at|program|degree|per|please)\b", match[1], flags=re.IGNORECASE)[0].strip()
            if candidate.casefold() not in {"my", "my own", "this", "the", "our", "that", "我的", "这个", "我的这个", "我所学的"}:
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
        parts = re.split(r"[;；。!?！？]|\.\s+(?=how |what |does |do |can |look |check |cuánt)|"
                         r"[,，]\s*(?=(?:but |how |what |请|我想查|想查|想知道|请问|另外|cuánt))", turn, flags=re.IGNORECASE)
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
        if re.search(r"cornell tech|nyc|new york city|纽约", turn, re.IGNORECASE):
            campus = "tech"
        elif re.search(r"ithaca|伊萨卡|伊萨佳", turn, re.IGNORECASE):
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
                sources.append({"title": "Cornell Engineering · Ithaca M.Eng. Requirements",
                                "url": "https://catalog.cornell.edu/engineering/"})
            if slug == "computer-science-ms":
                sources.append({"title": "Cornell Bowers · Master of Science in Computer Science", "url": CS_MS})
            if slug == "computer-science-nysc-meng":
                sources.append({"title": "Cornell Tech · Student & Academic Affairs",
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
