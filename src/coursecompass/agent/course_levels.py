"""Read explicitly stated Cornell course-number ranges independently of the chat provider."""

import re
import unicodedata

from coursecompass.domain import Profile


class CourseLevelRangeError(ValueError):
    def __init__(self):
        super().__init__("COURSE_LEVEL_RANGE_INVALID")


# A number such as 5000 is exact unless used as a band ("5000-level", "5000s" or "5xxx").
_NUMBER = r"(?<![a-z0-9])(?:[1-9][0-9]{3}|[1-9](?:xxx|k))(?![0-9])"
_BAND = r"(?:[ -]?levels?\b|\s*(?:级别|级|档)|s\b)"
_LEVEL_NOUN = r"(?:\b(?:course|class)[ -]?(?:levels?|numbers?)\b|\blevels?\b|\bnivel(?:es)?\b|(?:课程|课号|科目)?(?:编号|级别|等级)|课程号)"
_CLEAR = re.compile(
    r"\b(?:any|all) (?:course |class )?levels?\b|"
    r"\b(?:clear|reset|remove|drop|no|without) (?:my |the |a |any )?(?:course[ -]|class[ -])?(?:level|number)"
    r"(?: range| filter| preference| restriction| limit)?s?\b|"
    r"(?:不要限制|不限制|取消|清除|解除|重置|不限)(?:对)?(?:课程|课号)?(?:编号|级别|等级)(?:的)?(?:范围|偏好|要求|限制)?|"
    r"(?:课程)?(?:编号|级别|等级)(?:不限于任何范围|不限|不要限制|不限制|都可以|都行)|"
    r"\b(?:cualquier nivel|todos los niveles|sin (?:filtro|l[ií]mite|restricci[oó]n) de nivel)\b",
    re.IGNORECASE,
)
_HARD = re.compile(r"\b(?:only|just|must|required|mandatory|strict(?:ly)?|exclusively|limit to|restrict to|"
                   r"solo|sólo|solamente|únicamente|obligatori[oa])\b|只(?:想)?(?:选|要|看|上|修)|必须|限于|仅(?:限|选|要)", re.IGNORECASE)
_SOFT = re.compile(r"\b(?:prefer\w*|ideally|prioriti[sz]e|favor|prefiero|preferencia|prioriza\w*)\b|优先|尽量|最好|偏好|更喜欢", re.IGNORECASE)
_CLAUSES = re.compile(r"([,，;；。!?！？\n]|\.(?=\s|$)|\s+and\s+(?=(?:I |keep |pin |avoid |no classes))|"
                      r"\s+and\s+(?=(?:only|prefer|now prefer|want|require|at most|at least|above|below|under|no higher)\b)|"
                      r"\s+y\s+(?=(?:quiero |necesito |mant[eé]n |como m[aá]ximo|al menos))|并且|而且|同时)", re.IGNORECASE)
_UNIT = re.compile(r"\s*(?:credits?|cr[eé]ditos?|hours?|students?|dollars?|学分|小时|美元|元|人)", re.IGNORECASE)
_CHINESE_THOUSANDS = dict(zip("一二两三四五六七八九", "1223456789", strict=True))


def _atom(name):
    return rf"(?:\bnivel(?:es)?\s+)?(?P<{name}>{_NUMBER})(?P<{name}_band>{_BAND})?"


_A, _B = _atom("a"), _atom("b")
_RANGE = re.compile(
    rf"(?:(?:between|entre)\s+(?:los\s+)?{_A}\s*(?:and|y)\s*{_B})", re.IGNORECASE
)
_SPAN = re.compile(
    rf"{_A}\s*(?:[-–—~～至到]|\bto\b|\bthrough\b|\bhasta\b|\bal?\b|"
    rf"\band\s+at\s+most\b)\s*{_B}", re.IGNORECASE
)
_SUFFIX = re.compile(
    rf"{_A}\s*(?P<op>\+|及?(?:以上|以下)|(?:及)?以内|或(?:更高|更低)|加(?:以上)?|"
    r"(?:and|or) (?:above|higher|up|over|below|lower|under)\b|"
    r"(?:o|y) (?:m[aá]s|superior(?:es)?|inferior(?:es)?|menos)\b|en adelante\b)", re.IGNORECASE
)
_PREFIX = re.compile(
    rf"(?P<op>at least|at most|up to|no higher than|below|under|above|over|"
    rf"al menos|como m[aá]ximo|inferior a|superior a|a partir (?:del nivel|de)|"
    rf"不(?:高于|大于|超过|多于|低于|小于|少于)|不得超过|至少|最低|最多|至多|最高|低于|小于|高于|大于|[<>]=?|[≥≤])\s*{_A}", re.IGNORECASE
)
_SINGLE = re.compile(_A, re.IGNORECASE)
_CUES = re.compile(r"\b(?:courses?|classes|cursos?|asignaturas?)\b|课程|选课|想修|只修|选修|想选|的课")
_CONTEXT = re.compile(_LEVEL_NOUN, re.IGNORECASE)
_BAND_CUE = re.compile(r"\blevels?\b|\bnivel(?:es)?\b|级", re.IGNORECASE)
_ASKING = re.compile(
    r"\b(?:what|which|why|who|whether|am I eligible|can (?:I|undergraduates|students)|may I|should I|how\b|"
    r"are (?:there|there any|students|undergraduates|graduates)|puedo|pueden|qu[eé]|es posible)\b|"
    r"能否|能不能|可否|可不可以|是否|能(?:选|修|上)|什么(?:是|意思)|可以.{0,36}[吗么]|能.{0,36}吗", re.IGNORECASE
)
_HISTORY = re.compile(r"\b(?:completed|previously took|have taken|already took|took|last semester|already passed|"
                      r"he cursado|ya curs[eé]|ya tom[eé]|ya aprob[eé])\b|修过|学过|上过|已修|去年上|以前修", re.IGNORECASE)
_NEGATED = re.compile(r"\b(?:avoid|exclude|do not want|don['’]t want|no quiero|evit[ao]r?|no (?:(?:courses?|classes|cursos?)\b|(?=[1-9])))\b|不想|不要(?:选|修|上)?|不选|排除", re.IGNORECASE)

# Leftover planning scaffolding does not go to the model as a new instruction.
_FILLER = re.compile(
    r"\b(?:i|would|just|is|are|set|limit|strict|requirement|restrict|i'd|i’d|like|want|need|to|prefer|preferred|preferably|please|only|must|strictly|"
    r"select|show|take|include|choose|favor|prioriti[sz]e|my|the|a|an|of|in|at|from|with|"
    r"course[s]?|class(?:es)?|numbers?|numbered|levels?|range|between|and|through|or|"
    r"yo|quiero|prefiero|solo|sólo|solamente|únicamente|cursar|tomar|ver|cursos?|asignaturas?|"
    r"de|del|el|los|las|al|nivel(?:es)?|entre|y|por|favor)\b|"
    r"我|请|希望|想要|优先|课程|只想|必须|安排|选择|偏好|课号|编号|范围|尽量|最好|等级|级别|"
    r"设为|改为|改成|限定|推荐|只|选|看|修|上|要|的|课|从|在|加|级|及|且|仅|以内|以上|以下|"
    r"[\s.:：,，;；!！?？/()（）-]+", re.IGNORECASE
)


def _normalize(clause):
    text = unicodedata.normalize("NFKC", clause)
    return re.sub(r"([一二两三四五六七八九])千(?![零一二三四五六七八九十百])",
                  lambda m: _CHINESE_THOUSANDS[m[1]] + "000", text)


def _bounds(match, name, band_context=False):
    token = match[name].lower()
    base = int(token.replace("xxx", "000").replace("k", "000"))
    band = base % 1000 == 0 and (band_context or match[name + "_band"] or token.endswith(("xxx", "k")))
    return base, base + 999 if band else base


def _range_in(clause):
    context = _CONTEXT.search(clause)
    band_context = bool(_BAND_CUE.search(clause))
    for pattern in (_RANGE, _SPAN, _SUFFIX, _PREFIX, _SINGLE):
        for hit in pattern.finditer(clause):
            if _UNIT.match(clause[hit.end():]):
                continue
            rest = clause[:hit.start()] + " " + clause[hit.end():]
            a, top = _bounds(hit, "a", band_context)
            if hit["a"].lower().endswith("k") and not (context or _CUES.search(clause)):
                continue
            if not (context or hit["a_band"] or _CUES.search(clause) or not _FILLER.sub("", rest).strip()):
                continue
            if pattern in (_RANGE, _SPAN):
                # A stated course *number* is exact. A stated level/band ends in 999.
                b, maximum = _bounds(hit, "b", band_context)
                if not context and not _CUES.search(clause) and 1900 <= a <= 2100 and 1900 <= b <= 2100:
                    continue  # A bare academic year is not a course range.
                if b < a:
                    raise CourseLevelRangeError()
                minimum = a
            elif pattern is _SINGLE:
                # "Keep INFO 5940" and "I want CS 5000" are course selections.
                # A single numeric band needs a level marker directly adjacent to it.
                prefix = clause[:hit.start()]
                if not (hit["a_band"] or hit["a"].lower().endswith(("xxx", "k"))
                        or re.search(r"(?:level(?:s)?|niveles?|nivel|课程(?:编号|级别|等级)|课号)\s*[:：]?\s*$", prefix, re.IGNORECASE)
                        or re.match(r"nivel(?:es)?\s", hit[0], re.IGNORECASE)):
                    continue
                minimum, maximum = a, top
            else:
                op = hit["op"].lower()
                if op in {"below", "under", "inferior a", "低于", "小于", "<"}:
                    minimum, maximum = None, a - 1
                elif op in {"above", "over", "superior a", "高于", "大于", ">"}:
                    minimum, maximum = top + 1, None
                elif re.search(r"most|up to|no higher|ximo|below|lower|under|inferior|menos|更低|以下|以内|最高|最多|至多|不(?:高于|大于|多于|超过)|不得超过|≤|<=", op):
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
    grouped_numbers = re.sub(r"(?<!\d)([1-9])[,，](\d{3})(?!\d)", r"\1\2", message)
    parts = _CLAUSES.split(grouped_numbers)
    previous = None
    for index in range(0, len(parts), 2):
        clause = _normalize(parts[index])
        if _ASKING.search(clause) or _HISTORY.search(clause):
            continue
        clear = _CLEAR.search(clause)
        if clear:
            minimum, maximum, mode = None, None, "prefer"
            rest = clause[:clear.start()] + " " + clause[clear.end():]
        else:
            bounds = _range_in(clause)
            if not bounds:
                continue
            minimum, maximum, rest = bounds
            hard, soft = _HARD.search(clause), _SOFT.search(clause)
            mode = "only" if hard and not soft else "prefer"
            if _NEGATED.search(clause):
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
        parts[index] = rest if _FILLER.sub("", rest).strip() else ""
    if draft is profile:
        return profile, message
    remaining = [i for i in range(0, len(parts), 2) if parts[i].strip()]
    return draft, "".join((parts[i - 1] if pos else "") + parts[i] for pos, i in enumerate(remaining)).strip()


def extract_course_levels(message: str, profile: Profile) -> Profile:
    return read_course_levels(message, profile)[0]
