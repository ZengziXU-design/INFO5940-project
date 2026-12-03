"""Resolve an explicitly requested subject list against the published term directory."""

import re

from coursecompass.data import catalog
from coursecompass.i18n import subject_language as grammar
from coursecompass.i18n.subject_language import ALIASES


class SubjectError(ValueError):
    pass


def _resolve(text, names):
    codes = []
    rest = text.casefold()
    while rest:
        # A whole name can itself contain a conjunction, as in Electrical and Computer Engineering.
        for name in names:
            if rest.startswith(name):
                tail = rest[len(name) :]
                join = grammar.LIST_JOIN.match(tail)
                if not tail or join:
                    codes.append(names[name])
                    rest = tail[join.end() :] if join else ""
                    break
        else:
            return None
    return codes


def requested_subjects(message, original, term):
    commands = [cmd for part in grammar.CLAUSES.split(message) if (cmd := grammar.command(part))]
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
    return selected, grammar.scope_only_names(message, names or {}, matched)
