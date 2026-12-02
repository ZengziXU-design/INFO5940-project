"""Local CourseCompass planning interface. Run with Streamlit."""

from __future__ import annotations

import copy
import os
import re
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
EXAMPLE = "I need 12 to 15 credits. Keep DEMO 101. I want Fridays free."
EXAMPLE_REPLY = "Friday off is a hard requirement. No Friday classes."
APP_CSS = """
<style>
.stApp{background:#f6f5ee;color:#1d3128}
[data-testid=stHeader]{background:transparent}
[data-testid=stMainBlockContainer]{max-width:1440px;padding-top:3rem;padding-bottom:4rem}
[data-testid=stSidebar]{background-color:#e9eee5}
[data-testid=stMain] h1{font-family:Georgia,"Times New Roman",serif;font-weight:500;font-size:clamp(38px,5vw,65px);line-height:1.04;letter-spacing:-.055em;color:#193b2b}
[data-testid=stMain] h2,[data-testid=stMain] h3{color:#213e31}
[data-testid=stMain] h2{font-size:1.45rem;letter-spacing:-.035em}
.stButton>button[kind=primary],.stFormSubmitButton>button[kind=primary]{background:#285c43;color:white;border-color:#285c43}
.stButton>button:focus-visible,.stFormSubmitButton>button:focus-visible{outline:3px solid #9c4b25}
[data-testid=stForm]{background:#fffcf5;border:1px solid #cdd7c8}
[data-testid=stSidebar] a{color:#285c43}
</style>
"""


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
    st.session_state.history = []
    st.session_state.selected = None
    st.session_state.detail = {}
    st.session_state.last_action = None
    st.session_state.imported_ids = []
    return True


def words(value, uppercase=False):
    chunks = [entry.strip() for entry in re.split(r"[,，;；\n]+", value) if entry.strip()]
    return list(dict.fromkeys(c.upper() if uppercase else c for c in chunks))


def sidebar():
    with st.sidebar:
        st.header("会话设置")
        source = st.radio("课程数据", ["课堂示例", "Cornell Class Roster"])
        model = st.radio("对话来源", ["离线模拟", "OpenAI · 真实模型"])
        if model.startswith("OpenAI"):
            st.caption("将发送选课消息和必要的规划信息。需要 API 密钥与付费调用许可。")
        term, subjects = "DEMO", ["INFO"]
        if source != "课堂示例":
            if st.button("载入公开学期"):
                try:
                    st.session_state.terms = api("GET", "/terms")["terms"]
                except httpx.HTTPError as exc:
                    st.error(describe_error(exc))
            if st.session_state.get("terms"):
                term = st.selectbox("学期", list(reversed(st.session_state.terms)))
            else:
                term = st.text_input("学期代码", "FA24").strip().upper()
            subjects = words(st.text_input("课程院系（逗号分隔）", "INFO"), True)
        if st.button("以这些设置开始新会话") and new_session(
            "demo" if source == "课堂示例" else "live",
            "mock" if model == "离线模拟" else "live",
            term,
            subjects,
        ):
            st.rerun()


def send(message):
    view = mutate("/preferences/parse", message=message.strip())
    if view:
        st.session_state.history.append(("user", message))
        message = view.get("message") or ""
        question = view.get("question") or ""
        if "fallback" in message.casefold() or "降级" in message:
            reply = message if question in message else f"{message}\n{question}"
        else:
            reply = question or message or "请核对选课需求。"
        st.session_state.history.append(("assistant", reply))
        st.rerun()


def chat(view):
    with st.container():
        st.subheader("和选课助手对话")
        if not st.session_state.history:
            st.caption("告诉我想修几学分、要保留哪些课，以及一周里哪些时段需要空出来。")
        for role, message in st.session_state.history[-6:]:
            with st.chat_message(role):
                st.text(message)
        if (
            not st.session_state.history
            and view["source_mode"] == "demo"
            and st.button("试用示例 · 保留 DEMO 101，周五留空")
        ):
            send(EXAMPLE)
        if view.get("question"):
            st.info(view["question"])
            if re.search(r"(friday|周五|星期五)", view["question"], re.IGNORECASE) and st.button(
                "周五必须无课"
            ):
                send(EXAMPLE_REPLY)
        value = st.chat_input("输入选课需求或修改意见", max_chars=4000)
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
            st.caption("浮动学分课程要先选定学分，才能进入推荐或换课预览。")
            for c in variable:
                bounds = ", ".join(
                    dict.fromkeys(str(p["credit_min"]) + "–" + str(p["credit_max"]) for p in c["packages"])
                )
                val = src["credit_choices"].get(c["id"])
                selected = st.number_input(
                    f"{c['id']} 学分（{bounds}）",
                    min_value=0.0,
                    value=None if val is None else float(val),
                    step=0.5,
                    key=prefix + c["id"],
                )
                if selected is None:
                    updated["credit_choices"].pop(c["id"], None)
                else:
                    updated["credit_choices"][c["id"]] = selected
    return updated


def profile_editor(view):
    draft = view["draft"]
    has_work = bool(view.get("schedule"))
    changed = view["profile"] != draft or bool(view.get("question"))
    with st.expander("核对或编辑选课需求", expanded=not has_work or changed):
        st.write(
            f"{draft['term']}　·　{display_credits(draft['min_credits'])}–{display_credits(draft['max_credits'])} 学分"
            + ("　·　固定 " + "、".join(draft["pins"]) if draft["pins"] else "")
        )
        if draft["blocked"]:
            parts = []
            for block in draft["blocked"]:
                days = "、".join("周" + DAYS[d] for d in block["days"])
                when = (
                    "全天"
                    if (block["start"], block["end"]) == (0, 1440)
                    else time_label(block["start"]) + "–" + time_label(block["end"])
                )
                parts.append(days + " " + when)
            st.caption("必须留空：" + "；".join(parts))
        with st.expander("编辑学分、课程、时间与偏好"):
            st.caption("课程编号用逗号分隔。")
            profile = fields(view)
        if view.get("question"):
            st.caption("可先在对话中回答澄清问题，或在这里明确填写对应条件后确认。")
        if st.button("确认需求并生成课表", type="primary", key="confirm_profile"):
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
                "/schedules/edits/preview", course_id=event["course_id"], package_id=event.get("package_id")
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
    sidebar()
    if "view" not in st.session_state and not new_session("demo", "mock", "DEMO", ["INFO"]):
        if st.button("重新连接规划服务"):
            st.rerun()
        st.stop()
    view = st.session_state.view
    st.title("CourseCompass")
    source_name = "合成课程示例" if view["source_mode"] == "demo" else "Cornell 公开课表"
    model_name = "离线模拟对话" if view["model_mode"] == "mock" else "OpenAI 真实模型"
    st.caption(f"选课工作台　/　{view['snapshot']['term']}　·　{source_name}　·　{model_name}")
    if view["source_mode"] == "live":
        st.caption(f"课表快照 · {view['snapshot']['source']}")
    if view.get("message") and view.get("status") != "intake":
        st.info(view["message"])
    if view.get("schedule"):
        workspace(view)
    elif view.get("previous"):
        ids = [p["course_id"] for p in view["previous"]["picks"]]
        st.warning("此前课表需要重新验证：" + "、".join(ids))
    chat(view)
    profile_editor(view)


if __name__ == "__main__":
    main()
