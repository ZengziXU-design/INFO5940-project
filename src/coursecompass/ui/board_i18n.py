"""Localize planner controls and deterministic planner messages, preserving quoted roster facts."""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path
from string import Formatter

from coursecompass.ui.locales import LANGUAGES

LOCALES = tuple(LANGUAGES)
DAY_KEYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@cache
def _catalog(locale):
    path = Path(__file__).with_name("locales") / f"board.{locale}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def label(locale, template, **values):
    catalog = _catalog(locale if locale in LOCALES else "en")
    return catalog[template].format(**values)


def weekdays(locale="en"):
    return tuple(label(locale, key) for key in DAY_KEYS)


@cache
def _message_patterns():
    """Compile templates once for the English diagnostics returned by the scheduling API."""
    patterns = []
    for template in _catalog("en"):
        if "{" not in template:
            continue
        parts = []
        for prefix, field, _, _ in Formatter().parse(template):
            parts.append(re.escape(prefix))
            if field is not None:
                parts.append(f"(?P<{field}>.+?)")
        patterns.append((re.compile("".join(parts)), template))
    return patterns


def localize_reason(text, locale="en"):
    if not text:
        return text
    catalog = _catalog(locale if locale in LOCALES else "en")
    if text in catalog:
        return catalog[text]
    for pattern, template in _message_patterns():
        match = pattern.fullmatch(text)
        if match:
            values = match.groupdict()
            if "reason" in values:
                values["reason"] = localize_reason(values["reason"], locale)
            return catalog[template].format(**values)
    return text


def explanation_lines(text, locale):
    # Intake.explain produces one provider line, followed by topics and original cited facts.
    # Localize our metadata without replacing any text inside an attributed fact.
    lines = []
    old_separator = " \N{MIDDLE DOT} "
    for line in text.splitlines():
        if line.endswith(old_separator + "evidence selection"):
            provider = line.removesuffix(old_separator + "evidence selection")
            vendor, sep, model = provider.partition(old_separator)
            provider = f"{vendor} ({model})" if sep else vendor
            line = f"Evidence selected by {provider}"
        identifier, separator, value = line.partition(": ")
        if separator and identifier in {"Official course description", "Published eligibility text"}:
            fact, sep, source = value.rpartition(old_separator)
            if sep and (source.startswith(("https://", "http://")) or source == "CourseCompass classroom fixture"):
                value = f"{fact}\n{source}"
            lines.append(f"{label(locale, identifier)}: {value}")
        else:
            lines.append(localize_reason(line, locale))
    return "\n".join(lines)
