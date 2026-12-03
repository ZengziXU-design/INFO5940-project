"""Grammar for questions about degree rules and separately stated personal requests."""

CREDIT_WORD = r"credits?|credit hours?|学分|學分|créditos?"
CREDIT_INQUIRY = (
    r"how many|how much|what (?:is|are) (?:the |my )?(?:minimum|maximum|credit|course load)|look up|official|minimum required|"
    r"(?:degree|program|college) require|according to|do i (?:need|have) to|degree requirements?|credit requirements?|"
    r"(?:项目|专业|学位|学院).{0,35}(?:需要|要求|规定).{0,12}学分(?:吗|么|[?？])|"
    r"多少|学分(?:要求|规定)|要求的学分|查(?:一下|询)?|需要几|至少几|cuánt[oa]s?|requisitos?|consulta"
)
DEGREE_REQUIREMENTS = r"graduation requirements|degree requirements|program requirements|毕业要求|学位要求|项目要求|requisitos de graduación"
PLANNING_INTENT = (
    r"学分|credits?|curso|课程|classes|schedule|周五|friday|推荐|想选|加上|排除|"
    r"\b(?:add|remove|show|suggest|recommend|prefer|take|schedule|avoid|drop)\b"
)
CAMPUS_OR_COLLEGE = (
    r"(?:the |in |at |在)?(?:ithaca(?: campus)?|伊萨卡|伊萨卡校区|cornell tech|nyc|纽约(?:校区)?|"
    r"a&s|arts (?:and|&) sciences|文理学院|cals|(?:college of )?engineering|工学院|工程学院)"
)
COLLEGES = (
    ("arts and sciences", r"arts\s*(?:&|and)\s*sciences|\ba\s*&\s*s\b|文理学院"),
    ("agriculture and life sciences", r"agriculture and life sciences|\bcals\b|农业与生命科学学院"),
    ("engineering", r"college of engineering|engineering college|^engineering$|工学院|工程学院"),
)
NAMED_PROGRAM = (
    r"(?:degree (?:in|for)|program (?:in|for)|masters?['’]?s? in|doctorate in)\s+([A-Za-z][A-Za-z &-]{2,64})",
    r"(?:for|about|of)\s+(?:a |the )?([A-Za-z][A-Za-z &-]{2,55}?)\s+(?:program|master['’]?s?|m\.?eng|ph\.?d|m\.?s|b\.?a|b\.?s)\b",
    r"(?:想查|查一下|查询|请查|想知道|请问|了解)(?:一下)?(?:康奈尔(?:大学)?的?)?([\u4e00-\u9fff]{2,18}?)(?:专业|硕士|本科|博士)",
    r"^([\u4e00-\u9fff]{2,12}?)(?:专业|硕士|本科|博士)(?:项目|每学期|要求)",
)
GENERIC_PROGRAM_NAMES = {"my", "my own", "this", "the", "our", "that", "我的", "这个", "我的这个", "我所学的"}
QUESTION_CLAUSES = (
    r"[;；。!?！？]|\.\s+(?=how |what |does |do |can |look |check |cuánt)|"
    r"[,，]\s*(?=(?:but |how |what |请|我想查|想查|想知道|请问|另外|cuánt))"
)
TECH_CAMPUS = r"cornell tech|nyc|new york city|纽约"
ITHACA_CAMPUS = r"ithaca|伊萨卡|伊萨佳"

PLANNING_CLAUSES = (
    r"(?<=[.!?])\s+|(?<=[。！？;；])|[,，]\s*(?=I |my |only |prefer |我|只选|优先|quiero|prefiero|mi )"
)
PERSONAL_REQUEST = (
    r"(?:i (?:want|need|prefer|plan)\b|i['’]d like|my (?:goal|target)\b|"
    r"prefer |only (?:show|include|select) |我(?:想修|想选|计划|希望|要修|打算)|(?:我)?(?:只选|优先)|"
    r"quiero |prefiero |(?:mi meta|mi objetivo) )"
)
POLICY_QUESTION = r"[?？]|\b(?:whether|if|know|check|find out)\b|是否|如果|查询|知道"

SENTENCE_ENDINGS = ".。!！"
