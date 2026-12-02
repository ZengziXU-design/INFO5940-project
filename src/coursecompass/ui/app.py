"""Local CourseCompass planning interface. Run with Streamlit."""

from __future__ import annotations

import copy
import os
import re
from html import escape
from urllib.parse import quote

import httpx
import streamlit as st

from coursecompass.ui.board import DAYS, display_credits, package_for, show_board, time_label

API = os.environ.get("COURSECOMPASS_API_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")
WEIGHTS = {
    "interest": "兴趣",
    "relevance": "目标相关性",
    "convenience": "时间便利",
    "workload": "课外投入",
    "difficulty": "难度",
    "teaching": "教学质量",
}
MODEL_LABELS = {"mock": "本地规则解析", "cornell": "Cornell 课程网关", "live": "OpenAI 模型"}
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
.cc-turn strong {display:block;font-size:.81rem;line-height:1.5;color:#465a66}
.cc-source {padding:.65rem 0 .85rem; border-bottom:1px solid #bac8ce; display:flex; align-items:baseline; flex-wrap:wrap; gap:.25rem 1.1rem}
.cc-source b {font-size:1.02rem}.cc-source span {font-size:.95rem}
.cc-facts {display:grid; grid-template-columns:max-content minmax(0,1fr); margin:.2rem 0 .4rem;gap:.35rem .9rem; font-size:1rem}
.cc-facts dd {margin:0; overflow-wrap:anywhere; font-weight:600}
@media(max-width:700px){[data-testid="stMainBlockContainer"]{padding-top:1.7rem}.cc-turn{max-width:98%}}
</style>
"""

SEASONS = {"FA": "秋季", "SP": "春季", "SU": "夏季", "WI": "冬季"}


def term_name(term):
    if re.fullmatch(r"(FA|SP|SU|WI)\d{2}", term):
        return f"20{term[2:]} {SEASONS[term[:2]]}（{term}）"
    return "课堂示例" if term == "DEMO" else term


def api(method, path, **kwargs):
    with httpx.Client(timeout=httpx.Timeout(65, connect=5), trust_env=False) as client:
        response = client.request(method, API + path, **kwargs)
    response.raise_for_status()
    return response.json()


def describe_error(exc):
    if isinstance(exc, httpx.HTTPStatusError):
        try:
            detail = exc.response.json().get("detail")
            if isinstance(detail, str):
                return detail
            if isinstance(detail, list):
                return "；".join(str(e.get("msg", "字段无效")) for e in detail if isinstance(e, dict))
        except ValueError:
            pass
        return f"API 返回 HTTP {exc.response.status_code}。"
    return "本机规划服务没有响应。请确认 FastAPI 服务已启动，再重试。"


def set_view(view):
    st.session_state.view = view
    return view


def mutate(path, **fields):
    view = st.session_state.view
    body = {"session_id": view["session_id"], "revision": view["revision"], **fields}
    try:
        return set_view(api("POST", path, json=body))
    except httpx.HTTPError as exc:
        st.error(describe_error(exc))
        # A timeout may follow a server-side commit. Re-read before offering a retry.
        if isinstance(exc, httpx.RequestError) or exc.response.status_code == 409:
            try:
                set_view(api("GET", "/sessions/" + view["session_id"]))
            except httpx.HTTPError:
                pass
        return None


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
    st.session_state.history = []
    st.session_state.selected = None
    st.session_state.detail = {}
    st.session_state.last_action = None
    st.session_state.imported_ids = []
    return True


def words(value, uppercase=False):
    chunks = [entry.strip() for entry in re.split(r"[,，;；\n]+", value) if entry.strip()]
    return list(dict.fromkeys(c.upper() if uppercase else c for c in chunks))


def source_controls(view):
    with st.expander("更改学期与来源", expanded=view is None):
        left, right = st.columns(2)
        source = left.radio(
            "课程来源", ["Cornell 公开课表", "离线课堂示例"], horizontal=True, key="source_picker"
        )
        model = right.radio(
            "对话方式", list(MODEL_LABELS), format_func=MODEL_LABELS.__getitem__, horizontal=True, key="model_picker"
        )
        if model == "cornell":
            st.caption(
                "可使用已连接的课程 Codespace，或双击 Connect-Cornell.command 在本机配置课程密钥。"
                "开始新规划后，选课消息将通过 Cornell 网关发送给 GPT-4o。"
            )
        elif model == "live":
            st.caption("需要本地 API 密钥和调用许可。选课消息和必要的规划信息将交给 OpenAI。")
        term, subjects = "DEMO", []
        if source == "Cornell 公开课表":
            left, right = st.columns(2)
            options = list(dict.fromkeys([DEFAULT_TERM, *st.session_state.get("terms", [])]))
            term = (
                left.selectbox(
                    "学期代码",
                    options,
                    accept_new_options=True,
                    help="可输入 Cornell 学期代码，例如 FA24 或 SP26。",
                )
                .strip()
                .upper()
            )
            subjects = words(
                right.text_input(
                    "院系代码（最多 4 个）", "INFO", help="多个代码之间使用逗号，例如 INFO, CS。"
                ),
                True,
            )
            if st.button("查看 Cornell 已公布的学期"):
                try:
                    st.session_state.terms = api("GET", "/terms")["terms"]
                    st.rerun()
                except httpx.HTTPError as exc:
                    st.error(describe_error(exc))
        if view and (view.get("schedule") or st.session_state.get("history")):
            st.caption("开始新规划会清空当前对话与课表。")
        if st.button("使用所选来源开始新规划"):
            if source == "Cornell 公开课表" and (
                not re.fullmatch(r"(FA|SP|SU|WI)\d{2}", term) or not 1 <= len(subjects) <= 4
            ):
                st.error("请输入学期代码和 1 至 4 个院系代码。")
            elif new_session(
                "live" if source == "Cornell 公开课表" else "demo",
                model,
                term,
                subjects,
            ):
                st.rerun()
        if view and view["source_mode"] == "live":
            st.caption(view["snapshot"]["source"])
            st.link_button(
                "打开 Cornell 学期课表",
                f"https://classes.cornell.edu/browse/roster/{quote(view['snapshot']['term'])}",
            )


def source_context(view):
    snap = view["snapshot"]
    real = view["source_mode"] == "live"
    title = "Cornell Class Roster" if real else "合成课程示例"
    scope = "、".join(st.session_state.get("active_subjects", []))
    if real and not scope:
        scope = "、".join(sorted({c["id"].split()[0] for c in snap["courses"]}))
    mode = MODEL_LABELS[view["model_mode"]]
    details = [term_name(snap["term"]), scope, f"{len(snap['courses'])} 门课程", mode]
    st.html(
        '<div class="cc-source"><b>'
        + escape(title)
        + "</b>"
        + "".join(f"<span>{escape(d)}</span>" for d in details if d)
        + "</div>"
    )
    if (
        not real
        and st.button("用 Cornell 真实课程开始新规划")
        and new_session("live", view["model_mode"], DEFAULT_TERM, DEFAULT_SUBJECTS)
    ):
        st.rerun()


def send(message):
    view = mutate("/preferences/parse", message=message.strip())
    if view:
        st.session_state.history.append(("user", message))
        feedback = view.get("message") or ""
        question = view.get("question") or ""
        if question and re.search("friday", question, re.IGNORECASE) and "这一天" in question:
            reply = "周五必须全天没有课，还是希望尽量留空？"
        elif question:
            reply = question
        elif "Review the proposed profile" in feedback:
            reply = "已整理你的需求，请核对后生成课表。"
        elif "Try a credit range" in feedback:
            reply = "可以告诉我学分范围、必须保留的课程或空闲时段。也可以直接编辑需求。"
        else:
            reply = feedback.removeprefix("Local demo parser · ") or "请核对选课需求。"
        if "fallback" in feedback.casefold() or "降级" in feedback:
            reply = "模型暂时无法连接，已使用本地规则。 " + reply
        elif feedback.startswith("Cornell AI Gateway · ") and reply != feedback:
            # A clarification replaces the response text, but keep its actual source visible.
            provider = feedback.split(" · ", 2)[:2]
            reply = " · ".join([*provider, reply])
        st.session_state.history.append(("assistant", reply))
        st.rerun()


def chat(view):
    st.subheader("选课对话")
    history = st.session_state.history[-6:]
    if history:
        parts = ['<div class="cc-messages" role="log" aria-label="选课对话记录">']
        for role, message in history:
            speaker = "你" if role == "user" else "选课助手"
            parts.append(f'<div class="cc-turn {role}"><strong>{speaker}</strong>{escape(message)}</div>')
        st.html("".join(parts) + "</div>")
    else:
        st.write("你想修多少学分？哪些课要保留，哪些时段需要空出来？")
        is_live = view["source_mode"] == "live"
        label = "试一句：12 到 15 学分，周五留空" if is_live else "试用示例 · 保留 DEMO 101，周五留空"
        if st.button(label):
            send(REAL_EXAMPLE if is_live else DEMO_EXAMPLE)
    if view.get("question") and re.search(r"(friday|周五|星期五)", view["question"], re.IGNORECASE):
        with st.container(horizontal=True):
            if st.button("周五必须无课"):
                send("周五必须没有课。")
            if st.button("尽量留空即可"):
                send("周五尽量留空即可。")
    # A non-root container keeps the input beside the messages at all screen sizes.
    with st.container():
        value = st.chat_input("输入选课需求或修改意见", max_chars=3000)
    if value and value.strip():
        send(value)


def fields(view):
    src = view["draft"]
    updated = copy.deepcopy(src)
    prefix = f"profile_{view['session_id']}_{view['revision']}_"
    lower, upper, budget = st.columns(3)
    updated["min_credits"] = lower.number_input(
        "最低学分", min_value=0.0, value=float(src["min_credits"]), step=0.5, key=prefix + "lo"
    )
    updated["max_credits"] = upper.number_input(
        "最高学分", min_value=0.0, value=float(src["max_credits"]), step=0.5, key=prefix + "hi"
    )
    updated["weekly_hours"] = budget.number_input(
        "每周课外时间（小时）",
        min_value=0.0,
        value=None if src.get("weekly_hours") is None else float(src["weekly_hours"]),
        placeholder="可选",
        step=0.5,
        key=prefix + "hours",
    )
    left, right = st.columns(2)
    for group, label, col in [
        ("pins", "固定课程", left),
        ("excluded", "排除课程", right),
        ("completed", "已修课程", left),
        ("eligible", "已确认满足先修的课程", right),
        ("interests", "兴趣", left),
        ("goals", "学习或职业目标", right),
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
        "整天必须无课",
        range(7),
        sorted(whole_days),
        format_func=lambda d: "周" + DAYS[d],
        key=prefix + "days",
    )
    updated["blocked"] = other_blocks + ([{"days": chosen, "start": 0, "end": 1440}] if chosen else [])
    if other_blocks:
        st.caption(
            "保留的其他禁排时段："
            + "；".join(
                "、".join("周" + DAYS[d] for d in block["days"])
                + " "
                + time_label(block["start"])
                + "–"
                + time_label(block["end"])
                for block in other_blocks
            )
        )
    updated["preferred_free_days"] = st.multiselect(
        "优先留空（可权衡）",
        range(7),
        src["preferred_free_days"],
        format_func=lambda d: "周" + DAYS[d],
        key=prefix + "prefdays",
    )
    with st.expander("偏好权重与浮动学分"):
        columns = st.columns(3)
        updated["weights"] = {
            key: columns[i % 3].number_input(
                label, min_value=0.0, value=float(src["weights"][key]), key=prefix + key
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
                "指定浮动学分的课程",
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
                    f"{cid} 学分（{bounds}）",
                    min_value=0.0,
                    value=None if val is None else float(val),
                    step=0.5,
                    key=prefix + cid,
                )
                if selected is not None:
                    updated["credit_choices"][cid] = selected
    return updated


def unresolved_friday(question, profile):
    if not question or not re.search(r"friday|周五|星期五", question, re.IGNORECASE):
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
        st.subheader("需求确认")
        bounds = f"{display_credits(draft['min_credits'])}–{display_credits(draft['max_credits'])} 学分"
        rows = [("目标学分", bounds)]
        if draft["pins"]:
            rows.append(("固定课程", "、".join(draft["pins"])))
        for key, title in (("blocked", "必须留空"), ("preferred_free_days", "尽量留空")):
            if key == "blocked":
                parts = []
                for block in draft[key]:
                    days = "、".join("周" + DAYS[d] for d in block["days"])
                    when = (
                        "全天"
                        if (block["start"], block["end"]) == (0, 1440)
                        else time_label(block["start"]) + "–" + time_label(block["end"])
                    )
                    parts.append(days + " " + when)
                if parts:
                    rows.append((title, "；".join(parts)))
            elif draft[key]:
                rows.append((title, "、".join("周" + DAYS[d] for d in draft[key])))
        if draft.get("interests"):
            rows.append(("兴趣", "、".join(draft["interests"])))
        st.html(
            '<dl class="cc-facts">'
            + "".join(f"<dt>{escape(a)}</dt><dd>{escape(b)}</dd>" for a, b in rows)
            + "</dl>"
        )
        with st.expander("编辑学分、课程、时间与偏好"):
            st.caption("课程编号用逗号分隔。")
            profile = fields(view)
        waiting = unresolved_friday(view.get("question"), profile)
        if waiting:
            st.caption("请在对话中选择周五必须无课或尽量留空，也可以在编辑区填写。")
        if st.button("确认需求并生成课表", type="primary", key="confirm_profile", disabled=waiting):
            if profile["min_credits"] > profile["max_credits"]:
                st.error("最高学分需要大于或等于最低学分。")
            elif not any(profile["weights"].values()):
                st.error("至少一个偏好权重需要大于零。")
            else:
                if mutate("/preferences/confirm", profile=profile):
                    result = mutate("/schedules/recommend")
                    if result:
                        st.session_state.imported_ids = []
                        st.session_state.detail = {}
                        st.rerun()
        with st.expander("导入本地成绩单或保存偏好"):
            file = st.file_uploader(
                "文字型 PDF（仅本地提取课程编号）", type="pdf", key="upload_" + view["session_id"]
            )
            if file and st.button("提取课程编号"):
                from coursecompass.agent.intake import extract_ids

                try:
                    ids = extract_ids(file.getvalue())
                    st.session_state.imported_ids = list(ids)
                    # Drop the local completed field so its next default includes these proposed IDs.
                    st.session_state.pop(f"profile_{view['session_id']}_{view['revision']}_completed", None)
                    if ids:
                        st.rerun()
                    else:
                        st.warning("未提取到课程编号，请手动填写已修课程。")
                except (ValueError, TypeError, OSError):
                    st.warning("此文件无法提取，请手动填写已修课程。")
            left, right = st.columns(2)
            if left.button("恢复我的本地偏好") and mutate("/preferences/restore"):
                st.rerun()
            if right.button("保存已确认的偏好", disabled=not view["confirmed"]) and mutate(
                "/preferences/save"
            ):
                st.rerun()


def preview_panel(view):
    pending = view.get("pending")
    if not pending:
        return
    with st.container(border=True):
        st.subheader("调整预览")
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
            st.write("移除 " + ("、".join(removed) or "无") + "　／　加入 " + ("、".join(added) or "无"))
        if after:
            st.write(f"总学分 {display_credits(old['credits'])} → {display_credits(after['credits'])}")
            courses = {c["id"]: c for c in view["snapshot"]["courses"]}
            for schedule, ids in ((old, removed), (after, added)):
                for pick in schedule["picks"]:
                    if pick["course_id"] in ids:
                        pkg = package_for(courses[pick["course_id"]], pick["package_id"])
                        meetings = [
                            "、".join("周" + DAYS[d] for d in m["days"])
                            + " "
                            + time_label(m["start"])
                            + "–"
                            + time_label(m["end"])
                            for m in pkg.get("meetings", [])
                        ]
                        st.caption(f"{pick['course_id']} · " + ("；".join(meetings) or "异步"))
        for reason in pending["errors"]:
            st.warning(str(reason))
        accept, cancel = st.columns(2)
        if accept.button(
            "确认调整", type="primary", disabled=bool(pending["errors"]) or not after
        ) and mutate(f"/schedules/changes/{pending['id']}/confirm"):
            st.session_state.detail = {}
            st.rerun()
        if cancel.button("取消调整") and mutate(f"/schedules/changes/{pending['id']}/cancel"):
            st.rerun()


def workspace(view):
    courses = view["snapshot"]["courses"]
    picks = view["schedule"]["picks"]
    selected = st.session_state.selected or (picks[0]["course_id"] if picks else None)
    # Opening actual hosted explanations requires a student-initiated selection.
    if (
        selected
        and selected not in st.session_state.detail
        and (view["model_mode"] == "mock" or st.session_state.selected)
    ):
        try:
            st.session_state.detail[selected] = api(
                "GET", "/courses/" + quote(selected, safe=""), params={"session_id": view["session_id"]}
            )
        except httpx.HTTPError:
            st.caption("暂时仅显示课表来源中的课程资料。")
    preview_panel(view)
    event = show_board(view, selected, st.session_state.detail.get(selected, {}))
    if event and event != st.session_state.last_action:
        st.session_state.last_action = event
        if event.get("revision") != view["revision"]:
            st.warning("课表已经更新，请重新选择课程。")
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
    with st.expander("选择其他教学班或手动指定替换课程"):
        options = [a["course_id"] for a in view["alternatives"]]
        if options:
            incoming = st.selectbox("候补课程编号", options)
            course = next(c for c in courses if c["id"] == incoming)
            pkg = st.selectbox(
                "候补教学班",
                [None] + [p["id"] for p in course["packages"]],
                format_func=lambda v: v or "自动选择",
            )
            outgoing = st.selectbox(
                "移除课程", [None] + [p["course_id"] for p in picks], format_func=lambda v: v or "自动检查"
            )
            if st.button("预览指定调整") and mutate(
                "/schedules/edits/preview", course_id=incoming, package_id=pkg, outgoing_id=outgoing
            ):
                st.rerun()


def main():
    st.set_page_config(
        page_title="CourseCompass · 选课工作台",
        page_icon="🗓",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.html(APP_CSS)
    st.title("CourseCompass")
    if "view" not in st.session_state and not st.session_state.get("roster_load_attempted"):
        st.session_state.roster_load_attempted = True
        with st.spinner("正在读取 Cornell 2027 春季 INFO 课程…"):
            new_session("live", "mock", DEFAULT_TERM, DEFAULT_SUBJECTS)
    view = st.session_state.get("view")
    if view is None:
        st.warning("未能打开 Cornell 课表。可以重试、选择其他学期，或使用离线课堂示例。")
        with st.container(horizontal=True):
            if st.button("重新载入 Cornell 课程"):
                st.session_state.roster_load_attempted = False
                st.rerun()
            if st.button("使用离线课堂示例") and new_session("demo", "mock", "DEMO", []):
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
            message = message.replace(original, localized)
        st.info(message)
    if view.get("schedule"):
        workspace(view)
        with st.expander(
            "继续对话或修改需求", expanded=bool(view.get("question") or view["draft"] != view["profile"])
        ):
            chat(view)
            profile_editor(view)
    else:
        if view.get("previous"):
            ids = [p["course_id"] for p in view["previous"]["picks"]]
            st.warning("此前课表需要重新验证：" + "、".join(ids))
        conversation, summary = st.columns([1.5, 1], gap="large")
        with conversation:
            chat(view)
        with summary:
            profile_editor(view)


if __name__ == "__main__":
    main()
