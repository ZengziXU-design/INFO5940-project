"""Course number vocabulary, range expressions and qualifiers across supported languages."""

import re
import unicodedata

# A number such as 5000 is exact unless used as a band ("5000-level", "5000s" or "5xxx").
_NUMBER = r"(?<![a-z0-9])(?:[1-9][0-9]{3}|[1-9](?:xxx|k))(?![0-9])"
_BAND = r"(?:[ -]?levels?\b|\s*(?:级别|级|档)|s\b)"
_LEVEL_NOUN = r"(?:\b(?:course|class)[ -]?(?:levels?|numbers?)\b|\blevels?\b|\bnivel(?:es)?\b|(?:课程|课号|科目)?(?:编号|级别|等级)|课程号)"
CLEAR = re.compile(
    r"\b(?:any|all) (?:course |class )?levels?\b|"
    r"\b(?:clear|reset|remove|drop|no|without) (?:my |the |a |any )?(?:course[ -]|class[ -])?(?:level|number)"
    r"(?: range| filter| preference| restriction| limit)?s?\b|"
    r"(?:不要限制|不限制|取消|清除|解除|重置|不限)(?:对)?(?:课程|课号)?(?:编号|级别|等级)(?:的)?(?:范围|偏好|要求|限制)?|"
    r"(?:课程)?(?:编号|级别|等级)(?:不限于任何范围|不限|不要限制|不限制|都可以|都行)|"
    r"\b(?:cualquier nivel|todos los niveles|sin (?:filtro|l[ií]mite|restricci[oó]n) de nivel)\b",
    re.IGNORECASE,
)
HARD = re.compile(
    r"\b(?:only|just|must|required|mandatory|strict(?:ly)?|exclusively|limit to|restrict to|"
    r"solo|sólo|solamente|únicamente|obligatori[oa])\b|只(?:想)?(?:选|要|看|上|修)|必须|限于|仅(?:限|选|要)",
    re.IGNORECASE,
)
SOFT = re.compile(
    r"\b(?:prefer\w*|ideally|prioriti[sz]e|favor|prefiero|preferencia|prioriza\w*)\b|优先|尽量|最好|偏好|更喜欢",
    re.IGNORECASE,
)
CLAUSES = re.compile(
    r"([,，;；。!?！？\n]|\.(?=\s|$)|\s+and\s+(?=(?:I |keep |pin |avoid |no classes))|"
    r"\s+and\s+(?=(?:only|prefer|now prefer|want|require|at most|at least|above|below|under|no higher)\b)|"
    r"\s+y\s+(?=(?:quiero |necesito |mant[eé]n |como m[aá]ximo|al menos))|并且|而且|同时)",
    re.IGNORECASE,
)
UNIT = re.compile(
    r"\s*(?:credits?|cr[eé]ditos?|hours?|students?|dollars?|学分|小时|美元|元|人)", re.IGNORECASE
)
_CHINESE_THOUSANDS = dict(zip("一二两三四五六七八九", "1223456789", strict=True))


def _atom(name):
    return rf"(?:\bnivel(?:es)?\s+)?(?P<{name}>{_NUMBER})(?P<{name}_band>{_BAND})?"


_A, _B = _atom("a"), _atom("b")
RANGE = re.compile(rf"(?:(?:between|entre)\s+(?:los\s+)?{_A}\s*(?:and|y)\s*{_B})", re.IGNORECASE)
SPAN = re.compile(
    rf"{_A}\s*(?:[-–—~～至到]|\bto\b|\bthrough\b|\bhasta\b|\bal?\b|"
    rf"\band\s+at\s+most\b)\s*{_B}",
    re.IGNORECASE,
)
SUFFIX = re.compile(
    rf"{_A}\s*(?P<op>\+|及?(?:以上|以下)|(?:及)?以内|或(?:更高|更低)|加(?:以上)?|"
    r"(?:and|or) (?:above|higher|up|over|below|lower|under)\b|"
    r"(?:o|y) (?:m[aá]s|superior(?:es)?|inferior(?:es)?|menos)\b|en adelante\b)",
    re.IGNORECASE,
)
PREFIX = re.compile(
    rf"(?P<op>at least|at most|up to|no higher than|below|under|above|over|"
    rf"al menos|como m[aá]ximo|inferior a|superior a|a partir (?:del nivel|de)|"
    rf"不(?:高于|大于|超过|多于|低于|小于|少于)|不得超过|至少|最低|最多|至多|最高|低于|小于|高于|大于|[<>]=?|[≥≤])\s*{_A}",
    re.IGNORECASE,
)
SINGLE = re.compile(_A, re.IGNORECASE)
CUES = re.compile(r"\b(?:courses?|classes|cursos?|asignaturas?)\b|课程|选课|想修|只修|选修|想选|的课")
CONTEXT = re.compile(_LEVEL_NOUN, re.IGNORECASE)
BAND_CUE = re.compile(r"\blevels?\b|\bnivel(?:es)?\b|级", re.IGNORECASE)
ASKING = re.compile(
    r"\b(?:what|which|why|who|whether|am I eligible|can (?:I|undergraduates|students)|may I|should I|how\b|"
    r"are (?:there|there any|students|undergraduates|graduates)|puedo|pueden|qu[eé]|es posible)\b|"
    r"能否|能不能|可否|可不可以|是否|能(?:选|修|上)|什么(?:是|意思)|可以.{0,36}[吗么]|能.{0,36}吗",
    re.IGNORECASE,
)
HISTORY = re.compile(
    r"\b(?:completed|previously took|have taken|already took|took|last semester|already passed|"
    r"he cursado|ya curs[eé]|ya tom[eé]|ya aprob[eé])\b|修过|学过|上过|已修|去年上|以前修",
    re.IGNORECASE,
)
NEGATED = re.compile(
    r"\b(?:avoid|exclude|do not want|don['’]t want|no quiero|evit[ao]r?|no (?:(?:courses?|classes|cursos?)\b|(?=[1-9])))\b|不想|不要(?:选|修|上)?|不选|排除",
    re.IGNORECASE,
)

# Leftover planning scaffolding does not go to the model as a new instruction.
FILLER = re.compile(
    r"\b(?:i|would|just|is|are|set|limit|strict|requirement|restrict|i'd|i’d|like|want|need|to|prefer|preferred|preferably|please|only|must|strictly|"
    r"select|show|take|include|choose|favor|prioriti[sz]e|my|the|a|an|of|in|at|from|with|"
    r"course[s]?|class(?:es)?|numbers?|numbered|levels?|range|between|and|through|or|"
    r"yo|quiero|prefiero|solo|sólo|solamente|únicamente|cursar|tomar|ver|cursos?|asignaturas?|"
    r"de|del|el|los|las|al|nivel(?:es)?|entre|y|por|favor)\b|"
    r"我|请|希望|想要|优先|课程|只想|必须|安排|选择|偏好|课号|编号|范围|尽量|最好|等级|级别|"
    r"设为|改为|改成|限定|推荐|只|选|看|修|上|要|的|课|从|在|加|级|及|且|仅|以内|以上|以下|"
    r"[\s.:：,，;；!！?？/()（）-]+",
    re.IGNORECASE,
)


def normalize(clause):
    text = unicodedata.normalize("NFKC", clause)
    return re.sub(
        r"([一二两三四五六七八九])千(?![零一二三四五六七八九十百])",
        lambda m: _CHINESE_THOUSANDS[m[1]] + "000",
        text,
    )


LEVEL_PREFIX = r"(?:level(?:s)?|niveles?|nivel|课程(?:编号|级别|等级)|课号)\s*[:：]?\s*$"
STRICT_UPPER = {"below", "under", "inferior a", "低于", "小于", "<"}
STRICT_LOWER = {"above", "over", "superior a", "高于", "大于", ">"}
INCLUSIVE_UPPER = r"most|up to|no higher|ximo|below|lower|under|inferior|menos|更低|以下|以内|最高|最多|至多|不(?:高于|大于|多于|超过)|不得超过|≤|<="

GROUPED_NUMBER = r"(?<!\d)([1-9])[,，](\d{3})(?!\d)"
