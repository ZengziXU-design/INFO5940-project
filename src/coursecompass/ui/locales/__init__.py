"""Languages offered by the planner and localized recognition vocabulary."""

LANGUAGES = {"en": "English", "zh": "简体中文", "es": "Español"}
FRIDAY_TERMS = ("friday", "周五", "星期五", "금요일", "金曜", "शुक्रवार", "viernes")
REVIEW_TERMS = ("review", "rating", "评价")


LIST_INPUT_PATTERN = r"[,，;；\n]+"


def list_separator(language):
    return "，" if language == "zh" else ", "
