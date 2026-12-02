"""Local CourseCompass planning interface. Run with Streamlit."""

from __future__ import annotations

import copy
import os
import re
import time
from html import escape
from urllib.parse import quote, urlsplit

import httpx
import streamlit as st

from coursecompass.agent.intake import HOSTED_LABELS
from coursecompass.ui.board import (
    display_credits,
    package_for,
    show_board,
    time_label,
)
from coursecompass.ui.board_i18n import localize_reason, weekdays
from coursecompass.ui.i18n import tr
from coursecompass.ui.locales import LANGUAGES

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
DEFAULT_SUBJECTS = ["INFO"]
REAL_EXAMPLE = "我想修 12 到 15 学分，希望周五没课。"
DEMO_EXAMPLE = "我想修 12 到 15 学分，保留 DEMO 101，希望周五没课。"
APP_CSS = """
<style>
[data-testid="stMainBlockContainer"] {max-width: 1460px; padding-top: 2.5rem; padding-bottom: 3rem}
[data-testid="stMain"] h1 {font-size: clamp(1.9rem, 3vw, 2.7rem); line-height: 1.12; letter-spacing: -.045em; padding: 0}
[data-testid="stMain"] h2, [data-testid="stMain"] h3 {font-size: 1.25rem; letter-spacing: -.02em; padding-top: 0}
[data-testid="stCaptionContainer"] {font-size:.91rem}
.cc-messages {display:grid; gap:.65rem; max-height:23rem; overflow:auto; padding:.1rem .25rem .1rem 0}
.cc-turn {max-width:92%; padding:.65rem .95rem; border-radius:.6rem; border:1px solid #c4cfd5;
font: 1rem/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif; color:#172d3a; overflow-wrap:anywhere; white-space:pre-wrap}
.cc-turn.user {justify-self:end; background:#f0f4f7}
.cc-turn.assistant {justify-self:start; background:#fff; border-left:3px solid #9f263e}
.cc-chat-heading,.cc-turn header {display:flex;align-items:baseline;flex-wrap:wrap;column-gap:.75rem;row-gap:.1rem}
.cc-chat-heading {margin-bottom:.45rem}
[data-testid="stMain"] .cc-chat-heading h3 {margin:0;padding:0}
.cc-turn header {margin-bottom:.2rem}
.cc-turn strong {font-size:.81rem;color:#465a66}
.cc-chat-heading small,.cc-turn small {font-size:.82rem;line-height:1.45;color:#465a66}
.cc-source {padding:.65rem 0 .85rem; border-bottom:1px solid #bac8ce; display:flex; align-items:baseline; flex-wrap:wrap; gap:.25rem 1.1rem}
.cc-source b {font-size:1.02rem}.cc-source span {font-size:.95rem}
.cc-facts {display:grid; grid-template-columns:max-content minmax(0,1fr); margin:.2rem 0 .4rem;gap:.35rem .9rem; font-size:1rem}
.cc-facts dd {margin:0; overflow-wrap:anywhere; font-weight:600}
@media(max-width:700px){[data-testid="stMainBlockContainer"]{padding-top:1.7rem}.cc-turn{max-width:98%}}
</style>
"""

SEASONS = {"FA": "秋季", "SP": "春季", "SU": "夏季", "WI": "冬季"}


def locale():
    return st.session_state.get("language", "en")


def t(message, **values):
    return tr(locale(), message, **values)


def term_name(term):
    if re.fullmatch(r"(FA|SP|SU|WI)\d{2}", term):
        return t("{season} {year} ({term})", season=t(SEASONS[term[:2]]), year="20" + term[2:], term=term)
    return t("课堂示例") if term == "DEMO" else term


PROVIDER_ERRORS = {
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
        or active == "live" and (method == "POST" and path == "/preferences/parse"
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
                    return detail
                if isinstance(detail, list):
                    return "; ".join(str(e.get("msg", t("字段无效"))) for e in detail if isinstance(e, dict))
        except (ValueError, AttributeError):
            pass
        return t("API 返回 HTTP {status}。", status=exc.response.status_code)
    return t("本机规划服务没有响应。请确认 FastAPI 服务已启动，再重试。")


def set_view(view):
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


def bookmarked_scope(term, subjects):
    """Read only the public roster scope from the link when opening a new plan."""
    term = term.upper()
    codes = list(dict.fromkeys(code.upper() for code in subjects))
    if (re.fullmatch(r"(?:SP|SU|FA|WI)[0-9]{2}", term) and 1 <= len(codes) <= 4
            and all(re.fullmatch(r"[A-Z]{2,8}", code) for code in codes)):
        return term, codes
    return DEFAULT_TERM, DEFAULT_SUBJECTS.copy()


def new_session(source, model, term, subjects):
    try:
        view = api(
            "POST",
            "/sessions",
            json={"source_mode": source, "model_mode": model, "term": term, "subjects": subjects},
        )
    except httpx.HTTPError as exc:
        st.error(describe_error(exc))
        return False
    set_view(view)
    st.session_state.active_subjects = list(subjects) if source == "live" else []
    # Only applied public filters belong in a shareable URL.
    if source == "live" and (term != DEFAULT_TERM or subjects != DEFAULT_SUBJECTS):
        if st.query_params.get("term") != term:
            st.query_params["term"] = term
        if st.query_params.get_all("subject") != subjects:
            st.query_params["subject"] = list(subjects)
    else:
        for key in ("term", "subject"):
            if key in st.query_params:
                del st.query_params[key]

    st.session_state.history = []
    st.session_state.selected = None
    st.session_state.detail = {}
    st.session_state.last_action = None
    st.session_state.imported_ids = []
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


def connection_controls(view, status):
    if (view or {}).get("model_mode", "cornell") != "cornell":
        return
    copy = t(CONNECTION_MESSAGES.get(status["reason"], CONNECTION_MESSAGES["service_down"]))
    with st.container(horizontal=True, vertical_alignment="center"):
        if status["ready"]:
            st.caption(copy)
        else:
            st.warning(copy + " " + t("在下方模型设置中连接自己的课程账号。你仍可手动编辑需求和排课。"))
            if st.button(t("重新连接 Cornell AI"), key="reconnect_cornell"):
                connection_status(reconnect=True)
                st.rerun()


def model_ready(view):
    mode = view["model_mode"]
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
        st.caption(t("使用 INFO 5940 分发给你的课程密钥，通过 Cornell 调用 GPT-4o。"))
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


def subject_picker(term, view, settings_open):
    if not re.fullmatch(r"(FA|SP|SU|WI)\d{2}", term):
        st.caption(t("先选择有效学期，再选择院系。"))
        return []

    directories = st.session_state.setdefault("subject_directories", {})
    if settings_open and term not in directories:
        try:
            directories[term] = api("GET", f"/subjects?term={term}")
        except httpx.HTTPError:
            directories[term] = None

    directory = directories.get(term)
    same_scope = view and view["source_mode"] == "live" and view["snapshot"]["term"] == term
    active = list(st.session_state.get("active_subjects", [])) if same_scope else []
    drafts = st.session_state.setdefault("subject_drafts", {})
    if not settings_open and term not in directories:
        # Mount the picker only after labels are known; Streamlit retains a chip's
        # initial display text even when its option's formatted name changes.
        return list(drafts.get(term, active))
    if directory:
        labels = {s["code"]: f"{s['code']} · {s['name']}" for s in directory["subjects"]}
    else:
        # A known applied scope remains usable even if the subject directory is offline.
        labels = {code: code for code in active}

    selected = [code for code in drafts.get(term, active or DEFAULT_SUBJECTS) if code in labels]
    widget_key = f"subject_picker_{term}" if directory else f"subject_fallback_{term}"
    if any(code not in labels for code in st.session_state.get(widget_key, [])):
        st.session_state[widget_key] = selected
    subjects = st.multiselect(
        t("院系（最多 4 个）"), list(labels), default=selected, format_func=labels.__getitem__,
        key=widget_key, placeholder=t("搜索院系名称或代码"), max_selections=4, disabled=not labels,
    )
    st.caption(t("按名称或代码搜索，例如 Computer Science 或 CS。"))
    if labels:
        drafts[term] = list(subjects)

    if settings_open and (directory is None or directory.get("stale")):
        if directory is None:
            st.caption(t("暂时无法加载此学期的完整院系列表。"))
        else:
            st.caption(t("正在使用此学期已保存的院系列表。"))
        if st.button(t("重试院系列表"), key="retry_subject_directory"):
            directories.pop(term, None)
            st.rerun()
    return subjects


def source_controls(view):
    settings = st.expander(
        t("学期、院系与模型设置"), expanded=view is None, key="source_settings", on_change="rerun"
    )
    with settings:
        left, right = st.columns(2)
        with left:
            st.markdown("**" + t("Cornell 公开课表") + "**")
            st.caption(t("按学期和院系载入 Cornell 官方发布的课程与上课时间。"))
        with right:
            provider_controls(view)
        left, right = st.columns(2)
        active_term = view["snapshot"]["term"] if view and view["source_mode"] == "live" else DEFAULT_TERM
        options = list(dict.fromkeys([active_term, DEFAULT_TERM, *st.session_state.get("terms", [])]))
        term = (
            left.selectbox(
                t("学期代码"),
                options,
                accept_new_options=True,
                help=t("可输入 Cornell 学期代码，例如 FA24 或 SP26。"),
                key="term_choice",
            )
            .strip()
            .upper()
        )
        with right:
            subjects = subject_picker(term, view, settings.open)
        if st.button(t("查看 Cornell 已公布的学期")):
            try:
                st.session_state.terms = api("GET", "/terms")["terms"]
                st.rerun()
            except httpx.HTTPError as exc:
                st.error(describe_error(exc))
        if view and (view.get("schedule") or st.session_state.get("history")):
            st.caption(t("开始新规划会清空当前对话与课表。"))
        model = (view or {}).get("model_mode", "cornell")
        if not view and st.session_state.get("personal_openai_key"):
            model = "live"
        pending = st.session_state.model_picker != model and model in MODEL_LABELS
        if st.button(t("使用所选来源开始新规划"), disabled=not subjects or pending):
            if not re.fullmatch(r"(FA|SP|SU|WI)\d{2}", term) or not 1 <= len(subjects) <= 4:
                st.error(t("请输入学期代码和 1 至 4 个院系代码。"))
            elif new_session("live", model, term, subjects):
                st.rerun()
        if view and view["source_mode"] == "live":
            st.caption(view["snapshot"]["source"])
            st.link_button(
                t("打开 Cornell 学期课表"),
                f"https://classes.cornell.edu/browse/roster/{quote(view['snapshot']['term'])}",
            )


def source_context(view):
    snap = view["snapshot"]
    real = view["source_mode"] == "live"
    title = "Cornell Class Roster" if real else t("合成课程示例")
    scope = ", ".join(st.session_state.get("active_subjects", []))
    if real and not scope:
        scope = ", ".join(sorted({c["id"].split()[0] for c in snap["courses"]}))
    details = [term_name(snap["term"]), scope, t("{count} 门课程", count=len(snap["courses"]))]
    st.html(
        '<div class="cc-source"><b>'
        + escape(title)
        + "</b>"
        + "".join(f"<span>{escape(d)}</span>" for d in details if d)
        + "</div>"
    )
    if (
        not real
        and st.button(t("用 Cornell 真实课程开始新规划"))
        and new_session("live", view["model_mode"], DEFAULT_TERM, DEFAULT_SUBJECTS)
    ):
        st.rerun()


def send(message, offline_message=None):
    request = (
        offline_message if offline_message and st.session_state.view["model_mode"] == "mock" else message
    )
    view = mutate("/preferences/parse", message=request.strip())
    if view:
        st.session_state.history.append(("user", message))
        feedback = view.get("message") or ""
        st.session_state.history.append(
            ("assistant", {"feedback": feedback, "question": view.get("question")})
        )
        if "fallback" in feedback.casefold():
            st.session_state.pop("connection_checked_at", None)
        st.rerun()


def send_example(message):
    send(t(message), offline_message=tr("en", message))


def chat_provider(mode):
    if mode == "cornell":
        return HOSTED_LABELS[mode].replace("Cornell AI Gateway · openai.gpt-", "Cornell AI · GPT-")
    if mode == "live":
        return HOSTED_LABELS[mode].replace("OpenAI gpt-", "OpenAI · GPT-")
    return t("本地规则解析")


def assistant_message(message, active_mode):
    """Separate the assistant's reply from the source label emitted by intake."""
    legacy = isinstance(message, str)
    feedback = message if legacy else message["feedback"]
    question = None if legacy else message.get("question")
    body, note = feedback, ""
    if feedback.startswith("Local privacy check:"):
        return t("请使用本地成绩单导入，或手动填写已修课程。"), t("本机处理")

    fallback = re.match(r"^Local demo fallback \(([^)]*)\) · ", feedback)
    if fallback:
        body = feedback[fallback.end() :]
        note = t("本地规则 · AI 暂不可用")
        status = re.search(r"\bHTTP [45][0-9]{2}\b", fallback[1])
        if status:
            note += f" ({status[0]})"
    else:
        for mode, label in (
            ("cornell", HOSTED_LABELS["cornell"]),
            ("live", HOSTED_LABELS["live"]),
            ("mock", "Local demo parser"),
        ):
            prefix = label + " · "
            if feedback.startswith(prefix):
                body = feedback[len(prefix) :]
                if mode != active_mode:
                    note = chat_provider(mode)
                break

    if legacy:
        return body, note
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
        return question, note
    fixed_replies = {
        "Review the interpreted profile before confirmation.": "已整理你的需求，请核对后生成课表。",
        "Review the proposed profile, then confirm to generate a timetable. 请核对需求后确认。": "已整理你的需求，请核对后生成课表。",
        "Try a credit range, required course, day off or topic, or edit the profile fields. 例如：12–15 学分，保留 DEMO 101。": "可以告诉我学分范围、必须保留的课程或空闲时段。也可以直接编辑需求。",
        "Check your credit bounds, days and weights. Your draft was preserved.": "请检查学分、空闲日和权重。已保留之前的需求。",
    }
    if body in fixed_replies:
        body = t(fixed_replies[body])
    return body or t("请核对选课需求。"), note


def chat(view):
    mode = view["model_mode"]
    st.html(
        f'<div class="cc-chat-heading"><h3>{escape(t("选课对话"))}</h3>'
        f"<small>{escape(chat_provider(mode))}</small></div>"
    )
    pending = st.session_state.get("model_picker") == "live" and mode != "live"
    disabled = not model_ready(view)
    if pending:
        st.caption(t("在模型设置中添加自己的 OpenAI 密钥以开始对话。"))
    history = st.session_state.history[-6:]
    if history:
        parts = [f'<div class="cc-messages" role="log" aria-label="{escape(t("选课对话记录"))}">']
        for role, message in history:
            speaker = t("你") if role == "user" else t("选课助手")
            display, note = (message, "") if role == "user" else assistant_message(message, mode)
            source = f"<small>{escape(note)}</small>" if note else ""
            parts.append(
                f'<div class="cc-turn {escape(role)}"><header><strong>{escape(speaker)}</strong>'
                f"{source}</header>{escape(display)}</div>"
            )
        st.html("".join(parts) + "</div>")
    else:
        st.write(t("你想修多少学分？哪些课要保留，哪些时段需要空出来？"))
        is_live = view["source_mode"] == "live"
        label = "试一句：12 到 15 学分，周五留空" if is_live else "试用示例 · 保留 DEMO 101，周五留空"
        if st.button(t(label), disabled=disabled):
            send_example(REAL_EXAMPLE if is_live else DEMO_EXAMPLE)
    if view.get("question") and re.search(FRIDAY, view["question"], re.IGNORECASE):
        with st.container(horizontal=True):
            if st.button(t("周五必须无课"), disabled=disabled):
                send_example("周五必须没有课。")
            if st.button(t("尽量留空即可"), disabled=disabled):
                send_example("周五尽量留空即可。")
    with st.container():
        value = st.chat_input(t("输入选课需求或修改意见"), max_chars=3000, key="planning_message", disabled=disabled)
    if value and value.strip():
        send(value)


def fields(view):
    src = view["draft"]
    updated = copy.deepcopy(src)
    prefix = f"profile_{view['session_id']}_{view['revision']}_"
    lower, upper, budget = st.columns(3)
    updated["min_credits"] = lower.number_input(
        t("最低学分"), min_value=0.0, value=float(src["min_credits"]), step=0.5, key=prefix + "lo"
    )
    updated["max_credits"] = upper.number_input(
        t("最高学分"), min_value=0.0, value=float(src["max_credits"]), step=0.5, key=prefix + "hi"
    )
    updated["weekly_hours"] = budget.number_input(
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
        initial = list(src[group])
        if group == "completed":
            initial = list(dict.fromkeys(initial + st.session_state.imported_ids))
        updated[group] = words(
            col.text_input(label, ", ".join(initial), key=prefix + group),
            group in {"pins", "excluded", "completed", "eligible"},
        )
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


def profile_editor(view):
    draft = view["draft"]
    with st.container(border=True):
        st.subheader(t("需求确认"))
        bounds = t(
            "{lo}–{hi} 学分",
            lo=display_credits(draft["min_credits"]),
            hi=display_credits(draft["max_credits"]),
        )
        rows = [(t("目标学分"), bounds)]
        if draft["pins"]:
            rows.append((t("固定课程"), ", ".join(draft["pins"])))
        for key, title in (("blocked", t("必须留空")), ("preferred_free_days", t("尽量留空"))):
            if key == "blocked":
                parts = []
                for block in draft[key]:
                    days = ", ".join(weekdays(locale())[d] for d in block["days"])
                    when = (
                        t("全天")
                        if (block["start"], block["end"]) == (0, 1440)
                        else time_label(block["start"]) + "–" + time_label(block["end"])
                    )
                    parts.append(days + " " + when)
                if parts:
                    rows.append((title, "; ".join(parts)))
            elif draft[key]:
                rows.append((title, ", ".join(weekdays(locale())[d] for d in draft[key])))
        if draft.get("interests"):
            rows.append((t("兴趣"), ", ".join(draft["interests"])))
        st.html(
            '<dl class="cc-facts">'
            + "".join(f"<dt>{escape(a)}</dt><dd>{escape(b)}</dd>" for a, b in rows)
            + "</dl>"
        )
        with st.expander(t("编辑学分、课程、时间与偏好")):
            st.caption(t("课程编号用逗号分隔。"))
            profile = fields(view)
        waiting = unresolved_friday(view.get("question"), profile)
        if waiting:
            st.caption(t("请在对话中选择周五必须无课或尽量留空，也可以在编辑区填写。"))
        if st.button(t("确认需求并生成课表"), type="primary", key="confirm_profile", disabled=waiting):
            if profile["min_credits"] > profile["max_credits"]:
                st.error(t("最高学分需要大于或等于最低学分。"))
            elif not any(profile["weights"].values()):
                st.error(t("至少一个偏好权重需要大于零。"))
            else:
                if mutate("/preferences/confirm", profile=profile):
                    result = mutate("/schedules/recommend")
                    if result:
                        st.session_state.imported_ids = []
                        st.session_state.detail = {}
                        st.rerun()
        with st.expander(t("导入本地成绩单或保存偏好")):
            file = st.file_uploader(
                t("文字型 PDF（仅本地提取课程编号）"), type="pdf", key="upload_" + view["session_id"]
            )
            if file and st.button(t("提取课程编号")):
                from coursecompass.agent.intake import extract_ids

                try:
                    ids = extract_ids(file.getvalue())
                    st.session_state.imported_ids = list(ids)
                    # Drop the local completed field so its next default includes these proposed IDs.
                    st.session_state.pop(f"profile_{view['session_id']}_{view['revision']}_completed", None)
                    if ids:
                        st.rerun()
                    else:
                        st.warning(t("未提取到课程编号，请手动填写已修课程。"))
                except (ValueError, TypeError, OSError):
                    st.warning(t("此文件无法提取，请手动填写已修课程。"))
            left, right = st.columns(2)
            if left.button(t("恢复我的本地偏好")) and mutate("/preferences/restore"):
                st.rerun()
            if right.button(t("保存已确认的偏好"), disabled=not view["confirmed"]) and mutate(
                "/preferences/save"
            ):
                st.rerun()


def preview_panel(view):
    pending = view.get("pending")
    if not pending:
        return
    with st.container(border=True):
        st.subheader(t("调整预览"))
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
        if added or removed:
            st.write(
                t(
                    "移除 {removed} ／ 加入 {added}",
                    removed=", ".join(removed) or t("无"),
                    added=", ".join(added) or t("无"),
                )
            )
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
                        st.caption(f"{pick['course_id']} · " + ("; ".join(meetings) or t("异步")))
        for reason in pending["errors"]:
            st.warning(localize_reason(str(reason), locale()))
        accept, cancel = st.columns(2)
        if accept.button(
            t("确认调整"), type="primary", disabled=bool(pending["errors"]) or not after
        ) and mutate(f"/schedules/changes/{pending['id']}/confirm"):
            st.session_state.detail = {}
            st.rerun()
        if cancel.button(t("取消调整")) and mutate(f"/schedules/changes/{pending['id']}/cancel"):
            st.rerun()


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
    with st.expander(t("选择其他教学班或手动指定替换课程")):
        options = [a["course_id"] for a in view["alternatives"]]
        if options:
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
    title, picker = st.columns([3, 1], vertical_alignment="center")
    with title:
        st.title("CourseCompass")
    if st.session_state.get("language") not in LANGUAGES:
        requested = st.query_params.get("lang", "en")
        st.session_state.language = requested if requested in LANGUAGES else "en"
    with picker:
        st.selectbox(t("语言"), list(LANGUAGES), format_func=LANGUAGES.__getitem__, key="language")
        if st.query_params.get("lang", "en") != locale():
            st.query_params["lang"] = locale()
    status = connection_status()
    if "view" not in st.session_state and not st.session_state.get("roster_load_attempted"):
        st.session_state.roster_load_attempted = True
        term, subjects = bookmarked_scope(st.query_params.get("term", DEFAULT_TERM), st.query_params.get_all("subject"))
        with st.spinner(t("正在读取 Cornell 的 {term} 课程…", term=term)):
            new_session("live", "live" if st.session_state.get("personal_openai_key") else "cornell", term, subjects)
    view = st.session_state.get("view")
    connection_controls(view, status)
    if view is None:
        st.warning(t("未能打开 Cornell 课表。请重试，或选择其他学期和院系。"))
        with st.container(horizontal=True):
            if st.button(t("重新载入 Cornell 课程")):
                st.session_state.roster_load_attempted = False
                st.rerun()
        source_controls(None)
        st.stop()
    source_context(view)
    source_controls(view)
    message = view.get("message") or ""
    if (
        message
        and view.get("status") not in ("intake", "confirmed")
        and not message.startswith(("Local demo", "OpenAI ", "Cornell ", "Local privacy"))
    ):
        translations = {
            "Timetable updated.": "已更新课表，可以继续查看或调整课程。",
            "Preview canceled. Your timetable is unchanged.": "已取消调整，保留原课表。",
            "Review the proposed course change.": "请核对下面的课程变动和学分，再确认调整。",
            "This change has scheduling blockers.": "这次调整不满足选课条件，请查看预览中的原因。",
            "Verified timetable.": "已生成并核验课表。",
            "Verified timetable; no supported preference score was available.": "已生成可行课表；现有资料不足以按偏好评分。",
            " Ranking covers verified offerings in the available catalog.": " 推荐范围限于已载入并可验证的课程。",
            " Search stopped at its limit; other choices may score higher.": " 已达到搜索上限，可能还有更符合偏好的组合。",
            "Saved soft preferences on this laptop.": "偏好已保存在这台电脑上。",
        }
        for original, localized in translations.items():
            message = message.replace(
                original, (" " if original.startswith(" ") else "") + t(localized.strip())
            )
        st.info(localize_reason(message, locale()))
    if view.get("schedule"):
        workspace(view)
        with st.expander(
            t("继续对话或修改需求"), expanded=bool(view.get("question") or view["draft"] != view["profile"])
        ):
            chat(view)
            profile_editor(view)
    else:
        if view.get("previous"):
            ids = [p["course_id"] for p in view["previous"]["picks"]]
            st.warning(t("此前课表需要重新验证：") + ", ".join(ids))
        conversation, summary = st.columns([1.5, 1], gap="large")
        with conversation:
            chat(view)
        with summary:
            profile_editor(view)


if __name__ == "__main__":
    main()
