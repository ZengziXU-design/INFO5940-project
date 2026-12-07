"""Local CourseCompass planning interface. Run with Streamlit."""

from __future__ import annotations

import copy
import os
import re
import time
from datetime import datetime
from decimal import Decimal
from html import escape
from urllib.parse import quote, urlsplit

import httpx
import streamlit as st

from coursecompass.agent.academic import suggest_subject
from coursecompass.agent.intake import HOSTED_LABELS
from coursecompass.ui.board import (
    credit_label,
    display_credits,
    package_for,
    package_summary,
    show_board,
    show_read_only_timetable,
    time_label,
)
from coursecompass.ui.board_i18n import localize_reason, weekdays
from coursecompass.ui.completion import show_completion
from coursecompass.ui.i18n import tr
from coursecompass.ui.locales import FRIDAY_TERMS, LANGUAGES, LIST_INPUT_PATTERN, list_separator
from coursecompass.ui.styles import APP_CSS

API = os.environ.get("COURSECOMPASS_API_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")
WEIGHTS = {
    "interest": "Interests",
    "relevance": "Relevance to goals",
    "convenience": "Time convenience",
    "workload": "Workload",
    "difficulty": "Difficulty",
    "teaching": "Teaching quality",
}
MODEL_LABELS = {"cornell": "Course-provided GPT-4o", "live": "Use my OpenAI key"}
FRIDAY = re.compile("|".join(re.escape(term) for term in FRIDAY_TERMS), re.IGNORECASE)
DEFAULT_TERM = "SP27"
DEMO_EXAMPLE = "I'd like 12 to 15 credits. Keep DEMO 101. I'd like Fridays off."
DEGREE_LEVELS = {"undergraduate": "Undergraduate", "masters": "Master’s", "doctoral": "Doctoral"}
CAMPUSES = {"Ithaca": "Ithaca", "Cornell Tech": "Cornell Tech (New York City)"}
ACADEMIC_FIELDS = {"major": "Major or field of study", "degree_level": "Degree level", "degree_program": "Degree program", "college": "College or school", "campus": "Campus"}
SEASONS = {"FA": "Fall", "SP": "Spring", "SU": "Summer", "WI": "Winter"}


def locale():
    return st.session_state.get("language", "en")


def t(message, **values):
    return tr(locale(), message, **values)


def term_name(term, *, show_code=True):
    if re.fullmatch(r"(FA|SP|SU|WI)\d{2}", term):
        template = "{season} {year} ({term})" if show_code else "{season} {year}"
        return t(template, season=t(SEASONS[term[:2]]), year="20" + term[2:], term=term)
    return t("Classroom demo") if term == "DEMO" else term


PROVIDER_ERRORS = {
    "AI_CONNECTION_REQUIRED": "Connect an AI provider for this request. You can still enter your major and degree or look up Cornell program credits.",
    "SUBJECTS_REQUIRED": "Choose at least one subject.",
    "SUBJECT_LIMIT": "Choose up to four departments and try again.",
    "SUBJECT_DIRECTORY_UNAVAILABLE": "The department directory is unavailable for this term. Try again shortly.",
    "SUBJECT_UNKNOWN": "This subject is unavailable this term. Choose another subject.",
    "COURSE_LEVEL_RANGE_INVALID": "Enter course numbers from 1000 to 9999. The maximum must be at least the minimum.",
    "CREDIT_RANGE_REQUIRED": "Enter a minimum or maximum credit load before generating a timetable.",
    "OPENAI_KEY_REQUIRED": "Enter your OpenAI API key in AI settings.",
    "OPENAI_KEY_REJECTED": "OpenAI did not accept this key. Replace it in AI settings.",
    "OPENAI_QUOTA": "OpenAI reported a usage limit. Check your account quota or try again later.",
    "OPENAI_UNAVAILABLE": "OpenAI is unavailable. Please try again later.",
    "CORNELL_KEY_REJECTED": "Cornell did not accept the course key. Check your course connection.",
    "CORNELL_QUOTA": "Cornell AI reported a usage limit. Try again later.",
    "CORNELL_UNAVAILABLE": "Cornell AI is unavailable. Check your course connection and try again.",
}


def local_api():
    url = urlsplit(API)
    return (url.scheme in {"http", "https"} and url.hostname in {"127.0.0.1", "localhost", "::1"}
            and not url.username and not url.password and not url.query and not url.fragment)


def api(method, path, *, openai_key=None, **kwargs):
    # Send a tab's key only to the local backend and only for its selected OpenAI operation.
    body = kwargs.get("json", {})
    active = st.session_state.get("view", {}).get("model_mode")
    needs_key = (
        method == "POST" and path in {"/sessions", "/sessions/model"} and body.get("model_mode") == "live"
        or active == "live" and (method == "POST" and path == "/preferences/parse" and not body.get("reference_only")
                                 or method == "GET" and path.startswith("/courses/"))
    )
    if needs_key:
        key = openai_key if openai_key is not None else st.session_state.get("personal_openai_key")
        if key:
            if not local_api():
                raise httpx.RequestError("Personal keys require a local planning service.")
            kwargs["headers"] = {"X-CourseCompass-OpenAI-Key": key}
    with httpx.Client(timeout=httpx.Timeout(65, connect=5), trust_env=False) as client:
        response = client.request(method, API + path, **kwargs)
    response.raise_for_status()
    return response.json()


def describe_error(exc):
    if isinstance(exc, httpx.HTTPStatusError):
        try:
            detail = exc.response.json().get("detail")
            if isinstance(detail, str) and detail in PROVIDER_ERRORS:
                return t(PROVIDER_ERRORS[detail])
            # Provider errors must never display untrusted or credential-bearing diagnostics.
            if "X-CourseCompass-OpenAI-Key" not in exc.request.headers:
                if isinstance(detail, str):
                    if detail.startswith("Cornell roster unavailable for the requested scope."):
                        return t("The selected courses could not be loaded. Retry or choose another term.")
                    return display_copy(detail)
                if isinstance(detail, list):
                    return "; ".join(str(e.get("msg", t("Invalid field"))) for e in detail if isinstance(e, dict))
        except (ValueError, AttributeError):
            pass
        return t("The planning service returned HTTP {status}.", status=exc.response.status_code)
    return t("The planner is offline. Restart CourseCompass and try again.")


def set_view(view):
    previous = st.session_state.get("view")
    if (previous and view.get("source_mode") == "live" and previous["session_id"] == view["session_id"]
            and "subjects" in view and (view["subjects"] != previous.get("subjects")
            or view["snapshot"]["term"] != previous["snapshot"]["term"])):
        record_scope(view["snapshot"]["term"], view["subjects"])
    st.session_state.view = view
    return view


def mutate(path, *, openai_key=None, **fields):
    view = st.session_state.view
    body = {"session_id": view["session_id"], "revision": view["revision"], **fields}
    try:
        return set_view(api("POST", path, json=body, openai_key=openai_key))
    except httpx.HTTPError as exc:
        st.error(describe_error(exc))
        # A timeout may follow a server-side commit. Re-read before offering a retry.
        if isinstance(exc, httpx.RequestError) or exc.response.status_code == 409:
            try:
                set_view(api("GET", "/sessions/" + view["session_id"]))
            except httpx.HTTPError:
                pass
        return None


def published_terms():
    now = time.monotonic()
    if now >= st.session_state.get("terms_refresh_at", 0):
        try:
            terms = api("GET", "/terms")["terms"]
            if not terms:
                raise ValueError("Empty term directory")
            st.session_state.terms = terms
            st.session_state.terms_unavailable = False
            st.session_state.terms_refresh_at = now + 3600
        except (httpx.HTTPError, KeyError, ValueError):
            st.session_state.terms_unavailable = True
            st.session_state.terms_refresh_at = now + 60
    return st.session_state.get("terms", [])


def bookmarked_scope(term, subjects, default_term=DEFAULT_TERM):
    """Validate the public filters before passing them to the roster API."""
    term = term.upper()
    codes = list(dict.fromkeys(code.upper() for code in subjects))
    if (re.fullmatch(r"(?:SP|SU|FA|WI)[0-9]{2}", term) and len(codes) <= 4
            and all(re.fullmatch(r"[A-Z]{2,8}", code) for code in codes)):
        return term, codes
    return default_term, []


def record_scope(term, subjects, *, bookmark=True):
    st.session_state.active_subjects = list(subjects)
    st.session_state.sync_subject_picker = True
    st.session_state.selected = None
    st.session_state.detail = {}
    st.session_state.last_action = None
    st.session_state.pop("failed_scope", None)
    st.session_state.pop("scope_edited", None)
    if bookmark:
        if st.query_params.get("term") != term:
            st.query_params["term"] = term
        if not subjects and "subject" in st.query_params:
            del st.query_params["subject"]
        elif st.query_params.get_all("subject") != subjects:
            st.query_params["subject"] = list(subjects)


def new_session(source, model, term, subjects, *, bookmark=True):
    try:
        view = api(
            "POST",
            "/sessions",
            json={"source_mode": source, "model_mode": model, "term": term, "subjects": subjects},
        )
    except httpx.HTTPError as exc:
        st.error(describe_error(exc))
        st.session_state.failed_scope = (term, tuple(subjects))
        return False
    set_view(view)
    record_scope(term, view.get("subjects", subjects), bookmark=bookmark and source == "live")
    st.session_state.history = []
    st.session_state.pop("retry_message", None)
    st.session_state.planner_pane = "timetable" if view.get("schedule") else "conversation"
    return True


def words(value, uppercase=False):
    chunks = [entry.strip() for entry in re.split(LIST_INPUT_PATTERN, value) if entry.strip()]
    return list(dict.fromkeys(c.upper() if uppercase else c for c in chunks))


CONNECTION_MESSAGES = {
    "connected": "Cornell AI connected",
    "key_configured": "Cornell key configured. Your first message checks access.",
    "not_configured": "Cornell AI is not configured.",
    "tunnel_down": "The GitHub connection is down. Open your course Codespace, start its helper and reconnect.",
    "wrong_codespace": "Another Codespace is connected. Reconnect your course Codespace.",
    "missing_cli": "GitHub CLI is missing. Install it and sign in, then retry.",
    "invalid_config": "The configured Codespace name is invalid. Check your local settings.",
    "service_down": "The local planner is not responding.",
}


def connection_status(reconnect=False):
    if not reconnect and time.monotonic() - st.session_state.get("connection_checked_at", -100) < 10:
        return st.session_state.cornell_status
    try:
        if reconnect:
            data = api("POST", "/capabilities/cornell/reconnect", json={})
        else:
            data = api("GET", "/capabilities")
        result = data["cornell"]
        if not reconnect:
            st.session_state.launch_openai = data.get("openai", {}).get("configured", False)
    except (httpx.HTTPError, KeyError):
        result = {"reason": "service_down", "ready": False, "configured": False, "transport": "none"}
    st.session_state.cornell_status = result
    st.session_state.connection_checked_at = time.monotonic()
    return result


def connection_controls(view, status, masthead_indicator):
    if (view or {}).get("model_mode", "cornell") != "cornell":
        return
    copy = t(CONNECTION_MESSAGES.get(status["reason"], CONNECTION_MESSAGES["service_down"]))
    if status["ready"]:
        masthead_indicator.html(f'<span class="cc-connection">{escape(copy)}</span>')
        return
    with st.container(horizontal=True, vertical_alignment="center"):
        st.warning(copy + " " + t("Connect in model settings or plan manually."))
        if st.button(t("Reconnect Cornell AI"), key="reconnect_cornell"):
            connection_status(reconnect=True)
            st.rerun()


def model_ready(view):
    mode = view["model_mode"]
    if mode == "mock":
        return True
    if st.session_state.get("model_picker", mode) != mode:
        return False
    if mode == "cornell":
        return st.session_state.get("cornell_status", {}).get("ready", False)
    return mode == "live" and bool(st.session_state.get("personal_openai_key") or st.session_state.get("launch_openai"))


def forget_openai_key():
    st.session_state.pop("personal_openai_key", None)
    st.session_state.model_picker = "cornell"
    st.session_state.provider_changed = True


def take_key_input():
    st.session_state.submitted_openai_key = st.session_state.openai_key_entry.strip()
    st.session_state.openai_key_entry = ""


def provider_controls(view):
    if st.session_state.get("model_picker") not in MODEL_LABELS:
        st.session_state.model_picker = "live" if (view or {}).get("model_mode") == "live" else "cornell"
    model = st.radio(
        t("Conversation provider"), list(MODEL_LABELS), format_func={k: t(v) for k, v in MODEL_LABELS.items()}.__getitem__,
        horizontal=True, key="model_picker", on_change=lambda: st.session_state.update(provider_changed=True),
    )
    changed = st.session_state.pop("provider_changed", False)
    if model == "cornell":
        if not st.session_state.get("cornell_status", {}).get("ready"):
            st.info(t("On your Mac, open Connect-Cornell.command in the project and enter your course key. If your key is in GitHub, connect your own course Codespace."))
        if changed and view and view["model_mode"] != "cornell":
            st.session_state.pop("personal_openai_key", None)
            if mutate("/sessions/model", model_mode="cornell"):
                st.session_state.selected = None
                st.session_state.detail = {}
                st.rerun()
        elif changed:
            st.session_state.pop("personal_openai_key", None)
        return

    st.caption(t("GPT-4.1 mini bills your own OpenAI API account. Your key is kept only for this browser session."))
    if not local_api():
        st.warning(t("Run CourseCompass on your own computer to add a personal key."))
        return
    if st.session_state.get("personal_openai_key"):
        st.caption(t("Personal key added for this session. It will be checked on your first AI request."))
        st.button(t("Remove key and switch to course AI"), key="forget_openai_key", on_click=forget_openai_key)
    with st.form("openai_key_form", clear_on_submit=True):
        st.text_input(t("Your OpenAI API key"), type="password", max_chars=512,
                              autocomplete="off", key="openai_key_entry")
        submitted = st.form_submit_button(t("Use this key for this session"), on_click=take_key_input)
    if submitted:
        key = st.session_state.pop("submitted_openai_key", "")
        if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
            st.error(t("Enter a valid OpenAI API key."))
        elif not view or mutate("/sessions/model", model_mode="live", openai_key=key):
            st.session_state.personal_openai_key = key
            st.session_state.selected = None
            st.session_state.detail = {}
            st.rerun()
    elif (st.session_state.get("launch_openai") and not st.session_state.get("personal_openai_key")
          and view and view["model_mode"] != "live" and st.button(t("Use the OpenAI key configured at launch"))
          and mutate("/sessions/model", model_mode="live")):
        st.session_state.selected = None
        st.session_state.detail = {}
        st.rerun()


def subject_directory(term):
    directories = st.session_state.setdefault("subject_directories", {})
    if term not in directories:
        try:
            directories[term] = api("GET", f"/subjects?term={term}")
        except httpx.HTTPError:
            directories[term] = None
    return directories[term]


def offered_subjects(selected, directory):
    if not directory:
        return list(selected)
    offered = {item["code"] for item in directory["subjects"]}
    return [code for code in selected if code in offered]


def subject_picker(view, major=None):
    term = view["snapshot"]["term"]
    active = view.get("subjects", st.session_state.get("active_subjects", []))
    directory = subject_directory(term)
    labels = {
        item["code"]: f"{item['name']} ({item['code']})" for item in (directory or {}).get("subjects", [])
    }
    for code in active:
        labels.setdefault(code, code)
    widget_key = f"subject_picker_{term}" if directory else f"subject_fallback_{term}"
    sync = st.session_state.pop("sync_subject_picker", False)
    if widget_key not in st.session_state or sync:
        st.session_state[widget_key] = list(active)
    selected = st.multiselect(
        t("Subjects (up to 4)"), list(labels), format_func=labels.__getitem__,
        key=widget_key, placeholder=t("Search by subject name or code"), max_selections=4, disabled=not labels,
    )
    if not active and not selected:
        suggestion = suggest_subject(major, directory["subjects"]) if major and directory else None
        if suggestion and st.button(t("Search {code} courses", code=suggestion), key="use_major_subject"):
            update_scope(view, term, [suggestion])
    if directory is None or directory.get("stale"):
        st.caption(t("The full subject list for this term is unavailable." if directory is None else "Showing the saved subject list for this term."))
        if st.button(t("Retry subject list"), key="retry_subject_directory"):
            st.session_state.subject_directories.pop(term, None)
            st.rerun()
    if set(selected) != set(active):
        update_scope(view, term, selected)
    elif st.session_state.get("failed_scope", (None,))[0] == term:
        st.session_state.pop("failed_scope", None)


def update_scope(view, term, subjects):
    requested = (term, tuple(subjects))
    if view and term == view["snapshot"]["term"] and set(subjects) == set(st.session_state.active_subjects):
        st.session_state.pop("failed_scope", None)
        return
    if st.session_state.get("failed_scope") != requested:
        loading = "Loading the Cornell roster for {term}…" if subjects else "Opening your {term} planner…"
        with st.spinner(t(loading, term=term)):
            if not view:
                mode = "live" if st.session_state.get("personal_openai_key") else "cornell"
                if new_session("live", mode, term, subjects):
                    st.rerun()
            elif mutate("/sessions/scope", term=term, subjects=subjects):
                record_scope(term, subjects)
                st.rerun()
            else:
                # A timed-out request may have committed. mutate rereads its session on timeout.
                latest = st.session_state.view
                if latest["snapshot"]["term"] == term and set(latest.get("subjects", [])) == set(subjects):
                    record_scope(term, subjects)
                    st.rerun()
                st.session_state.failed_scope = requested
    if view:
        codes = ", ".join(st.session_state.active_subjects)
        scope = term_name(view["snapshot"]["term"])
        st.caption(t("Still using {scope}.", scope=f"{scope} ({codes})" if codes else scope))
    st.button(t("Retry selected roster"), key="retry_scope", on_click=st.session_state.pop, args=("failed_scope", None))


def roster_updates(source):
    modes = {"live": "Updated", "cached": "Cached", "stale cache after retrieval failure": "Last cached copy after update failed"}
    for line in re.split(r"\n|[ \t]+\u00b7[ \t]+", source):
        if line in {"Cornell Class Roster", "Cornell Class Roster (selected subjects)", "partial subject scope"}:
            continue
        match = re.fullmatch(r"([A-Z]{2,8}): (live|cached|stale cache after retrieval failure) (.+)", line)
        if match:
            subject, mode, stamp = match.groups()
            try:
                stamp = datetime.fromisoformat(stamp)
                stamp = stamp.strftime("%Y-%m-%d %H:%M %Z").strip()
            except ValueError:
                pass
            yield t("{subject} ({mode}, {date})", subject=subject, mode=t(modes[mode]), date=stamp)
        elif line.strip():
            yield display_copy(line)


def source_controls(view):
    settings = st.expander(
        t("Term and model settings"), expanded=view is None, key="source_settings", on_change="rerun"
    )
    with settings:
        scope, model = st.columns([1.2, 1], gap="large")
        with scope:
            terms = st.session_state.get("terms", [])
            active_term = (view["snapshot"]["term"] if view else
                           st.session_state.get("initial_term", terms[0] if terms else DEFAULT_TERM))
            options = list(dict.fromkeys([*terms, active_term]))
            labels = {code: term_name(code) for code in options}
            term = st.selectbox(t("Term"), options, index=options.index(active_term), format_func=labels.__getitem__,
                                key="term_choice", on_change=lambda: st.session_state.update(scope_edited=True))
            if settings.open and st.session_state.get("terms_unavailable"):
                st.caption(t("Cornell’s published terms could not be refreshed."))
                if st.button(t("Retry term list"), key="retry_terms"):
                    st.session_state.terms_refresh_at = 0
                    st.rerun()
            if settings.open and view and view.get("schedule"):
                st.caption(t("Changing terms requires a new timetable."))
            if settings.open and view and view.get("subjects") and view["source_mode"] == "live":
                with st.expander(t("Roster source and update time")):
                    for line in roster_updates(view["snapshot"]["source"]):
                        st.caption(line)
        with model:
            provider_controls(view)
        failed = st.session_state.get("failed_scope")
        if view and term == active_term and failed and failed[0] != active_term:
            st.session_state.pop("failed_scope")
        if term != active_term:
            subjects = st.session_state.get("active_subjects", st.session_state.get("initial_subjects", []))
            directory = subject_directory(term) if subjects else None
            update_scope(view, term, offered_subjects(subjects, directory))


def source_context(view):
    snap = view["snapshot"]
    real = view["source_mode"] == "live"
    subjects = view.get("subjects", st.session_state.get("active_subjects", []))
    details = [] if real else [t("Sample course catalog")]
    if subjects or not real:
        details.extend([", ".join(subjects), t("{count} courses", count=len(snap["courses"]))])
    link = ""
    if real:
        url = f"https://classes.cornell.edu/browse/roster/{quote(snap['term'], safe='')}"
        link = (f'<a href="{url}" target="_blank" rel="noopener noreferrer">'
                'Cornell Class Roster ↗</a>')
    term = snap["term"]
    show_cover = real and not (view.get("schedule") and st.session_state.get("planner_pane", "timetable") == "timetable")
    layout = "cc-term-cover" if show_cover else "cc-term-strip"
    if real:
        details.insert(0, term)
    meta = "".join(f"<span>{escape(detail)}</span>" for detail in details if detail)
    photo = '<img class="cc-campus" src="app/static/cornell-campus.webp" alt="">' if show_cover else ""
    st.html(
        f'<section class="{layout}"><div class="cc-term-info">'
        f'<h2>{escape(term_name(term, show_code=False))}</h2>'
        f'<div class="cc-term-meta">{meta}</div>{link}</div>{photo}</section>'
    )


def send(message, offline_message=None):
    request = (
        offline_message if offline_message and st.session_state.view["model_mode"] == "mock" else message
    )
    payload = {"message": request.strip(), "language": locale()}
    if not model_ready(st.session_state.view):
        payload["reference_only"] = True
    edited = st.session_state.get("manual_draft")
    current = st.session_state.view
    if edited and edited["session_id"] == current["session_id"] and edited["revision"] == current["revision"]:
        if not edited["valid"]:
            st.warning(t("Check the values in the requirements editor before sending your message."))
            return
        payload["profile"] = edited["profile"]
    view = mutate("/preferences/parse", **payload)
    if view:
        st.session_state.pop("manual_draft", None)
        st.session_state.history.append(("user", message))
        feedback = view.get("message") or ""
        reply = {"feedback": feedback, "question": view.get("question")}
        if view.get("program_advice"):
            reply["program_advice"] = view["program_advice"]
        st.session_state.pop("retry_message", None)
        if "subjects" in view and view["subjects"] != current.get("subjects"):
            reply["subjects"] = list(view["subjects"])
        st.session_state.history.append(("assistant", reply))
        if "fallback" in feedback.casefold():
            st.session_state.pop("connection_checked_at", None)
        st.rerun()
    else:
        st.session_state.retry_message = message


def send_example(message):
    send(t(message), offline_message=tr("en", message))


def chat_provider(mode):
    if mode == "cornell":
        return "Cornell GPT-4o"
    if mode == "live":
        return "OpenAI GPT-4.1 mini"
    return t("Offline rules")


def display_copy(text):
    """Normalize separators in generated copy while preserving names and URLs."""
    return re.sub(r"[ \t]+\u00b7[ \t]+", list_separator(locale()), text)


def assistant_message(message, active_mode):
    """Separate the assistant's reply from the source label emitted by intake."""
    legacy = isinstance(message, str)
    if not legacy and message.get("program_advice"):
        return display_copy(message["program_advice"]["text"]), t("Cornell program guidance")
    feedback = message if legacy else message["feedback"]
    question = None if legacy else message.get("question")
    body, note = feedback, ""
    if feedback.startswith("Local privacy check:"):
        return t("Enter completed course codes in the preferences editor."), t("Processed locally")

    delimiter = r"(?:\n|[ \t]+\u00b7[ \t]+)"
    fallback = re.match(r"^Local demo fallback \(([^)]*)\)" + delimiter, feedback)
    if fallback:
        body = feedback[fallback.end() :]
        note = t("AI unavailable (local rules)")
        status = re.search(r"\bHTTP [45][0-9]{2}\b", fallback[1])
        if status:
            note += f" ({status[0]})"
    else:
        for mode, label in (
            ("cornell", HOSTED_LABELS["cornell"]),
            ("cornell", "Cornell AI Gateway \u00b7 openai.gpt-4o"),
            ("live", HOSTED_LABELS["live"]),
            ("mock", "Local demo parser"),
        ):
            prefix = re.match(re.escape(label) + delimiter, feedback)
            if prefix:
                body = feedback[prefix.end() :]
                if mode != active_mode:
                    note = chat_provider(mode)
                break

    if legacy:
        return display_copy(body), note
    if question:
        weekday = re.match(
            r"Is keeping (Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) free mandatory or a preference\?",
            question,
        )
        if weekday:
            names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
            day = weekdays(locale())[names.index(weekday[1])]
            return t("Must {day} be free all day, or would you prefer to keep it free?", day=day), note
        return display_copy(question), note
    fixed_replies = {
        "Course-number preference updated locally. Review the other preferences in your message.":
            "Course number range updated locally. Review your other preferences.",
        "Academic background updated locally. Other preferences in this message may need review.":
            "Your academic background was updated locally. Check any other preferences you mentioned in this message.",
        "Review the interpreted profile before confirmation.": "Review your preferences.",
        "Review the proposed profile, then confirm to generate a timetable.": "Review your preferences.",
        "Try a credit range, required course, day off or topic, or edit the profile fields.":
            "Tell me your credit range, a required course or when you need to be free. "
            "You can also edit your preferences directly.",
        "Check your credit bounds, days and weights. Your draft was preserved.":
            "Check the credit range, days off and weights. Your previous preferences have been kept.",
    }
    for prefix, localized_reply in fixed_replies.items():
        # Older intake responses also included a translated suffix.
        if body == prefix or body.startswith(prefix + " "):
            body = t(localized_reply)
            break
    return display_copy(body) or t("Review your planning preferences."), note


def cornell_link(url, title):
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        trusted = (parts.scheme == "https" and (host == "cornell.edu" or host.endswith(".cornell.edu"))
                   and not parts.username and not parts.password and parts.port in (None, 443))
    except ValueError:
        trusted = False
    if not trusted:
        return ""
    return (f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{escape(display_copy(title or host))} ↗</a>')


def program_source_links(advice):
    links = [link for item in advice.get("sources", [])
             if (link := cornell_link(item.get("url", ""), item.get("title")))]
    basis = {"reviewed": "Reviewed Cornell policy", "live": "Live Cornell catalog",
             "cached": "Cached Cornell catalog"}
    status = advice.get("status")
    evidence = basis.get(advice.get("basis"))
    checked = advice.get("as_of")
    if status in {"clarify", "unavailable"}:
        # A fresh directory can help identify a program without verifying its credit policy.
        lead = "More program details needed" if status == "clarify" else "Program requirements unverified"
        origins = {"live": "Live program directory", "cached": "Cached program directory", "unavailable": "Program directory unavailable"}
        origin = origins.get(advice.get("directory_origin"))
        meta = [t(lead)]
        if origin:
            meta.append(t(origin))
        checked = advice.get("directory_as_of")
    else:
        meta = [t(evidence)] if evidence else []
    if checked:
        meta.append(t("Source date: {date}", date=checked))
    if meta:
        links.append(f"<small>{escape(list_separator(locale()).join(meta))}</small>")
    return "<br>" + "<br>".join(links) if links else ""


def chat(view):
    mode = view["model_mode"]
    st.html(
        f'<div class="cc-chat-heading"><h3>{escape(t("Course planning"))}</h3>'
        f"<small>{escape(chat_provider(mode))}</small></div>"
    )
    pending = st.session_state.get("model_picker") == "live" and mode != "live"
    disabled = not model_ready(view)
    if pending:
        st.caption(t("Add your own OpenAI key in AI settings to start chatting."))
    elif disabled:
        st.caption(t("While offline, you can enter your academic background or check program credits."))
    history = st.session_state.history
    if history:
        parts = [f'<div class="cc-messages" role="log" aria-label="{escape(t("Planning conversation history"))}">']
        split = max(0, len(history) - 6)
        if split:
            parts.append(f'<details><summary>{escape(t("Earlier messages"))}</summary>')
        for index, (role, message) in enumerate(history):
            if split and index == split:
                parts.append("</details>")
            speaker = t("You") if role == "user" else t("CourseCompass")
            display, note = (message, "") if role == "user" else assistant_message(message, mode)
            if role == "assistant" and isinstance(message, dict) and "subjects" in message:
                codes = ", ".join(message["subjects"])
                scope = t("Selected departments: {subjects}.", subjects=codes) if codes else t("Department selection cleared.")
                display = scope + "\n" + display
            source = f"<small>{escape(note)}</small>" if note else ""
            links = program_source_links(message["program_advice"]) if (
                role == "assistant" and isinstance(message, dict) and message.get("program_advice")
            ) else ""
            parts.append(
                f'<div class="cc-turn {escape(role)}"><header><strong>{escape(speaker)}</strong>'
                f"{source}</header>{escape(display)}{links}</div>"
            )
        st.html("".join(parts) + "</div>")
    elif view["source_mode"] != "live" and st.button(t("Try the DEMO 101 example"), disabled=disabled):
        send_example(DEMO_EXAMPLE)
    if FRIDAY.search(view.get("question") or ""):
        with st.container(horizontal=True):
            if st.button(t("Friday must be free"), disabled=disabled):
                send_example("Friday must be free all day.")
            if st.button(t("Friday is a preference"), disabled=disabled):
                send_example("I prefer to keep Friday free.")
    retry = st.session_state.get("retry_message")
    if retry:
        st.caption(t("Previous request: {request}", request=retry))
        if st.button(t("Retry message"), key="retry_chat"):
            send(retry)
    with st.container(key="cc_composer", gap=None):
        suggestion = t("I’m an ECE undergraduate. I’d like 12–15 credits and Fridays free.")
        prompt = t("Describe your preferences or request a change") if history else t("e.g. {example}", example=suggestion)
        value = st.chat_input(prompt, max_chars=3000, key="planning_message")
        if not history:
            show_completion(suggestion, prompt, t("to fill example"))
    if value and value.strip():
        send(value)


COURSE_LEVEL_FIELDS = ("course_level_min", "course_level_max", "course_level_mode")


def profile_for_editor(view):
    base = copy.deepcopy(view["draft"])
    base.setdefault("course_level_min", None)
    base.setdefault("course_level_max", None)
    base.setdefault("course_level_mode", "prefer")
    for key in ACADEMIC_FIELDS:
        base.setdefault(key, None)
    for key in ("min_credits", "max_credits"):
        if base[key] is not None:
            base[key] = float(base[key])
    base["credit_choices"] = {cid: float(val) for cid, val in base["credit_choices"].items()}
    draft = base.copy()
    saved = st.session_state.get("manual_draft", {})
    if saved.get("session_id") == view["session_id"]:
        # A model or roster switch advances the revision even when the student's requirements survive.
        # The bounds and match mode describe one range. A chat edit replaces the range as a unit.
        range_changed = any(base[key] != saved["base"].get(key, base[key]) for key in COURSE_LEVEL_FIELDS)
        for key in base:
            if range_changed and key in COURSE_LEVEL_FIELDS:
                continue
            if key in {"eligible", "eligible_packages"} and base["term"] != saved["base"].get("term"):
                continue
            if key != "term" and base[key] == saved["base"].get(key):
                draft[key] = saved["profile"].get(key, base[key])
    return base, draft


def fields(view, src):
    updated = copy.deepcopy(src)
    prefix = f"profile_{view['session_id']}_{view['revision']}_"
    left, right = st.columns(2)
    updated["major"] = left.text_input(t("Major or field of study"), src.get("major") or "", max_chars=100,
                                      key=prefix + "major").strip() or None
    levels = [None, *DEGREE_LEVELS]
    updated["degree_level"] = right.selectbox(
        t("Degree level"), levels, index=levels.index(src.get("degree_level")),
        format_func=lambda value: t(DEGREE_LEVELS[value]) if value else t("Not specified"),
        key=prefix + "degree_level",
    )
    updated["degree_program"] = left.text_input(t("Degree program"), src.get("degree_program") or "",
                                                placeholder="B.A., M.Eng., M.S.…", max_chars=100,
                                                key=prefix + "degree_program").strip() or None
    updated["college"] = right.text_input(t("College or school"), src.get("college") or "", max_chars=100,
                                          key=prefix + "college").strip() or None
    campuses = [None, *CAMPUSES]
    updated["campus"] = left.selectbox(
        t("Campus"), campuses, index=campuses.index(src.get("campus")),
        format_func=lambda value: t(CAMPUSES[value]) if value else t("Not specified"), key=prefix + "campus",
    )
    updated["weekly_hours"] = right.number_input(
        t("Weekly study hours outside class"),
        min_value=0.0,
        value=None if src.get("weekly_hours") is None else float(src["weekly_hours"]),
        placeholder=t("Optional"),
        step=0.5,
        key=prefix + "hours",
    )
    left, right = st.columns(2)
    updated["preferred_campus"] = left.selectbox(
        t("Preferred course campus"), campuses, index=campuses.index(src.get("preferred_campus")),
        format_func=lambda value: t(CAMPUSES[value]) if value else t("Not specified"),
        key=prefix + "preferred_campus",
    )
    for group, label, col in [
        ("pins", t("Required courses"), left),
        ("excluded", t("Excluded courses"), right),
        ("completed", t("Completed courses"), left),
        ("eligible", t("Courses with confirmed eligibility"), right),
        ("interests", t("Interests"), left),
        ("goals", t("Academic or career goals"), right),
        ("optional_topics", t("Optional course topics"), left),
    ]:
        updated[group] = words(
            col.text_input(label, ", ".join(src.get(group, [])), key=prefix + group,
                           help=t("Separate multiple entries with commas.")),
            group in {"pins", "excluded", "completed", "eligible"},
        )
    if "eligible_packages" in src:
        entry_key = prefix + "eligible_packages"
        chosen = st.session_state.get(entry_key, src["eligible_packages"])
        options = list(dict.fromkeys([*src["eligible_packages"], *chosen]))
        if options:
            updated["eligible_packages"] = st.multiselect(t("Sections you have confirmed eligibility for"), options,
                                                        default=src["eligible_packages"], key=entry_key)
    whole_days, other_blocks = set(), []
    for block in src["blocked"]:
        if (
            block["start"] == 0
            and block["end"] == 1440
            and not block.get("start_date")
            and not block.get("end_date")
        ):
            whole_days.update(block["days"])
        else:
            other_blocks.append(block)
    chosen = st.multiselect(
        t("Days that must be free"),
        range(7),
        sorted(whole_days),
        format_func=weekdays(locale()).__getitem__,
        key=prefix + "days",
    )
    if set(chosen) != whole_days:
        updated["blocked"] = other_blocks + ([{"days": chosen, "start": 0, "end": 1440}] if chosen else [])
    if other_blocks:
        st.caption(
            t("Other unavailable times: ")
            + "; ".join(
                ", ".join(weekdays(locale())[d] for d in block["days"])
                + " "
                + time_label(block["start"])
                + "–"
                + time_label(block["end"])
                for block in other_blocks
            )
        )
    updated["preferred_free_days"] = st.multiselect(
        t("Preferred days off"),
        range(7),
        src["preferred_free_days"],
        format_func=weekdays(locale()).__getitem__,
        key=prefix + "prefdays",
    )
    with st.expander(t("Preference weights and variable credits")):
        columns = st.columns(3)
        updated["weights"] = {
            key: columns[i % 3].number_input(
                t(label), min_value=0.0, value=float(src["weights"][key]), key=prefix + key
            )
            for i, (key, label) in enumerate(WEIGHTS.items())
        }
        variable = [
            c
            for c in view["snapshot"]["courses"]
            if any(float(p["credit_min"]) != float(p["credit_max"]) for p in c["packages"])
        ]
        if variable:
            by_id = {course["id"]: course for course in variable}
            selected_ids = st.multiselect(
                t("Set credits for selected courses"),
                list(by_id),
                [cid for cid in src["credit_choices"] if cid in by_id],
                key=prefix + "variable",
            )
            updated["credit_choices"] = {
                cid: amount for cid, amount in src["credit_choices"].items() if cid not in by_id
            }
            for cid in selected_ids:
                bounds = ", ".join(
                    dict.fromkeys(f"{p['credit_min']}–{p['credit_max']}" for p in by_id[cid]["packages"])
                )
                val = src["credit_choices"].get(cid)
                selected = st.number_input(
                    t("Credits for {cid} ({bounds})", cid=cid, bounds=bounds),
                    min_value=0.0,
                    value=None if val is None else float(val),
                    step=0.5,
                    key=prefix + cid,
                )
                if selected is not None:
                    updated["credit_choices"][cid] = selected
    return updated


def unresolved_friday(question, profile):
    if not question or not FRIDAY.search(question):
        return False
    hard = any(
        4 in block["days"]
        and (block["start"], block["end"]) == (0, 1440)
        and not block.get("start_date")
        and not block.get("end_date")
        for block in profile["blocked"]
    )
    return not hard and 4 not in profile["preferred_free_days"]


def requirement_rows(profile):
    rows = []
    for key, title in ACADEMIC_FIELDS.items():
        value = profile.get(key)
        if value:
            labels = {"degree_level": DEGREE_LEVELS, "campus": CAMPUSES}.get(key)
            rows.append((t(title), t(labels[value]) if labels else value))
    if profile.get("preferred_campus"):
        rows.append((t("Preferred course campus"), t(CAMPUSES[profile["preferred_campus"]])))
    for key, title in (("pins", "Required courses"), ("excluded", "Excluded courses"), ("completed", "Completed courses"),
                       ("eligible", "Courses with confirmed eligibility"), ("eligible_packages", "Sections you have confirmed eligibility for"),
                       ("interests", "Interests"), ("goals", "Academic or career goals"),
                       ("optional_topics", "Optional course topics")):
        if profile.get(key):
            rows.append((t(title), ", ".join(profile[key])))
    day_names = weekdays(locale())
    if profile["blocked"]:
        blocks = []
        for block in profile["blocked"]:
            days = ", ".join(day_names[d] for d in block["days"])
            when = (t("All day") if (block["start"], block["end"]) == (0, 1440)
                    else time_label(block["start"]) + "–" + time_label(block["end"]))
            blocks.append(days + " " + when)
        rows.append((t("Must be free"), "; ".join(blocks)))
    if profile["preferred_free_days"]:
        rows.append((t("Prefer to keep free"), ", ".join(day_names[d] for d in profile["preferred_free_days"])))
    if profile["weekly_hours"] is not None:
        rows.append((t("Weekly study hours outside class"), display_credits(profile["weekly_hours"])))
    return rows


def show_generation_diagnosis(view):
    diagnosis = view["diagnostics"]
    ceiling = diagnosis.get("max_verified_credits")
    minimum = view["profile"].get("min_credits")
    if view["message"].startswith("No verified sections match your course direction."):
        summary = t("No verified sections match your course direction. Review matching courses and their enrollment requirements.")
    elif (view["message"].startswith("Pinned course ")
            or view["message"].endswith("required course-number range.")):
        summary = localize_reason(view["message"], locale())
    elif ceiling is not None and minimum is not None and Decimal(str(ceiling)) < Decimal(str(minimum)):
        shortfall = Decimal(str(minimum)) - Decimal(str(ceiling))
        summary = t("The last search could fit up to {available} with your confirmed requirements. That is {shortfall} below your minimum of {requested}.",
                    available=credit_label(ceiling, locale()), requested=credit_label(minimum, locale()),
                    shortfall=credit_label(shortfall, locale()))
    else:
        summary = t("No combination of verified sections meets the requirements used in the last search.")
    st.warning(summary)
    if ids := diagnosis.get("direction_course_ids"):
        titles = {course["id"]: course["title"] for course in view["snapshot"]["courses"]}
        courses = ", ".join(f"{cid} · {titles[cid]}" for cid in ids[:3] if cid in titles)
        if courses:
            st.caption(t("Related courses to review: {courses}", courses=courses))
    for course_id, reason in diagnosis.get("direction_blockers", {}).items():
        st.caption(f"{course_id} · {localize_reason(reason, locale())}")
    if diagnosis.get("missing_section_count"):
        st.caption(t("Courses skipped because their section details were incomplete: {count}.",
                     count=diagnosis["missing_section_count"]))


def shortfall_workspace(view):
    diagnosis = view["diagnostics"]
    draft = diagnosis["draft_schedule"]
    st.subheader(t("Draft timetable"))
    show_generation_diagnosis(view)
    show_read_only_timetable(view, draft, key="shortfall_draft", locale=locale())
    st.subheader(t("Options to reach your minimum credits"))
    proposal = diagnosis.get("completion")
    if not proposal:
        st.info(t(
            "The search ended before finding a completion in the selected subjects."
            if diagnosis.get("completion_limited")
            else "No verified addition reaches your minimum while keeping this draft in the selected subjects."
        ))
        st.caption(t("Go back to planning to add subjects or review your time constraints."))
        profile = view["profile"]
        directory = subject_directory(profile["term"]) if profile.get("major") else None
        suggestion = suggest_subject(profile["major"], directory["subjects"]) if directory else None
        if suggestion and suggestion not in view["subjects"]:
            st.caption(t("A related subject you can add: {subject}.", subject=suggestion))
        return
    kept = {pick["course_id"] for pick in draft["picks"]}
    courses = {course["id"]: course for course in view["snapshot"]["courses"]}
    st.caption(t("This proposal keeps your draft and brings it to {credits}.",
                 credits=credit_label(proposal["credits"], locale())))
    for pick in proposal["picks"]:
        course_id = pick["course_id"]
        if course_id in kept:
            continue
        course = courses[course_id]
        package = package_for(course, pick["package_id"])
        title = " / ".join(package.get("topics") or []) or course["title"]
        topics = diagnosis["completion_topics"].get(course_id, [])
        reason = (t("Matches your topics: {topics}", topics=", ".join(topics)) if topics
                  else t("This course helps reach your minimum, but has no confirmed match to your stated direction."))
        st.html(f"<p><strong>{escape(course_id)} · {escape(title)}</strong></p><p>{escape(reason)}</p>"
                + package_summary(package, locale()))
    with st.expander(t("Preview completed timetable")):
        show_read_only_timetable(view, proposal, key="shortfall_completion", locale=locale())
    if st.button(t("Confirm completed timetable"), type="primary", key="confirm_shortfall") and mutate(
        "/schedules/shortfall/confirm"
    ):
        st.session_state.detail = {}
        st.session_state.planner_pane = "timetable"
        st.rerun()


def eligibility_controls(course, package_ids, course_only, draft, prefix):
    cid = course["id"]
    course_key, package_key = prefix + "eligible", prefix + "eligible_packages"
    checked_courses = words(st.session_state.get(course_key, ", ".join(draft["eligible"])), True)
    checked_packages = st.session_state.get(package_key, draft.get("eligible_packages", []))
    needs_course = course.get("eligibility") == "unknown" and cid not in checked_courses
    requirements = [entry["text"] for entry in course.get("evidence", [])
                    if entry["label"] == "Published eligibility text" and entry["text"]]
    for requirement in requirements:
        st.html(f"<p>{escape(requirement)}</p>")
    if needs_course and not requirements:
        st.caption(t("The loaded roster does not list the full conditions. Check with the instructor or department."))
    link = cornell_link(course.get("source", ""), t("View the course at Cornell"))
    if link:
        st.html(link)
    if course_only:
        if cid in checked_courses:
            st.caption(t("Your eligibility for {course} is included in these preferences.", course=cid))
        else:
            st.button(t("I meet the enrollment conditions for {course}", course=cid),
                      key=prefix + "confirm_eligibility", on_click=st.session_state.update,
                      kwargs={course_key: ", ".join([*checked_courses, cid])})
    packages = {p["id"]: p for p in course["packages"] if p["id"] in package_ids}
    if not packages:
        return
    package_id = st.selectbox(t("Review section-specific conditions"), list(packages), index=None,
                              placeholder=t("Choose a section"), key=prefix + "review_package_" + cid)
    if not package_id:
        return
    package = packages[package_id]
    st.html(package_summary(package, locale()))
    if package_id in checked_packages and not needs_course:
        st.caption(t("You have confirmed eligibility for this section."))
        return
    change = {package_key: list(dict.fromkeys([*checked_packages, package_id]))}
    if needs_course:
        change[course_key] = ", ".join([*checked_courses, cid])
    wording = ("I meet the course and section {section} conditions" if needs_course
               else "I meet the conditions for section {section}")
    st.button(t(wording, section=package_id), key=prefix + "confirm_section",
              on_click=st.session_state.update, kwargs=change)


def review_eligibility(view, draft):
    diagnosis = view["diagnostics"]
    roster = {course["id"]: course for course in view["snapshot"]["courses"]}
    course_ids = diagnosis.get("eligible_course_ids", [])
    package_ids = diagnosis.get("eligible_package_ids", {})
    courses = {cid: roster[cid] for cid in [*course_ids, *package_ids] if cid in roster}
    if courses:
        with st.expander(t("Review eligibility for additional courses")):
            st.caption(t("Choose a course to check its prerequisites or enrollment restrictions."))
            prefix = f"profile_{view['session_id']}_{view['revision']}_"
            cid = st.selectbox(t("Course to review"), list(courses), index=None,
                               format_func=lambda code: f"{code} — {courses[code]['title']}",
                               placeholder=t("Choose a course"), key=prefix + "review_course")
            if cid:
                eligibility_controls(courses[cid], package_ids.get(cid, []), cid in course_ids, draft, prefix)
    elif view["source_mode"] == "live":
        st.caption(t("Try changing your subjects, credit range or free time."))


def course_level_controls(draft, prefix):
    columns = st.columns(2)
    bounds = []
    for col, field, label, start in (
        (columns[0], "course_level_min", "Minimum course number", 1000),
        (columns[1], "course_level_max", "Maximum course number", 1999),
    ):
        current = draft.get(field)
        options = list(range(start, 10000, 1000))
        if current is not None and current not in options:
            options.append(current)
        key = prefix + field
        if key not in st.session_state and current is not None:
            st.session_state[key] = current
        raw = col.selectbox(
            t(label), options, index=None,
            placeholder=t("Any"), help=t("Choose or type a four-digit course number."),
            accept_new_options=True, key=key,
        )
        # Streamlit returns a string for a number typed outside the listed bands.
        value = int(raw) if raw is not None and re.fullmatch("[1-9][0-9]{3}", str(raw)) else raw
        bounds.append(value)
    low, high = bounds
    mode = "prefer"
    if low is not None or high is not None:
        choices = {"prefer": t("Prefer this range"), "only": t("Only this range")}
        mode = st.radio(t("Course number range"), list(choices), index=int(draft.get("course_level_mode") == "only"),
                        format_func=choices.__getitem__, key=prefix + "course_level_mode",
                        horizontal=True, label_visibility="collapsed")
    valid = all(value is None or isinstance(value, int) for value in bounds) and (
        low is None or high is None or low <= high
    )
    if not valid:
        st.error(t(PROVIDER_ERRORS["COURSE_LEVEL_RANGE_INVALID"]))
    return {"course_level_min": low, "course_level_max": high, "course_level_mode": mode}, valid


def profile_editor(view):
    with st.container(border=True, key="cc_requirements"):
        st.subheader(t("Your preferences"))
        live = view.get("source_mode") == "live"
        base, draft = profile_for_editor(view)
        subject_area = st.container() if live else None
        prefix = f"profile_{view['session_id']}_{view['revision']}_"
        lower, upper = st.columns(2)
        lo = lower.number_input(t("Minimum credits"), min_value=0.0, value=draft["min_credits"],
                                placeholder="—", step=0.5, key=prefix + "lo")
        hi = upper.number_input(t("Maximum credits"), min_value=0.0, value=draft["max_credits"],
                                placeholder="—", step=0.5, key=prefix + "hi")
        course_range, valid_range = course_level_controls(draft, prefix)
        summary = st.container()
        if view.get("diagnostics"):
            if not view["schedule"]:
                show_generation_diagnosis(view)
            review_eligibility(view, draft)
        with st.expander(t("Academic background and other preferences")):
            profile = fields(view, draft)
        profile.update(min_credits=lo, max_credits=hi, **course_range)
        invalid_bounds = lo is not None and hi is not None and lo > hi
        invalid_weights = not any(profile["weights"].values())
        valid = valid_range and not invalid_bounds and not invalid_weights
        if profile != base:
            st.session_state.manual_draft = {
                "session_id": view["session_id"], "revision": view["revision"],
                "base": base, "profile": profile, "valid": valid,
            }
        else:
            st.session_state.pop("manual_draft", None)
        if subject_area:
            with subject_area:
                subject_picker(view, profile.get("major"))
        rows = requirement_rows(profile)
        if rows:
            summary.html(
                '<dl class="cc-facts">'
                + "".join(f"<dt>{escape(a)}</dt><dd>{escape(b)}</dd>" for a, b in rows)
                + "</dl>"
            )
        if (profile.get("major") or profile.get("degree_level")) and summary.button(
            t("Check program credit requirements"), key="check_program_credits"
        ):
            send(t("How many credits does my program require each semester?"))
        no_bounds = lo is None and hi is None
        waiting = unresolved_friday(view.get("question"), profile)
        if invalid_bounds:
            st.error(t("Maximum credits must be at least the minimum."))
        if invalid_weights:
            st.error(t("Set at least one preference weight above zero."))
        if waiting:
            st.caption(t("Choose whether a free Friday is required or preferred, or set this in the editor."))
        missing_subject = live and not view.get("subjects")
        generation_hint = None
        if missing_subject:
            generation_hint = t("Choose a subject and enter a minimum or maximum credit load." if no_bounds else "Choose at least one subject.")
        elif no_bounds:
            generation_hint = t("Enter a minimum or maximum credit load.")
        if st.button(
            t("Generate timetable"), type="primary", key="confirm_profile", help=generation_hint,
            disabled=(no_bounds or waiting or not valid or missing_subject
                      or bool(st.session_state.get("failed_scope"))),
        ) and mutate("/preferences/confirm", profile=profile):
            st.session_state.pop("manual_draft", None)
            if result := mutate("/schedules/recommend"):
                st.session_state.detail = {}
                succeeded = result.get("schedule") and (
                    result["status"] == "feasible" or result["message"].startswith("Verified timetable")
                )
                is_draft = (result.get("diagnostics") or {}).get("draft_schedule")
                st.session_state.planner_pane = "timetable" if succeeded else "draft" if is_draft else "conversation"
                st.rerun()


def preview_panel(view):
    pending = view.get("pending")
    if not pending:
        return
    cancel_path = f"/schedules/changes/{pending['id']}/cancel"

    @st.dialog(t("Preview your change"), on_dismiss=lambda: mutate(cancel_path))
    def review_change():
        old = view.get("schedule") or {"credits": 0, "picks": []}
        after = pending.get("proposed")
        new_ids = {c["course_id"] for c in after["picks"]} if after else set()
        old_ids = {c["course_id"] for c in old["picks"]}
        removed = (
            sorted(old_ids - new_ids)
            if after
            else ([pending["outgoing_id"]] if pending.get("outgoing_id") else [])
        )
        added = (
            sorted(new_ids - old_ids)
            if after
            else ([pending["course_id"]] if pending.get("course_id") else [])
        )
        if removed:
            st.write(t("Remove {courses}", courses=", ".join(removed)))
        if added:
            st.write(t("Add {courses}", courses=", ".join(added)))
        if after:
            st.write(
                t(
                    "Total credits: {before} → {after}",
                    before=display_credits(old["credits"]),
                    after=display_credits(after["credits"]),
                )
            )
            courses = {c["id"]: c for c in view["snapshot"]["courses"]}
            for schedule, ids in ((old, removed), (after, added)):
                for pick in schedule["picks"]:
                    if pick["course_id"] in ids:
                        pkg = package_for(courses[pick["course_id"]], pick["package_id"])
                        meetings = [
                            ", ".join(weekdays(locale())[d] for d in m["days"])
                            + " "
                            + time_label(m["start"])
                            + "–"
                            + time_label(m["end"])
                            for m in pkg.get("meetings", [])
                        ]
                        st.caption(f"{pick['course_id']} — " + ("; ".join(meetings) or t("Asynchronous")))
        for reason in pending["errors"]:
            st.warning(display_copy(localize_reason(str(reason), locale())))
        accept, cancel = st.columns(2)
        if accept.button(
            t("Confirm change"), type="primary", disabled=bool(pending["errors"]) or not after
        ) and mutate(f"/schedules/changes/{pending['id']}/confirm"):
            st.session_state.detail = {}
            st.rerun()
        if cancel.button(t("Cancel change")) and mutate(cancel_path):
            st.rerun()

    review_change()


def workspace(view):
    courses = view["snapshot"]["courses"]
    picks = view["schedule"]["picks"]
    selected = st.session_state.selected or (picks[0]["course_id"] if picks else None)
    # Opening actual hosted explanations requires a student-initiated selection.
    if (
        selected
        and selected not in st.session_state.detail
        and st.session_state.selected and model_ready(view)
    ):
        try:
            st.session_state.detail[selected] = api(
                "GET", "/courses/" + quote(selected, safe=""), params={"session_id": view["session_id"]}
            )
        except httpx.HTTPError:
            st.caption(t("Only roster information is available for this course right now."))
    preview_panel(view)
    detail = st.session_state.detail.get(selected, {})
    if detail.get("reason") in PROVIDER_ERRORS:
        detail = {**detail, "reason": t(PROVIDER_ERRORS[detail["reason"]])}
    event = show_board(view, selected, detail, locale=locale())
    if event and event != st.session_state.last_action:
        st.session_state.last_action = event
        if event.get("revision") != view["revision"]:
            st.warning(t("The timetable has changed. Select the course again."))
        elif event["type"] == "detail":
            st.session_state.selected = event["course_id"]
            st.rerun()
        elif event["type"] == "preview":
            st.session_state.selected = event["course_id"]
            if mutate(
                "/schedules/edits/preview",
                course_id=event["course_id"],
                package_id=event.get("package_id"),
                outgoing_id=event.get("outgoing_id"),
            ):
                st.rerun()
    options = [a["course_id"] for a in view["alternatives"]]
    if not options:
        return
    with st.expander(t("Choose a section or a course to replace")):
        incoming = st.selectbox(t("Alternative course"), options, key="manual_course")
        course = next(c for c in courses if c["id"] == incoming)
        automatic_section, automatic_course = t("Choose automatically"), t("Check automatically")
        pkg = st.selectbox(
            t("Alternative section"),
            [None] + [p["id"] for p in course["packages"]],
            format_func=lambda value: value or automatic_section,
            key="manual_section",
        )
        outgoing = st.selectbox(
            t("Course to remove"),
            [None] + [p["course_id"] for p in picks],
            format_func=lambda value: value or automatic_course,
            key="manual_outgoing",
        )
        if st.button(t("Preview this change")) and mutate(
            "/schedules/edits/preview", course_id=incoming, package_id=pkg, outgoing_id=outgoing
        ):
            st.rerun()


def main():
    st.set_page_config(
        page_title="CourseCompass",
        page_icon="🗓",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.html(APP_CSS)
    if st.session_state.get("language") not in LANGUAGES:
        requested = st.query_params.get("lang", "en")
        st.session_state.language = requested if requested in LANGUAGES else "en"
    with st.container(key="cc_masthead", horizontal=True, horizontal_alignment="distribute",
                      vertical_alignment="center"):
        st.title("CourseCompass", anchor=False, width="content")
        with st.container(horizontal=True, width="content", vertical_alignment="center", gap="medium"):
            with st.container(width="content"):
                connection = st.empty()
            st.selectbox(t("Language"), list(LANGUAGES), format_func=LANGUAGES.__getitem__, key="language",
                         width=148, label_visibility="collapsed", icon=":material/language:")
            if st.query_params.get("lang", "en") != locale():
                st.query_params["lang"] = locale()
    status = connection_status()
    terms = published_terms()
    if "view" not in st.session_state and not st.session_state.get("roster_load_attempted"):
        st.session_state.roster_load_attempted = True
        latest = terms[0] if terms else DEFAULT_TERM
        bookmark = st.query_params.get("term")
        codes = st.query_params.get_all("subject")
        term, subjects = bookmarked_scope(bookmark or latest, codes, latest)
        if terms and term not in terms and not st.session_state.get("terms_unavailable"):
            st.warning(t("Cornell does not list {requested}. Selected the latest published term, {latest}.", requested=term, latest=term_name(latest)))
            term = latest
        st.session_state.initial_term = term
        st.session_state.initial_subjects = list(subjects)
        loading = "Loading the Cornell roster for {term}…" if subjects else "Opening your {term} planner…"
        with st.spinner(t(loading, term=term)):
            model = "live" if st.session_state.get("personal_openai_key") else "cornell"
            new_session("live", model, term, subjects, bookmark=bool(bookmark or codes))
    view = st.session_state.get("view")
    connection_controls(view, status, connection)
    if view is None:
        st.warning(t("Cornell’s roster could not be loaded. Retry or choose another term and subject."))
        with st.container(horizontal=True):
            if st.button(t("Retry Cornell roster")):
                st.session_state.roster_load_attempted = False
                st.rerun()
        if (st.session_state.get("initial_subjects") and st.button(t("Start without departments"))
                and new_session("live", "cornell", st.session_state.initial_term, [])):
            st.rerun()
        source_controls(None)
        st.stop()
    source_context(view)
    source_controls(view)
    message = view.get("message") or ""
    if (
        message and not view.get("diagnostics")
        and message not in {"Timetable updated.", "Preview canceled. Your timetable is unchanged.",
                            "Review the proposed course change.", "This change has scheduling blockers."}
        and view.get("status") not in ("intake", "confirmed")
        and not message.startswith(("Verified timetable", "Local demo", "OpenAI ", "Cornell ", "Local privacy"))
    ):
        if message == "Saved soft preferences on this laptop.":
            message = t("Your preferences were saved on this computer.")
        st.info(display_copy(localize_reason(message, locale())))
    has_draft = (view.get("diagnostics") or {}).get("draft_schedule")
    if has_draft and st.session_state.get("planner_pane") == "draft":
        st.button(t("Back to planning"), key="back_from_draft",
                  on_click=st.session_state.update, kwargs={"planner_pane": "conversation"})
        shortfall_workspace(view)
        return
    if view.get("schedule"):
        on_board = st.session_state.get("planner_pane", "timetable") == "timetable"
        if on_board:
            st.button(t("Back to planning"), key="back_to_conversation", icon=":material/arrow_back:",
                      on_click=st.session_state.update, kwargs={"planner_pane": "conversation"})
            profile = view["profile"]
            credits = Decimal(str(view["schedule"]["credits"]))
            minimum, maximum = profile["min_credits"], profile["max_credits"]
            outside_target = (minimum is not None and credits < Decimal(str(minimum))
                              or maximum is not None and credits > Decimal(str(maximum)))
            if outside_target and (profile["interests"] or profile["goals"]):
                st.caption(t("The timetable is outside your credit target. Course direction took priority."))
            if view.get("diagnostics") and not view["message"].startswith("Verified timetable"):
                show_generation_diagnosis(view)
            elif message.startswith("Verified timetable") and not view.get("pending"):
                limited = view.get("status") == "search_limit"
                if "no supported preference score" in message:
                    note = ("The search ended early, and course data was insufficient to rank by preference." if limited else
                            "There isn’t enough course data to rank by your preferences.")
                elif limited:
                    note = "The search ended early. Other timetables may better match your preferences."
                else:
                    note = "Only verified sections in your selected subjects were compared." if "Ranking covers verified" in message else None
                if note:
                    st.caption(t(note))
            workspace(view)
            return
        st.button(t("View timetable"), key="show_current_timetable", icon=":material/calendar_month:",
                  on_click=st.session_state.update, kwargs={"planner_pane": "timetable"})
    if has_draft:
        st.button(t("View draft timetable"), key="view_draft_timetable",
                  on_click=st.session_state.update, kwargs={"planner_pane": "draft"})
    if view.get("previous"):
        ids = [p["course_id"] for p in view["previous"]["picks"]]
        st.warning(t("Your previous timetable needs to be checked again: ") + ", ".join(ids))
    conversation, summary = st.columns([1.4, 1], gap="medium")
    with conversation, st.container(key="cc_conversation"):
        chat(view)
    with summary:
        profile_editor(view)


if __name__ == "__main__":
    main()
