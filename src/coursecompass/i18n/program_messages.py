"""Choose messages for official program requirements by explicit language."""

from coursecompass.i18n.program_messages_en import MESSAGES as ENGLISH
from coursecompass.i18n.program_messages_es import MESSAGES as SPANISH
from coursecompass.i18n.program_messages_zh import MESSAGES as CHINESE

CATALOGS = {"en": ENGLISH, "zh": CHINESE, "es": SPANISH}


def text(key, lang, **values):
    return CATALOGS.get(lang, ENGLISH)[key].format(**values)
