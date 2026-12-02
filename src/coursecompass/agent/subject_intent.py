"""Resolve an explicitly requested subject list against the published term directory."""

import re

from coursecompass.data import catalog

# Every alias still requires its code to exist in the selected Cornell term.
ALIASES = {
    "CS": ("计算机", "计算机科学", "计算机系", "计算机科学系", "ciencias de la computación", "informática"),
    "INFO": ("信息科学", "信息科学系", "ciencias de la información"),
    "PSYCH": ("心理学", "心理", "心理学系", "psicología"),
    "MATH": ("数学", "数学系", "matemáticas"),
    "ECON": ("经济", "经济学", "经济系", "economía"),
    "ECE": ("电子与计算机工程", "电气与计算机工程", "电子工程"),
    "CHEM": ("化学", "化学系", "química"),
    "PHYS": ("物理", "物理学", "física"),
    "HIST": ("历史", "历史学", "historia"),
    "ENGL": ("英语", "英语系", "inglés"),
    "ART": ("艺术", "美术", "arte"),
    "PHIL": ("哲学", "filosofía"),
}

# Commands are anchored. A major, completed course or topical interest is not a search filter.
_COMMANDS = (
    (
        "remove",
        (
            r"remove|exclude|drop|omit|skip|no(?: quiero)?|not|(?:do not|don't) (?:want to take|want to include|include|want|take)|"
            r"(?:quita|elimina|excluye)|(?:不想选|不要选?|不选|去掉|移除|排除)"
        ),
    ),
    (
        "replace",
        (
            r"(?:switch|change)(?: (?:my |the )?(?:subjects?|departments?))? to|only(?: (?:show|take|include))?|"
            r"(?:solo|solamente)(?: quiero)?|(?:只(?:看|选|要|想选)|改为|改成|换成|换到)"
        ),
    ),
    (
        "add",
        (
            r"(?:also )?(?:add|include|select|choose|search(?: for)?|show(?: me)?|take)|"
            r"(?:añade|agrega|incluye|selecciona|quiero(?: tomar| cursar)?)|"
            r"(?:也想选|还想选|再加上?|加上|加入|添加|想看看?|想选|想修|想上|选择|选修|选)"
        ),
    ),
)
_SUBJECT_NOUN = r"(?:departments?|subjects?|departamentos?|院系|学科)"
_COURSE_NOUN = r"(?:courses?|classes|cursos?|asignaturas?|课(?:程)?)"
_JOIN = re.compile(r"\s*(?:[,，、/&+]|\band\b|\bor\b|\by\b|\bo\b|和|与|及)\s*(?:and\s+)?", re.IGNORECASE)
_CLEAR = re.compile(
    r"(?:(?:clear|remove|reset)(?: (?:all|my|the|selected))* (?:departments?|subjects?)|"
    r"(?:清空|清除|移除全部|重置)(?:所有|全部|已选)?(?:院系|学科)|(?:borra|quita) todos los departamentos)",
    re.IGNORECASE,
)
_CLAUSE = re.compile(
    r"[;；。!?！？\n]|(?<!\d)\.(?!\d)|[,，]\s*(?=(?:\d|i\b|my\b|(?:at least|at most|credits?|fridays?|"
    r"add|remove|exclude|only|switch)\b|我|想|选|需要|一共|共计|至少|最多|周|不要|不选|只选|再加|去掉|排除|改为|改成|换成))|"
    r"\s*(?:\bbut\s+|\band\s+(?=remove\b|add\b|exclude\b|only\b|switch\b|(?:I|at least|at most|\d)\b))|"
    r"\s+(?:for|totaling|totalling)\s+(?=(?:at least |at most )?\d[\d. –—-]*(?:to )?\d*\s*(?:credits?|units?))|"
    r"但是|但(?=不|要|只)|并(?=排除|加入)",
    re.IGNORECASE,
)


class SubjectError(ValueError):
    pass


def _command(clause):
    text = re.sub(
        r"^(?:please\s+|i(?:['’]d like| would like| want)(?: to)?\s+|i\s+|请|我(?:希望|要)?|我希望)",
        "",
        clause.strip().replace("’", "'"),
        flags=re.IGNORECASE,
    ).strip()
    # A scope label can precede the action in Chinese, e.g. “院系选 CS 和 INFO”.
    text = re.sub(r"^(?:院系|学科)(?:选择|选|设为|改为)", "改为", text)
    if _CLEAR.fullmatch(text):
        return "clear", "", True
    action, explicit = "add", False
    for op, pattern in _COMMANDS:
        match = re.match(r"(?:" + pattern + r")(?!(?<=[a-záéíóúñ])[a-záéíóúñ])\s*", text, re.IGNORECASE)
        if match:
            action, text = op, text[match.end() :].strip()
            break
    # Keep ordinary prose intact when it does not match this whole-list grammar.
    prefix = re.match(
        r"(?:(?:the|los|las)\s+)?("
        + _SUBJECT_NOUN
        + r"|"
        + _COURSE_NOUN
        + r")(?![a-z])(?:\s+(?:in|from|of|de))?\s*[:：]?\s*",
        text,
        re.IGNORECASE,
    )
    if prefix:
        explicit = bool(re.fullmatch(_SUBJECT_NOUN, prefix[1], re.IGNORECASE))
        text = text[prefix.end() :]
    suffix = re.search(
        r"(?:的|\s+)?(" + _SUBJECT_NOUN + r"|" + _COURSE_NOUN + r")(?:\s+please)?$", text, re.IGNORECASE
    )
    if suffix:
        explicit |= bool(re.fullmatch(_SUBJECT_NOUN, suffix[1], re.IGNORECASE))
        text = text[: suffix.start()]
    text = text.strip(" .:：")
    if (
        not text
        or len(text) > 160
        or re.search(
            r"\d|\b(?:major|student|want|need|like|interested|credits?|"
            r"prefer|must|free|hours?|took|completed|not|study|soy|estudiante)\b|"
            r"专业|学生|感兴趣|学分|喜欢|周[一二三四五六日]|已经|修过|不想|不要",
            text,
            re.IGNORECASE,
        )
    ):
        return None
    return action, text, explicit


def _resolve(text, names):
    codes = []
    rest = text.casefold()
    while rest:
        # A whole name can itself contain a conjunction, as in Electrical and Computer Engineering.
        for name in names:
            if rest.startswith(name):
                tail = rest[len(name) :]
                join = _JOIN.match(tail)
                if not tail or join:
                    codes.append(names[name])
                    rest = tail[join.end() :] if join else ""
                    break
        else:
            return None
    return codes


def _scope_only_names(message, aliases, matched):
    """A department may also be a topic when the student separately expresses interest in it."""
    topics = re.findall(
        r"(?:\binterested in |\binterests? (?:is|are) |\bi (?:also |really )?(?:like|love) |"
        r"喜欢|兴趣是|me (?:gusta|interesa) )([^,;.!?，；。！？]+)|(?:我对|也对)([^,;.!?，；。！？]+?)感兴趣",
        message.casefold(),
    )
    interest_text = " ".join(left or right for left, right in topics)
    for name, code in aliases.items():
        if code not in matched:
            continue
        token = re.escape(name)
        if name.isascii():
            token = r"(?<![a-z])" + token + r"(?![a-z])"
        if re.search(token, interest_text):
            matched = matched - {code}
    return {name for name, code in aliases.items() if code in matched}


def requested_subjects(message, original, term):
    commands = [cmd for part in _CLAUSE.split(message) if (cmd := _command(part))]
    if not commands:
        return original, set()
    matched = set()
    selected = list(original)
    names = None
    for action, text, explicit in commands:
        if action == "clear":
            selected = []
            continue
        if names is None:
            try:
                rows = catalog.published_subjects(term)["subjects"]
            except ValueError:
                if explicit or re.fullmatch(r"[A-Z]{2,8}", text):
                    raise SubjectError("SUBJECT_DIRECTORY_UNAVAILABLE") from None
                continue
            aliases = {
                name.casefold(): row["code"]
                for row in rows
                for name in (row["code"], row["name"], *ALIASES.get(row["code"], ()))
            }
            names = dict(sorted(aliases.items(), key=lambda item: -len(item[0])))
        codes = _resolve(text, names)
        if not codes:
            if explicit:
                raise SubjectError("SUBJECT_UNKNOWN")
            continue
        matched.update(codes)
        if action == "remove":
            selected = [code for code in selected if code not in codes]
        elif action == "replace":
            selected = list(dict.fromkeys(codes))
        else:
            selected = list(dict.fromkeys([*selected, *codes]))
    if len(selected) > catalog.MAX_SUBJECTS:
        raise SubjectError("SUBJECT_LIMIT")
    return selected, _scope_only_names(message, names or {}, matched)
