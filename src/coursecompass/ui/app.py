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
    time_label,
)
from coursecompass.ui.board_i18n import localize_reason, weekdays
from coursecompass.ui.completion import show_completion
from coursecompass.ui.i18n import tr
from coursecompass.ui.locales import LANGUAGES
from coursecompass.ui.styles import APP_CSS

API = os.environ.get("COURSECOMPASS_API_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")
WEIGHTS = {
    "interest": "兴趣",
    "relevance": "目标相关性",
    "convenience": "时间便利",
    "workload": "课外投入",
    "difficulty": "难度",
    "teaching": "教学质量",
}
MODEL_LABELS = {"cornell": "课程提供的 GPT-4o", "live": "自备 OpenAI 密钥"}
FRIDAY = r"friday|周五|星期五|金曜|금요일|शुक्रवार|viernes"
DEFAULT_TERM = "SP27"
DEMO_EXAMPLE = "我想修 12 到 15 学分，保留 DEMO 101，希望周五没课。"
DEGREE_LEVELS = {"undergraduate": "本科", "masters": "硕士", "doctoral": "博士"}
CAMPUSES = {"Ithaca": "伊萨卡（Ithaca）", "Cornell Tech": "Cornell Tech（纽约市）"}
ACADEMIC_FIELDS = {"major": "专业", "degree_level": "学位层次", "degree_program": "学位项目", "college": "学院", "campus": "校区"}
SEASONS = {"FA": "秋季", "SP": "春季", "SU": "夏季", "WI": "冬季"}


def locale():
    return st.session_state.get("language", "en")


def t(message, **values):
    return tr(locale(), message, **values)


def term_name(term, *, show_code=True):
    if re.fullmatch(r"(FA|SP|SU|WI)\d{2}", term):
        template = "{year} 年{season}（{term}）" if show_code else "{year} 年{season}"
        return t(template, season=t(SEASONS[term[:2]]), year="20" + term[2:], term=term)
    return t("课堂示例") if term == "DEMO" else term


PROVIDER_ERRORS = {
    "AI_CONNECTION_REQUIRED": "这个请求需要连接 AI。你仍可填写专业和学位，或询问 Cornell 项目的学分要求。",
    "SUBJECTS_REQUIRED": "请至少选择一个院系。",
    "SUBJECT_LIMIT": "一次最多选择四个院系。请缩小范围后重试。",
    "SUBJECT_DIRECTORY_UNAVAILABLE": "暂时无法核对此学期的院系，请稍后重试。",
    "SUBJECT_UNKNOWN": "此学期未列出该院系，请选择其他院系。",
    "COURSE_LEVEL_RANGE_INVALID": "请填写 1000 至 9999 的课程编号，且上限不能低于下限。",
    "CREDIT_RANGE_REQUIRED": "请填写最低或最高学分，再生成课表。",
    "OPENAI_KEY_REQUIRED": "请在模型设置中输入自己的 OpenAI API 密钥。",
    "OPENAI_KEY_REJECTED": "OpenAI 未接受此密钥。请在模型设置中更换密钥。",
    "OPENAI_QUOTA": "OpenAI 的额度或速率受限。请检查自己的账户额度，或稍后重试。",
    "OPENAI_UNAVAILABLE": "OpenAI 暂时无法回应，请稍后重试。",
    "CORNELL_KEY_REJECTED": "Cornell 未接受此课程密钥。请检查自己的课程连接。",
    "CORNELL_QUOTA": "Cornell AI 的额度或速率受限，请稍后重试。",
    "CORNELL_UNAVAILABLE": "Cornell AI 暂时无法回应，请检查自己的课程连接后重试。",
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
                        return t("暂时无法读取所选课程，请重试或更改学期。")
                    return display_copy(detail)
                if isinstance(detail, list):
                    return "; ".join(str(e.get("msg", t("字段无效"))) for e in detail if isinstance(e, dict))
        except (ValueError, AttributeError):
            pass
        return t("API 返回 HTTP {status}。", status=exc.response.status_code)
    return t("本机规划服务没有响应，请重新启动 CourseCompass。")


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
    chunks = [entry.strip() for entry in re.split(r"[,，;；\n]+", value) if entry.strip()]
    return list(dict.fromkeys(c.upper() if uppercase else c for c in chunks))


CONNECTION_MESSAGES = {
    "connected": "Cornell AI 已连接",
    "key_configured": "Cornell 密钥已配置，发送消息时验证。",
    "not_configured": "Cornell AI 未配置",
    "tunnel_down": "GitHub 私有转发未连接。请打开课程 Codespace，启动助手后重试。",
    "wrong_codespace": "转发连接到了另一个 Codespace。请重新连接课程 Codespace。",
    "missing_cli": "缺少 GitHub CLI。请安装并登录后重试。",
    "invalid_config": "本机 Codespace 名称无效，请检查配置。",
    "service_down": "本机规划服务没有响应。",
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
        st.warning(copy + " " + t("可在模型设置中连接，或手动排课。"))
        if st.button(t("重新连接 Cornell AI"), key="reconnect_cornell"):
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
        t("对话方式"), list(MODEL_LABELS), format_func={k: t(v) for k, v in MODEL_LABELS.items()}.__getitem__,
        horizontal=True, key="model_picker", on_change=lambda: st.session_state.update(provider_changed=True),
    )
    changed = st.session_state.pop("provider_changed", False)
    if model == "cornell":
        if not st.session_state.get("cornell_status", {}).get("ready"):
            st.info(t("在自己的 Mac 上双击项目里的 Connect-Cornell.command，填入课程发给你的密钥。密钥在 GitHub 时，请连接自己的课程 Codespace。"))
        if changed and view and view["model_mode"] != "cornell":
            st.session_state.pop("personal_openai_key", None)
            if mutate("/sessions/model", model_mode="cornell"):
                st.session_state.selected = None
                st.session_state.detail = {}
                st.rerun()
        elif changed:
            st.session_state.pop("personal_openai_key", None)
        return

    st.caption(t("使用 GPT-4.1 mini，费用由你自己的 OpenAI API 账户承担。密钥仅用于本次浏览器会话。"))
    if not local_api():
        st.warning(t("请在自己的电脑上运行 CourseCompass 后再添加个人密钥。"))
        return
    if st.session_state.get("personal_openai_key"):
        st.caption(t("本次会话已添加个人密钥。首次发送消息时验证。"))
        st.button(t("移除密钥并切回课程 AI"), key="forget_openai_key", on_click=forget_openai_key)
    with st.form("openai_key_form", clear_on_submit=True):
        st.text_input(t("你的 OpenAI API 密钥"), type="password", max_chars=512,
                              autocomplete="off", key="openai_key_entry")
        submitted = st.form_submit_button(t("在本次会话使用此密钥"), on_click=take_key_input)
    if submitted:
        key = st.session_state.pop("submitted_openai_key", "")
        if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
            st.error(t("请输入有效的 OpenAI API 密钥。"))
        elif not view or mutate("/sessions/model", model_mode="live", openai_key=key):
            st.session_state.personal_openai_key = key
            st.session_state.selected = None
            st.session_state.detail = {}
            st.rerun()
    elif (st.session_state.get("launch_openai") and not st.session_state.get("personal_openai_key")
          and view and view["model_mode"] != "live" and st.button(t("使用启动时已配置的 OpenAI 密钥"))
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
        t("院系（最多 4 个）"), list(labels), format_func=labels.__getitem__,
        key=widget_key, placeholder=t("搜索院系名称或代码"), max_selections=4, disabled=not labels,
    )
    if not active and not selected:
        suggestion = suggest_subject(major, directory["subjects"]) if major and directory else None
        if suggestion and st.button(t("选用 {code} 的课程", code=suggestion), key="use_major_subject"):
            update_scope(view, term, [suggestion])
    if directory is None or directory.get("stale"):
        st.caption(t("暂时无法加载此学期的完整院系列表。" if directory is None else "正在使用此学期已保存的院系列表。"))
        if st.button(t("重试院系列表"), key="retry_subject_directory"):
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
        loading = "正在读取 Cornell 的 {term} 课程…" if subjects else "正在打开 {term} 的选课工作台…"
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
        st.caption(t("仍在使用 {scope}。", scope=f"{scope} ({codes})" if codes else scope))
    st.button(t("重试所选课表"), key="retry_scope", on_click=st.session_state.pop, args=("failed_scope", None))


def roster_updates(source):
    modes = {"live": "已更新", "cached": "已缓存", "stale cache after retrieval failure": "更新失败，上次缓存"}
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
            yield t("{subject}（{mode}，{date}）", subject=subject, mode=t(modes[mode]), date=stamp)
        elif line.strip():
            yield display_copy(line)


def source_controls(view):
    settings = st.expander(
        t("学期与模型设置"), expanded=view is None, key="source_settings", on_change="rerun"
    )
    with settings:
        scope, model = st.columns([1.2, 1], gap="large")
        with scope:
            terms = st.session_state.get("terms", [])
            active_term = (view["snapshot"]["term"] if view else
                           st.session_state.get("initial_term", terms[0] if terms else DEFAULT_TERM))
            options = list(dict.fromkeys([*terms, active_term]))
            labels = {code: term_name(code) for code in options}
            term = st.selectbox(t("学期"), options, index=options.index(active_term), format_func=labels.__getitem__,
                                key="term_choice", on_change=lambda: st.session_state.update(scope_edited=True))
            if settings.open and st.session_state.get("terms_unavailable"):
                st.caption(t("暂时无法更新 Cornell 已公布的学期。"))
                if st.button(t("重试学期列表"), key="retry_terms"):
                    st.session_state.terms_refresh_at = 0
                    st.rerun()
            if settings.open and view and view.get("schedule"):
                st.caption(t("更改学期后需重新生成课表。"))
            if settings.open and view and view.get("subjects") and view["source_mode"] == "live":
                with st.expander(t("课程数据来源与更新时间")):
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
    details = [] if real else [t("合成课程示例")]
    if subjects or not real:
        details.extend([", ".join(subjects), t("{count} 门课程", count=len(snap["courses"]))])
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
            st.warning(t("请先检查右侧填写的需求，再发送消息。"))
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
    return t("本地规则解析")


def display_copy(text):
    """Normalize separators in generated copy while preserving names and URLs."""
    return re.sub(r"[ \t]+\u00b7[ \t]+", "，" if locale() == "zh" else ", ", text)


def assistant_message(message, active_mode):
    """Separate the assistant's reply from the source label emitted by intake."""
    legacy = isinstance(message, str)
    if not legacy and message.get("program_advice"):
        return display_copy(message["program_advice"]["text"]), t("Cornell 官方项目资料")
    feedback = message if legacy else message["feedback"]
    question = None if legacy else message.get("question")
    body, note = feedback, ""
    if feedback.startswith("Local privacy check:"):
        return t("请在需求编辑器里手动填写已修课程编号。"), t("本机处理")

    delimiter = r"(?:\n|[ \t]+\u00b7[ \t]+)"
    fallback = re.match(r"^Local demo fallback \(([^)]*)\)" + delimiter, feedback)
    if fallback:
        body = feedback[fallback.end() :]
        note = t("AI 暂不可用（本地规则）")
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
        weekday = re.fullmatch(
            r"Is keeping (Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) free mandatory or a preference\?"
            r" 这一天必须没有课，还是尽量空出即可？",
            question,
        )
        if weekday:
            names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
            return t(
                "{day}必须全天没有课，还是希望尽量留空？", day=weekdays(locale())[names.index(weekday[1])]
            ), note
        return display_copy(question), note
    fixed_replies = {
        "Course-number preference updated locally. Review the other preferences in your message.":
            "已在本机更新课程编号范围，请核对其他偏好。",
        "Academic background updated locally. Other preferences in this message may need review.":
            "已在本机更新学业背景，请核对同一条消息中的其他偏好。",
        "Review the interpreted profile before confirmation.": "请核对选课偏好。",
        "Review the proposed profile, then confirm to generate a timetable. 请核对需求后确认。": "请核对选课偏好。",
        "Try a credit range, required course, day off or topic, or edit the profile fields. 例如：12–15 学分，保留 DEMO 101。": "可以告诉我学分范围、必须保留的课程或空闲时段。也可以直接编辑需求。",
        "Check your credit bounds, days and weights. Your draft was preserved.": "请检查学分、空闲日和权重。已保留之前的需求。",
    }
    if body in fixed_replies:
        body = t(fixed_replies[body])
    return display_copy(body) or t("请核对选课需求。"), note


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
    basis = {"reviewed": "已核对的 Cornell 政策资料", "live": "实时 Cornell 项目目录",
             "cached": "已缓存的 Cornell 项目目录"}
    status = advice.get("status")
    evidence = basis.get(advice.get("basis"))
    checked = advice.get("as_of")
    if status in {"clarify", "unavailable"}:
        # A fresh directory can help identify a program without verifying its credit policy.
        lead = "请补充项目信息" if status == "clarify" else "项目要求待核实"
        origins = {"live": "实时项目名录", "cached": "已缓存的项目名录", "unavailable": "暂时无法刷新项目名录"}
        origin = origins.get(advice.get("directory_origin"))
        meta = [t(lead)]
        if origin:
            meta.append(t(origin))
        checked = advice.get("directory_as_of")
    else:
        meta = [t(evidence)] if evidence else []
    if checked:
        meta.append(t("核对日期：{date}", date=checked))
    if meta:
        links.append(f"<small>{escape(('，' if locale() == 'zh' else ', ').join(meta))}</small>")
    return "<br>" + "<br>".join(links) if links else ""


def chat(view):
    mode = view["model_mode"]
    st.html(
        f'<div class="cc-chat-heading"><h3>{escape(t("课程规划"))}</h3>'
        f"<small>{escape(chat_provider(mode))}</small></div>"
    )
    pending = st.session_state.get("model_picker") == "live" and mode != "live"
    disabled = not model_ready(view)
    if pending:
        st.caption(t("在模型设置中添加自己的 OpenAI 密钥以开始对话。"))
    elif disabled:
        st.caption(t("离线时可填写学业背景或查询项目学分。"))
    history = st.session_state.history
    if history:
        parts = [f'<div class="cc-messages" role="log" aria-label="{escape(t("选课对话记录"))}">']
        split = max(0, len(history) - 6)
        if split:
            parts.append(f'<details><summary>{escape(t("更早的对话"))}</summary>')
        for index, (role, message) in enumerate(history):
            if split and index == split:
                parts.append("</details>")
            speaker = t("你") if role == "user" else t("选课助手")
            display, note = (message, "") if role == "user" else assistant_message(message, mode)
            if role == "assistant" and isinstance(message, dict) and "subjects" in message:
                codes = ", ".join(message["subjects"])
                scope = t("现已选择院系：{subjects}。", subjects=codes) if codes else t("已清空所选院系。")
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
    elif view["source_mode"] != "live" and st.button(t("试用 DEMO 101 排课示例"), disabled=disabled):
        send_example(DEMO_EXAMPLE)
    if view.get("question") and re.search(FRIDAY, view["question"], re.IGNORECASE):
        with st.container(horizontal=True):
            if st.button(t("周五必须无课"), disabled=disabled):
                send_example("周五必须没有课。")
            if st.button(t("尽量留空即可"), disabled=disabled):
                send_example("周五尽量留空即可。")
    retry = st.session_state.get("retry_message")
    if retry:
        st.caption(t("上次未发送成功：{request}", request=retry))
        if st.button(t("重试这条消息"), key="retry_chat"):
            send(retry)
    with st.container(key="cc_composer", gap=None):
        suggestion = t("我是 ECE 本科生，想修 12–15 学分，周五留空。")
        prompt = t("输入选课需求或修改意见") if history else t("例如：{example}", example=suggestion)
        value = st.chat_input(prompt, max_chars=3000, key="planning_message")
        if not history:
            show_completion(suggestion, prompt, t("填入示例"))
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
    updated["major"] = left.text_input(t("专业"), src.get("major") or "", max_chars=100,
                                      key=prefix + "major").strip() or None
    levels = [None, *DEGREE_LEVELS]
    updated["degree_level"] = right.selectbox(
        t("学位层次"), levels, index=levels.index(src.get("degree_level")),
        format_func=lambda value: t(DEGREE_LEVELS[value]) if value else t("未指定"),
        key=prefix + "degree_level",
    )
    updated["degree_program"] = left.text_input(t("学位项目"), src.get("degree_program") or "",
                                                placeholder="B.A., M.Eng., M.S.…", max_chars=100,
                                                key=prefix + "degree_program").strip() or None
    updated["college"] = right.text_input(t("学院"), src.get("college") or "", max_chars=100,
                                          key=prefix + "college").strip() or None
    campuses = [None, *CAMPUSES]
    updated["campus"] = left.selectbox(
        t("校区"), campuses, index=campuses.index(src.get("campus")),
        format_func=lambda value: t(CAMPUSES[value]) if value else t("未指定"), key=prefix + "campus",
    )
    updated["weekly_hours"] = right.number_input(
        t("每周课外时间（小时）"),
        min_value=0.0,
        value=None if src.get("weekly_hours") is None else float(src["weekly_hours"]),
        placeholder=t("可选"),
        step=0.5,
        key=prefix + "hours",
    )
    left, right = st.columns(2)
    for group, label, col in [
        ("pins", t("固定课程"), left),
        ("excluded", t("排除课程"), right),
        ("completed", t("已修课程"), left),
        ("eligible", t("已确认满足先修的课程"), right),
        ("interests", t("兴趣"), left),
        ("goals", t("学习或职业目标"), right),
    ]:
        updated[group] = words(
            col.text_input(label, ", ".join(src[group]), key=prefix + group,
                           help=t("多个条目用逗号分隔。")),
            group in {"pins", "excluded", "completed", "eligible"},
        )
    if "eligible_packages" in src:
        entry_key = prefix + "eligible_packages"
        chosen = st.session_state.get(entry_key, src["eligible_packages"])
        options = list(dict.fromkeys([*src["eligible_packages"], *chosen]))
        if options:
            updated["eligible_packages"] = st.multiselect(t("已确认符合条件的教学班"), options,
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
        t("整天必须无课"),
        range(7),
        sorted(whole_days),
        format_func=weekdays(locale()).__getitem__,
        key=prefix + "days",
    )
    if set(chosen) != whole_days:
        updated["blocked"] = other_blocks + ([{"days": chosen, "start": 0, "end": 1440}] if chosen else [])
    if other_blocks:
        st.caption(
            t("保留的其他禁排时段：")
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
        t("优先留空（可权衡）"),
        range(7),
        src["preferred_free_days"],
        format_func=weekdays(locale()).__getitem__,
        key=prefix + "prefdays",
    )
    with st.expander(t("偏好权重与浮动学分")):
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
                t("指定浮动学分的课程"),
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
                    t("{cid} 学分（{bounds}）", cid=cid, bounds=bounds),
                    min_value=0.0,
                    value=None if val is None else float(val),
                    step=0.5,
                    key=prefix + cid,
                )
                if selected is not None:
                    updated["credit_choices"][cid] = selected
    return updated


def unresolved_friday(question, profile):
    if not question or not re.search(FRIDAY, question, re.IGNORECASE):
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
    for key, title in (("pins", "固定课程"), ("excluded", "排除课程"), ("completed", "已修课程"),
                       ("eligible", "已确认满足先修的课程"), ("eligible_packages", "已确认符合条件的教学班"),
                       ("interests", "兴趣"), ("goals", "学习或职业目标")):
        if profile.get(key):
            rows.append((t(title), ", ".join(profile[key])))
    day_names = weekdays(locale())
    if profile["blocked"]:
        blocks = []
        for block in profile["blocked"]:
            days = ", ".join(day_names[d] for d in block["days"])
            when = (t("全天") if (block["start"], block["end"]) == (0, 1440)
                    else time_label(block["start"]) + "–" + time_label(block["end"]))
            blocks.append(days + " " + when)
        rows.append((t("必须留空"), "; ".join(blocks)))
    if profile["preferred_free_days"]:
        rows.append((t("尽量留空"), ", ".join(day_names[d] for d in profile["preferred_free_days"])))
    if profile["weekly_hours"] is not None:
        rows.append((t("每周课外时间（小时）"), display_credits(profile["weekly_hours"])))
    return rows


def show_generation_diagnosis(view):
    diagnosis = view["diagnostics"]
    ceiling = diagnosis.get("max_verified_credits")
    minimum = view["profile"].get("min_credits")
    if (view["message"].startswith("Pinned course ")
            or view["message"].endswith("required course-number range.")):
        summary = localize_reason(view["message"], locale())
    elif ceiling is not None and minimum is not None and Decimal(str(ceiling)) < Decimal(str(minimum)):
        shortfall = Decimal(str(minimum)) - Decimal(str(ceiling))
        summary = t("按上次确认的条件，可核实的课程组合最高为 {available}，距目标下限 {requested} 还差 {shortfall}。",
                    available=credit_label(ceiling, locale()), requested=credit_label(minimum, locale()),
                    shortfall=credit_label(shortfall, locale()))
    else:
        summary = t("现有已核实的教学班无法同时满足上次确认的选课条件。")
    st.warning(summary)
    if diagnosis.get("missing_section_count"):
        st.caption(t("另有 {count} 门课缺少完整的教学班资料，本次计算已跳过。",
                     count=diagnosis["missing_section_count"]))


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
        st.caption(t("本地资料没有列出具体条件，请向任课教师或院系核实。"))
    link = cornell_link(course.get("source", ""), t("查看 Cornell 课程页"))
    if link:
        st.html(link)
    if course_only:
        if cid in checked_courses:
            st.caption(t("已将 {course} 的选课资格加入本次需求。", course=cid))
        else:
            st.button(t("我确认自己符合 {course} 的选课条件", course=cid),
                      key=prefix + "confirm_eligibility", on_click=st.session_state.update,
                      kwargs={course_key: ", ".join([*checked_courses, cid])})
    packages = {p["id"]: p for p in course["packages"] if p["id"] in package_ids}
    if not packages:
        return
    package_id = st.selectbox(t("查看教学班的额外条件"), list(packages), index=None,
                              placeholder=t("选择一个教学班"), key=prefix + "review_package_" + cid)
    if not package_id:
        return
    package = packages[package_id]
    st.html(package_summary(package, locale()))
    for condition in package["enrollment_restrictions"]:
        st.html(f"<p>{escape(condition)}</p>")
    if package_id in checked_packages and not needs_course:
        st.caption(t("已确认符合这个教学班的选课条件。"))
        return
    change = {package_key: list(dict.fromkeys([*checked_packages, package_id]))}
    if needs_course:
        change[course_key] = ", ".join([*checked_courses, cid])
    wording = ("我确认符合此课程及教学班 {section} 的条件" if needs_course
               else "我确认符合教学班 {section} 的条件")
    st.button(t(wording, section=package_id), key=prefix + "confirm_section",
              on_click=st.session_state.update, kwargs=change)


def review_eligibility(view, draft):
    diagnosis = view["diagnostics"]
    roster = {course["id"]: course for course in view["snapshot"]["courses"]}
    course_ids = diagnosis.get("eligible_course_ids", [])
    package_ids = diagnosis.get("eligible_package_ids", {})
    courses = {cid: roster[cid] for cid in [*course_ids, *package_ids] if cid in roster}
    if courses:
        with st.expander(t("核对可选课程的选课资格")):
            st.caption(t("请选择一门课，核对其先修或注册条件。"))
            prefix = f"profile_{view['session_id']}_{view['revision']}_"
            cid = st.selectbox(t("要核对的课程"), list(courses), index=None,
                               format_func=lambda code: f"{code} — {courses[code]['title']}",
                               placeholder=t("选择一门课程"), key=prefix + "review_course")
            if cid:
                eligibility_controls(courses[cid], package_ids.get(cid, []), cid in course_ids, draft, prefix)
    elif view["source_mode"] == "live":
        st.caption(t("可尝试其他院系、学分范围或空闲时段。"))


def course_level_controls(draft, prefix):
    columns = st.columns(2)
    bounds = []
    for col, field, label, start in (
        (columns[0], "course_level_min", "最低课程编号", 1000),
        (columns[1], "course_level_max", "最高课程编号", 1999),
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
            placeholder=t("不限"), help=t("可选择或输入四位课程编号。"),
            accept_new_options=True, key=key,
        )
        # Streamlit returns a string for a number typed outside the listed bands.
        value = int(raw) if raw is not None and re.fullmatch("[1-9][0-9]{3}", str(raw)) else raw
        bounds.append(value)
    low, high = bounds
    mode = "prefer"
    if low is not None or high is not None:
        choices = {"prefer": t("优先推荐此范围"), "only": t("仅限此范围")}
        mode = st.radio(t("课程编号范围"), list(choices), index=int(draft.get("course_level_mode") == "only"),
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
        st.subheader(t("选课偏好"))
        live = view.get("source_mode") == "live"
        base, draft = profile_for_editor(view)
        subject_area = st.container() if live else None
        prefix = f"profile_{view['session_id']}_{view['revision']}_"
        lower, upper = st.columns(2)
        lo = lower.number_input(t("最低学分"), min_value=0.0, value=draft["min_credits"],
                                placeholder="—", step=0.5, key=prefix + "lo")
        hi = upper.number_input(t("最高学分"), min_value=0.0, value=draft["max_credits"],
                                placeholder="—", step=0.5, key=prefix + "hi")
        course_range, valid_range = course_level_controls(draft, prefix)
        summary = st.container()
        if view.get("diagnostics"):
            show_generation_diagnosis(view)
            review_eligibility(view, draft)
        with st.expander(t("学业背景与其他偏好")):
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
            t("查询项目学分要求"), key="check_program_credits"
        ):
            send(t("我的项目每学期需要修多少学分？"))
        no_bounds = lo is None and hi is None
        waiting = unresolved_friday(view.get("question"), profile)
        if invalid_bounds:
            st.error(t("最高学分需要大于或等于最低学分。"))
        if invalid_weights:
            st.error(t("至少一个偏好权重需要大于零。"))
        if waiting:
            st.caption(t("请在对话中选择周五必须无课或尽量留空，也可以在编辑区填写。"))
        missing_subject = live and not view.get("subjects")
        generation_hint = None
        if missing_subject:
            generation_hint = t("选择院系，并填写最低或最高学分。" if no_bounds else "请至少选择一个院系。")
        elif no_bounds:
            generation_hint = t("填写最低或最高学分。")
        if st.button(
            t("生成课表"), type="primary", key="confirm_profile", help=generation_hint,
            disabled=(no_bounds or waiting or not valid or missing_subject
                      or bool(st.session_state.get("failed_scope"))),
        ) and mutate("/preferences/confirm", profile=profile):
            st.session_state.pop("manual_draft", None)
            if result := mutate("/schedules/recommend"):
                st.session_state.detail = {}
                succeeded = result.get("schedule") and (
                    result["status"] == "feasible" or result["message"].startswith("Verified timetable")
                )
                st.session_state.planner_pane = "timetable" if succeeded else "conversation"
                st.rerun()


def preview_panel(view):
    pending = view.get("pending")
    if not pending:
        return
    cancel_path = f"/schedules/changes/{pending['id']}/cancel"

    @st.dialog(t("调整预览"), on_dismiss=lambda: mutate(cancel_path))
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
            st.write(t("移除 {courses}", courses=", ".join(removed)))
        if added:
            st.write(t("加入 {courses}", courses=", ".join(added)))
        if after:
            st.write(
                t(
                    "总学分 {before} → {after}",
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
                        st.caption(f"{pick['course_id']} — " + ("; ".join(meetings) or t("异步")))
        for reason in pending["errors"]:
            st.warning(display_copy(localize_reason(str(reason), locale())))
        accept, cancel = st.columns(2)
        if accept.button(
            t("确认调整"), type="primary", disabled=bool(pending["errors"]) or not after
        ) and mutate(f"/schedules/changes/{pending['id']}/confirm"):
            st.session_state.detail = {}
            st.rerun()
        if cancel.button(t("取消调整")) and mutate(cancel_path):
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
            st.caption(t("暂时仅显示课表来源中的课程资料。"))
    preview_panel(view)
    detail = st.session_state.detail.get(selected, {})
    if detail.get("reason") in PROVIDER_ERRORS:
        detail = {**detail, "reason": t(PROVIDER_ERRORS[detail["reason"]])}
    event = show_board(view, selected, detail, locale=locale())
    if event and event != st.session_state.last_action:
        st.session_state.last_action = event
        if event.get("revision") != view["revision"]:
            st.warning(t("课表已经更新，请重新选择课程。"))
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
    with st.expander(t("自选教学班或替换课程")):
        incoming = st.selectbox(t("候补课程编号"), options, key="manual_course")
        course = next(c for c in courses if c["id"] == incoming)
        automatic_section, automatic_course = t("自动选择"), t("自动检查")
        pkg = st.selectbox(
            t("候补教学班"),
            [None] + [p["id"] for p in course["packages"]],
            format_func=lambda value: value or automatic_section,
            key="manual_section",
        )
        outgoing = st.selectbox(
            t("移除课程"),
            [None] + [p["course_id"] for p in picks],
            format_func=lambda value: value or automatic_course,
            key="manual_outgoing",
        )
        if st.button(t("预览指定调整")) and mutate(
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
            st.selectbox(t("语言"), list(LANGUAGES), format_func=LANGUAGES.__getitem__, key="language",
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
            st.warning(t("Cornell 未列出 {requested}。已选择最新公布的 {latest}。", requested=term, latest=term_name(latest)))
            term = latest
        st.session_state.initial_term = term
        st.session_state.initial_subjects = list(subjects)
        loading = "正在读取 Cornell 的 {term} 课程…" if subjects else "正在打开 {term} 的选课工作台…"
        with st.spinner(t(loading, term=term)):
            model = "live" if st.session_state.get("personal_openai_key") else "cornell"
            new_session("live", model, term, subjects, bookmark=bool(bookmark or codes))
    view = st.session_state.get("view")
    connection_controls(view, status, connection)
    if view is None:
        st.warning(t("未能打开 Cornell 课表。请重试，或选择其他学期和院系。"))
        with st.container(horizontal=True):
            if st.button(t("重新载入 Cornell 课程")):
                st.session_state.roster_load_attempted = False
                st.rerun()
        if (st.session_state.get("initial_subjects") and st.button(t("使用空白院系开始"))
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
            message = t("偏好已保存在这台电脑上。")
        st.info(display_copy(localize_reason(message, locale())))
    if view.get("schedule"):
        on_board = st.session_state.get("planner_pane", "timetable") == "timetable"
        if on_board:
            st.button(t("返回选课规划"), key="back_to_conversation", icon=":material/arrow_back:",
                      on_click=st.session_state.update, kwargs={"planner_pane": "conversation"})
            if view.get("diagnostics"):
                show_generation_diagnosis(view)
            elif message.startswith("Verified timetable") and not view.get("pending"):
                limited = view.get("status") == "search_limit"
                if "no supported preference score" in message:
                    note = ("搜索提前结束，课程资料不足以按偏好排序。" if limited else
                            "课程资料不足以按你的偏好排序。")
                elif limited:
                    note = "搜索提前结束，可能还有更符合你偏好的课表。"
                else:
                    note = "仅比较了所选院系中已核实的教学班。" if "Ranking covers verified" in message else None
                if note:
                    st.caption(t(note))
            workspace(view)
            return
        st.button(t("查看课表"), key="show_current_timetable", icon=":material/calendar_month:",
                  on_click=st.session_state.update, kwargs={"planner_pane": "timetable"})
    if view.get("previous"):
        ids = [p["course_id"] for p in view["previous"]["picks"]]
        st.warning(t("此前课表需要重新验证：") + ", ".join(ids))
    conversation, summary = st.columns([1.4, 1], gap="medium")
    with conversation, st.container(key="cc_conversation"):
        chat(view)
    with summary:
        profile_editor(view)


if __name__ == "__main__":
    main()
