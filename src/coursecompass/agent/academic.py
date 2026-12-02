"""Recognize a student's own academic background without narrowing their search scope."""

import re

from coursecompass.agent.subject_intent import ALIASES
from coursecompass.domain import Profile

# These expand common abbreviations into program names. Other self-reported majors
# stay in the student's words and can still match a published subject by name.
_NAMES = {
    "CS": "Computer Science",
    "INFO": "Information Science",
    "ECE": "Electrical and Computer Engineering",
    "PSYCH": "Psychology",
    "MATH": "Mathematics",
    "ECON": "Economics",
    "CHEM": "Chemistry",
    "PHYS": "Physics",
    "HIST": "History",
    "ENGL": "English",
    "ART": "Art",
    "PHIL": "Philosophy",
    "BTRY": "Biometry and Statistics",
    "STSCI": "Statistical Science",
    "AEP": "Applied and Engineering Physics",
    "ORIE": "Operations Research and Information Engineering",
    "MAE": "Mechanical and Aerospace Engineering",
}
_ALIASES = {
    alias.casefold(): name for code, name in _NAMES.items() for alias in (code, name, *ALIASES.get(code, ()))
}
_ALIASES.update(
    {
        "electrical & computer engineering": _NAMES["ECE"],
        "computer sciences": _NAMES["CS"],
        "计算机科学与技术": _NAMES["CS"],
        "生物学": "Biological Sciences",
        "生物科学": "Biological Sciences",
        "生物医学工程": "Biomedical Engineering",
        "化学工程": "Chemical Engineering",
        "机械工程": "Mechanical Engineering",
        "材料科学与工程": "Materials Science and Engineering",
        "材料科学与工程学": "Materials Science and Engineering",
        "土木工程": "Civil Engineering",
        "环境工程": "Environmental Engineering",
        "计算机工程": "Computer Engineering",
        "计算机科学与工程": "Computer Science and Engineering",
        "应用数学": "Applied Mathematics",
        "应用经济与管理": "Applied Economics and Management",
        "建筑学": "Architecture",
        "生物统计": "Biostatistics",
        "统计学": "Statistics",
    }
)

_ALIASES.update({name.casefold(): name for name in _ALIASES.values()})
# Field names like 心理学 and 机械工程 overlap the words for specific degree types.
_CN_FIELDS = re.compile(
    "|".join(re.escape(k) for k in sorted(_ALIASES, key=len, reverse=True) if re.search(r"[一-龥]", k))
)

_PROGRAMS = (
    ("masters", "M.P.S.", r"\bm(?:\.\s*)?p(?:\.\s*)?s\b\.?|\bmaster of professional studies\b"),
    (
        "masters",
        "M.B.A.",
        r"\bm(?:\.\s*)?b(?:\.\s*)?a\b\.?|\bmaster of business administration\b|工商管理硕士",
    ),
    ("masters", "M.Arch.", r"\bm(?:\.\s*)?arch\b\.?|\bmaster of architecture\b"),
    ("masters", "M.Eng.", r"\bm(?:\.\s*)?eng\b\.?|\bmaster(?:'s)? of engineering\b|工程硕士"),
    ("masters", "M.S.", r"\bm(?:\.\s*)?s\b\.?|\bm\.?sc\b\.?|\bmaster(?:'s)? of science\b|理学硕士"),
    ("masters", "M.A.", r"\bm(?:\.\s*)?a\b\.?|\bmaster of arts\b|文学硕士"),
    ("doctoral", "Ph.D.", r"\bph(?:\.\s*)?d\b\.?|\bdoctor of philosophy\b"),
    ("undergraduate", "B.S.", r"\bb(?:\.\s*)?s\b\.?|\bb\.?sc\b\.?|\bbachelor of science\b|理学学士"),
    ("undergraduate", "B.A.", r"\bb(?:\.\s*)?a\b\.?|\bbachelor of arts\b|文学学士"),
)
_LEVELS = (
    ("doctoral", r"\b(?:doctoral|doctorate|doctorado)\b|博士"),
    ("masters", r"\b(?:master's|masters?|máster|maestría|maestria)\b|硕士|碩士"),
    ("undergraduate", r"\b(?:undergrad(?:uate)?|bachelor(?:'s)?|licenciatura|pregrado|grado)\b|本科|学士"),
)
_COLLEGES = {
    "College of Arts and Sciences": (
        "college of arts and sciences",
        "arts and sciences",
        "arts & sciences",
        "A&S",
        "文理学院",
    ),
    "College of Engineering": ("college of engineering", "engineering college", "工学院", "工程学院"),
    "College of Agriculture and Life Sciences": (
        "college of agriculture and life sciences",
        "CALS",
        "农业与生命科学学院",
    ),
}
_CAMPUSES = {
    "Cornell Tech": r"(?<![A-Za-z])Cornell Tech(?![A-Za-z])(?: campus|校区)?|(?:康奈尔科技|康奈尔纽约|纽约)校区",
    "Ithaca": r"(?<![A-Za-z])Ithaca(?![A-Za-z])(?: campus|校区)?|(?:伊萨卡|伊薩卡|伊塔卡)(?:校区)?",
}
_SELF = re.compile(
    r"^(?:(?:actually|in fact|currently|at cornell|de hecho)[, ]+|其实|实际上|目前|更正一下)*"
    r"(?:i(?:'m| am)\b|i (?:am )?(?:study|major in|pursue)\b|my (?:major|degree|college|campus|program) is\b|"
    r"i (?:changed|switched) my major to\b|(?:yo )?(?:soy|estudio|curso)\b|mi (?:carrera|programa|especialidad) es\b|"
    r"我(?:目前|现在|其实)?(?:是|在读|就读|读的是|主修|学的是)|我在(?:Cornell Tech|Ithaca|伊萨卡|伊塔卡|康奈尔科技校区)|我的(?:专业|学历|项目|学院|校区)(?:是|为|改成|改为))",
    re.IGNORECASE,
)
_BOUNDARY = re.compile(
    r"[;；,，。!?！？\n]|\.(?=\s+(?:I|my|how|what|soy|mi|is|can|do|does)\b)|\b(?:who|interested in|and (?:I|want|need|would|like)|"
    r"but|looking (?:for|at)|comparing|considering|planning to|taking|with an interest in|hoping to|applying to|how many|how much|what are|do I|quiero|me interesa)\b|想选|想看|想知道|对.+?感兴趣|"
    r"每学期|这学期|需要多少|要修多少|请问",
    re.IGNORECASE,
)
_NEGATED = re.compile(
    r"^(?:i(?:'m| am) (?:not|considering|hoping|applying|thinking|interested|looking|asking|helping|wondering|checking|comparing|exploring|researching)|"
    r"(?:我不是|我是在考虑|我想申请)|soy (?:amigo|amiga) de)\b",
    re.IGNORECASE,
)


def _phrase(value):
    word = re.escape(value)
    return (r"(?<![A-Za-z])" + word + r"(?![A-Za-z])") if value.isascii() else word


def mentioned_major(text):
    """Recognize a common program name or abbreviation, independent of who studies it."""
    for alias in sorted(_ALIASES, key=len, reverse=True):
        if re.search(_phrase(alias), text, re.IGNORECASE):
            return _ALIASES[alias]
    return None


def mentioned_degree(text):
    text = _CN_FIELDS.sub(" ", text)
    for level, program, pattern in _PROGRAMS:
        if re.search(pattern, text.replace("’", "'"), re.IGNORECASE):
            return level, program
    level = next((level for level, pattern in _LEVELS if re.search(pattern, text, re.IGNORECASE)), None)
    return level, None


def canonical_major(major):
    return _ALIASES.get(major.casefold().strip(), major.strip())


def suggest_subject(major, subjects):
    if not major:
        return None
    name = canonical_major(major).casefold()
    for row in subjects:
        if name in {row["name"].casefold(), canonical_major(row["code"]).casefold()}:
            return row["code"]
    return None


def _major(text, supplied_degree):
    # Prefer the full self-reported program: Applied Economics and Management
    # is a different major from Economics despite sharing a word.
    for pattern in (
        r"(?:my major is(?: now)?|my major to|major(?:ing)? in|stud(?:y|ying)|mi (?:carrera|especialidad) es|estudio)\s+(.+)",
        r"(?:我的专业(?:是|为|改为|改成)|我主修|我学的是)\s*(.+)",
        r"^我(?:目前|现在)?是(?:一名|一个)?(?:康奈尔大学|康奈尔)?\s*(.+?)(?=专业|的?本科|的?硕士|的?博士|的?学生)",
        r"\b(?:in|en) (.+)" if supplied_degree else r"\b(?:student in|estudiante (?:de|en)) (.+)",
        r"\bi(?:'m| am) (?:an? )?(.+?) (?:major|student|undergrad(?:uate)?|master(?:'s|s)?|doctoral)\b",
    ):
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            continue
        value = re.split(
            r"\b(?:at|with|student|major|who|studying)\b|专业|的?本科|的?硕士|的?博士",
            match[1],
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]
        for _, degree_pattern in _LEVELS:
            value = re.sub(degree_pattern, " ", value, flags=re.IGNORECASE)
        value = re.sub(
            r"\b(?:a|an|graduate|first.year|second.year|third.year|fourth.year|sophomore|senior|junior|incoming|international|domestic|visiting|exchange|transfer|full.time|part.time|first.generation)\b|(?<![A-Za-z])cornell(?![A-Za-z])|大[一二三四]",
            " ",
            value,
            flags=re.IGNORECASE,
        )
        value = " ".join(value.split()).strip(" \t.-的")
        if (
            value
            and len(value) <= 80
            and len(value.split()) <= 10
            and not re.search(
                r"\d|\b(?:in|a|the|program|student|interested|at|college)\b$|^(?:专业|学生|一名|一个|cornell)$",
                value,
                re.IGNORECASE,
            )
        ):
            return canonical_major(value)
    return mentioned_major(text)


def extract_background(message: str, profile: Profile) -> Profile:
    changes = {}
    stated_background = False
    for clause in _BOUNDARY.split(message.replace("’", "'")):
        clause = clause.strip()
        clause = re.sub(
            r"^我在(?:康奈尔(?:大学)?|Cornell(?: University)?)\s*(?:攻读|就读|读|主修)\s*",
            "我主修",
            clause,
            flags=re.IGNORECASE,
        )
        if stated_background and re.fullmatch(
            r"在\s*(?:" + "|".join(_CAMPUSES.values()) + r")\s*(?:就读|上学|学习)", clause, re.IGNORECASE
        ):
            clause = "我的校区是" + clause
        # In the same self-report, the speaker can omit the pronoun in the next clause.
        if stated_background and re.match(r"^(?:专业是|主修|majoring in\b|estudio\b)", clause, re.IGNORECASE):
            if clause.startswith("专业是"):
                clause = "我的" + clause
            elif clause.startswith("主修"):
                clause = "我" + clause
            elif clause.lower().startswith("majoring"):
                clause = "I am " + clause
        if (
            not _SELF.match(clause)
            or _NEGATED.match(clause)
            or re.search(
                r"\b(?:used to be|formerly|my (?:friend|roommate|partner|sibling)|mi amig[oa])\b|我的(?:朋友|同学)",
                clause,
                re.IGNORECASE,
            )
        ):
            continue
        stated_background = True
        # A campus belongs to the student's own statement, independently of college.
        campuses = [
            (campus, pattern)
            for campus, pattern in _CAMPUSES.items()
            if re.search(pattern, clause, re.IGNORECASE)
        ]
        if len(campuses) == 1:
            campus, pattern = campuses[0]
            changes["campus"] = campus
            clause = re.sub(
                r"(?:\b(?:on|at|in|en) (?:the )?)?(?:" + pattern + ")", "", clause, flags=re.IGNORECASE
            )
        # Extract college and degree first so their names never become the major.
        for college, names in _COLLEGES.items():
            alias = next((a for a in names if re.search(_phrase(a), clause, re.IGNORECASE)), None)
            if alias:
                changes["college"] = college
                clause = re.sub(_phrase(alias), "", clause, flags=re.IGNORECASE)
                break
        level, program = mentioned_degree(clause)
        if program:
            pattern = next(pattern for _, name, pattern in _PROGRAMS if name == program)
            degree_word = level
            if re.search(r"[一-龥]", clause):
                degree_word = {"masters": "硕士", "doctoral": "博士", "undergraduate": "本科"}[level]
            clause = re.sub(pattern, " " + degree_word + " ", clause, count=1, flags=re.IGNORECASE)
        elif not level and not re.search(
            r"\b(?:student|major(?:ing)?|study|studying|estudiante|especialidad|carrera|estudio)\b|"
            r"学生|专业|主修|在读|就读|学的是|系的",
            clause,
            re.IGNORECASE,
        ):
            continue
        if level:
            if level != changes.get("degree_level", profile.degree_level):
                changes["degree_program"] = None
            changes["degree_level"] = level
        if program:
            changes["degree_program"] = program
        major = _major(clause, level)
        if major:
            changes["major"] = major
    return profile.model_copy(update=changes) if changes else profile
