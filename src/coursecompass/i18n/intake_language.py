"""Conversation vocabulary for credits, scheduling preferences and privacy screening."""

import re

DAYS = [
    r"\bmon(?:day)?s?\b|(?:周|星期|礼拜)一",
    r"\btue(?:s(?:day)?)?s?\b|(?:周|星期|礼拜)二",
    r"\bwed(?:nesday)?s?\b|(?:周|星期|礼拜)三",
    r"\bthu(?:rs(?:day)?)?s?\b|(?:周|星期|礼拜)四",
    r"\bfri(?:day)?s?\b|(?:周|星期|礼拜)五",
    r"\bsat(?:urday)?s?\b|(?:周|星期|礼拜)六",
    r"\bsun(?:day)?s?\b|(?:周|星期|礼拜)[日天]",
]
DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
HARD = r"\bno (?:mon|tue|wed|thu|fri|sat|sun)\w* classes|\b(?:must|required?|requirement|mandatory|strict|cannot|can't|unavailable|never|absolutely|hard|no classes)\b|必须|一定|硬性|不能|绝对|不上课|没法|没有时间"
SOFT = r"\b(?:prefer\w*|ideally|optional|flexible|soft)\b|尽量|最好|偏好|优先|可以商量"
WEIGHTS = {
    "interest": r"interest|兴趣",
    "relevance": r"relevance|相关性",
    "teaching": r"teaching|教学",
    "workload": r"workload|工作量|课业负担",
    "difficulty": r"difficulty|难度",
    "convenience": r"convenience|便利",
}

CREDIT_UNIT = re.compile(r"\b(?:credits?|créditos?|units?)\b|学分|學分", re.IGNORECASE)
WRITTEN_NUMBER = re.compile(
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
    r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|uno|dos|tres|cuatro|cinco|seis|"
    r"siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci\w+|veint\w+)\b|[〇零一二两三四五六七八九十百]",
    re.IGNORECASE,
)
SHORT_CREDIT_ANSWER = re.compile(
    r"(?:(?:i (?:want|need|would like)|i['’]d like|quiero|necesito|我想要?|我希望)\s*)?"
    r"(?:(?:between|at least|at most|exactly|entre|至少|最多|正好)\s*)?"
    r"\d+(?:\.\d+)?(?:\s*(?:[-–—~至到]|to|and|y|a)\s*\d+(?:\.\d+)?)?[.。!！]?",
    re.IGNORECASE,
)


CREDIT_RANGE = r"(\d{1,2}(?:\.\d+)?)\s*(?:[-–—~至到]|to)\s*(\d{1,2}(?:\.\d+)?)\s*(?:credits?|学分)"
CREDIT_AMOUNT = r"(?:(at least|at most|exactly|minimum|maximum|至少|最多|正好)\s*)?(\d{1,2}(?:\.\d+)?)\s*(?:credits?|学分)"
MIN_QUALIFIERS = ("at least", "minimum", "至少")
MAX_QUALIFIERS = ("at most", "maximum", "最多")
UNPIN = r"unpin|取消固定|解除固定"
EXCLUDE = r"exclude|avoid|do not take|don't take|不选|排除|不想选"
COMPLETED = r"completed|already took|修过|已修"
ELIGIBLE = r"eligible|meet.*prereq|满足先修"
PIN = r"\bkeep\b|\bpin\b|\brequired?\b|must take|固定|保留|必修|必须选"
ALLOW_CLASSES = r"can attend|allow classes|可以上课|取消限制"
HOURS = r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|小时)"
WEIGHT_VALUE = r"\s*(?:weight|权重)?\s*[:=：]?\s*(\d+(?:\.\d+)?)\s*%?"
LOWER_WORKLOAD = r"(?:less|lower|reduce|lighter|manageable).{0,14}(?:workload|load)|(?:workload).{0,10}(?:lower|lighter)|降低.{0,5}(?:工作量|负担)|减轻.{0,5}负担|轻松"
INTEREST = r"(?:interested in|interest in|i like|我喜欢|我对|我的兴趣是)\s*([^.,;，。；]{1,75})"
INTEREST_SUFFIX = "感兴趣"
GOAL = r"(?:career goal is|research goal is|my goal is|职业目标是|研究目标是)\s*([^.,;，。；]{1,75})"
EARLIEST_TIME = r"(?:no classes before|can't attend before|不能早于)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?"
POLITE_ENDING = r"[,，]?\s*(?:please|por favor|谢谢)[.。!！]?$"
TRANSCRIPT_MARKERS = (
    r"unofficial transcript|official transcript|student id|cumulative gpa|成绩单|学号|成績証明書|学籍番号|"
    r"성적표|성적증명서|학번|expediente académico|certificado de notas|matrícula estudiantil|"
    r"अंकतालिका|अंकपत्र|छात्र पहचान संख्या"
)


# These broad student terms share a meaning across the interface languages.
# More specific requests (for example, analog IC design) retain their qualifiers.
IC_DESIGN_GOAL = re.compile(
    r"(?:(?:我想|希望|想要|想)?\s*(?:攻读|学习|研究|从事|选修?|修|找)?\s*(?:ic|芯片|集成电路)\s*设计"
    r"(?:\s*(?:相关|方向)(?:的)?(?:课程|课)?|\s*(?:课程|课))?"
    r"|(?:(?:i (?:want|would like) (?:to take )?)?(?:courses? (?:related to|in|on) )?)"
    r"(?:ic|integrated[- ]circuit|chip) design(?: courses?)?"
    r"|diseño de (?:chips|circuitos integrados))",
    re.IGNORECASE,
)
IC_DESIGN_EVIDENCE = re.compile(
    r"\b(?:(?:ic|chip|integrated circuit|vlsi|asic) design"
    r"|design (?:of|for) (?:integrated circuits|chips|asics))\b"
)

PLANNING_CLAUSES = r"[,，。;；.!！？?\n]|\s+and\s+(?=(?:must |keep |drop |exclude |pin |no ))"
