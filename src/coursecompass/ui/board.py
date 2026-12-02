"""Accessible HTML weekly planner hosted by Streamlit's local component runtime."""

from __future__ import annotations

import math
from html import escape
from urllib.parse import urlsplit

import streamlit as st

DAYS = ("一", "二", "三", "四", "五", "六", "日")
COLORS = ("sage", "blue", "clay", "mauve", "olive")
CSS = """
:host {color-scheme:light;color:#202d28;font:15px/1.45 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif}
* {box-sizing:border-box}
h2,h3,p {margin:0}
button,a {font:inherit} button {cursor:pointer;color:inherit}
button:focus-visible,a:focus-visible {outline:3px solid #a64924;outline-offset:2px}
.board {display:grid;grid-template-columns:minmax(155px,.88fr) minmax(365px,2.5fr) minmax(185px,1.08fr);gap:12px;align-items:start}
.panel {background:#fffef9;border:1px solid #d4dacf;border-radius:10px;overflow:hidden;min-width:0}
.pad {padding:16px}
h2 {font-size:18px;letter-spacing:-.03em} h3 {font-size:14px}
.panelhead {display:flex;align-items:baseline;justify-content:space-between;gap:5px;margin-bottom:13px}
.meta,.hint {font-size:12px;color:#52645a}.hint {margin:7px 0 14px}
.card {padding:11px;margin:0 0 9px;background:#edf5ed;border:1px solid #cadbcb;border-radius:6px;cursor:grab}
.card.conflict {background:#f0efeb;border-color:#d9d7d0}
.card button,.facts button {background:none;border:0;padding:0;text-align:left}
.card .open {width:100%}.code {display:block;font-weight:730;letter-spacing:.02em;font-size:14px}
.name {display:block;color:#36473e;margin:3px 0 5px;overflow-wrap:anywhere;font-size:13px}
.conflicttext {color:#75401f;font-size:12px;display:block}
.try {margin-top:7px!important;text-decoration:underline;text-underline-offset:2px;font-size:12px!important;font-weight:600!important}
.week.dragover {outline:3px dashed #376c51;outline-offset:-4px}
.week {padding:16px 12px 12px}.week .panelhead {padding:0 2px}
.cal {display:grid;grid-template-columns:37px repeat(var(--days),minmax(0,1fr));min-width:0}
.dow {font-size:12px;font-weight:650;padding:6px 1px;text-align:center;border-bottom:1px solid #afbcb1}
.times,.day {height:var(--height);position:relative}
.times span {position:absolute;transform:translateY(-4px);font-size:10px;color:#52635a;left:0}
.day {border-left:1px solid #e2e6da;border-bottom:1px solid #d9dfd2;background:repeating-linear-gradient(to bottom,#dce3d8 0,#dce3d8 1px,transparent 1px,transparent var(--hour))}
.slot {position:absolute;left:2px;right:2px;border:0;border-left:3px solid var(--ink);border-radius:3px;background:var(--tint);color:var(--ink);padding:2px 3px;text-align:left;overflow:hidden;font-size:11px;line-height:1.2;font-weight:700}
.slot small {display:block;font-size:9px;font-weight:500;white-space:nowrap}
.sage {--ink:#285541;--tint:#dcebdc}.blue {--ink:#284c60;--tint:#dfedf3}.clay {--ink:#854622;--tint:#f5e4d4}.mauve {--ink:#594664;--tint:#eee4ec}.olive {--ink:#566124;--tint:#eaf0d6}
.legend {display:flex;flex-wrap:wrap;gap:5px;margin-top:12px}.legend button,.untimed button {background:#f4f5ec;border:1px solid #d5dcd1;border-radius:4px;padding:4px 7px;font-size:11px}
.untimed {margin-top:8px}.facts .detail-code {display:block;color:#315d43;font:700 12px/1.5 ui-monospace,monospace}
.facts .title {font:600 22px/1.12 Georgia,"PingFang SC",serif;letter-spacing:-.02em;margin:4px 0 12px;overflow-wrap:anywhere}
.facts p {font-size:13px;line-height:1.55;overflow-wrap:anywhere}.facts section {border-top:1px solid #dce1d7;margin-top:12px;padding-top:9px}
.facts h3 {margin-bottom:4px}.facts a {color:#285d45;text-underline-offset:2px}.facts li {font-size:12px}.facts ul {margin:4px 0;padding-left:18px}
@media(max-width:820px){.board {grid-template-columns:minmax(150px,.9fr) minmax(330px,2fr)}.facts {grid-column:1/-1}}
@media(max-width:560px){.board {display:flex;flex-direction:column}.panel {width:100%}.week {order:-1}.cal{grid-template-columns:29px repeat(var(--days),minmax(0,1fr))}.slot small{display:none}}
"""
JAVASCRIPT = """
export default function({parentElement, data, setTriggerValue}) {
  const host = parentElement.querySelector('.mount');
  host.innerHTML = data.markup;
  const fire = (type, courseId, pkg) => setTriggerValue('action', {
    type, course_id: courseId, package_id: pkg || null, revision: data.revision, nonce: crypto.randomUUID()
  });
  const week = host.querySelector('.week');
  host.querySelectorAll('button[data-action]').forEach(button => {
    button.onclick = () => fire(button.dataset.action,button.dataset.id,button.dataset.pkg);
  });
  host.querySelectorAll('[draggable=true]').forEach(card => {
    card.ondragstart = e => {
      e.dataTransfer.setData('application/x-coursecompass', card.dataset.id);
      e.dataTransfer.effectAllowed = 'copy';
    };
    card.ondragend = () => week.classList.remove('dragover');
  });
  week.ondragover = e => {
    if (e.dataTransfer.types.includes('application/x-coursecompass')) {
      e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; week.classList.add('dragover');
    }
  };
  week.ondragleave = e => { if (!week.contains(e.relatedTarget)) week.classList.remove('dragover'); };
  week.ondrop = e => {
    e.preventDefault(); week.classList.remove('dragover');
    const id = e.dataTransfer.getData('application/x-coursecompass');
    const card = Array.from(host.querySelectorAll('[draggable=true]')).find(c => c.dataset.id === id);
    if (card) fire('preview',id,card.dataset.pkg);
  };
}
"""


def h(value) -> str:
    return escape(str(value if value is not None else ""), quote=True)


def time_label(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def date_span(meeting):
    start, end = meeting.get("start_date"), meeting.get("end_date")
    return f" · {start or '…'} 至 {end or '…'}" if start or end else ""


def source_link(source) -> str:
    if not source:
        return ""
    if isinstance(source, dict):
        source = source.get("url") or source.get("label") or ""
    raw = str(source)
    try:
        parsed = urlsplit(raw)
        if parsed.scheme in {"http", "https"} and parsed.hostname:
            return f'<a href="{h(raw)}" target="_blank" rel="noopener noreferrer">{h(parsed.hostname)}</a>'
    except ValueError:
        pass
    return h(raw)


def display_credits(value) -> str:
    return f"{value:g}" if isinstance(value, (float, int)) else str(value)


def package_for(course, package_id):
    return next((p for p in course.get("packages", []) if p["id"] == package_id), {})


def course_button(course_id, label, *, css="", action="detail", package_id="", tooltip=""):
    return (
        f'<button type="button" class="{h(css)}" data-action="{h(action)}" '
        f'data-id="{h(course_id)}" data-pkg="{h(package_id or "")}" title="{h(tooltip)}">{label}</button>'
    )


def alternative_list(view, courses):
    cards = []
    for alt in view.get("alternatives", []):
        course_id = alt["course_id"]
        course = courses.get(course_id, {})
        conflicts = alt.get("conflicts") or []
        pkg = alt.get("package_id") or ""
        label = f'<span class="code">{h(course_id)}</span><span class="name">{h(course.get("title"))}</span>'
        text = (
            f"时间冲突 · {h('、'.join(map(str, conflicts)))}"
            if conflicts
            else h(alt.get("reason") or "查看课程详情")
        )
        cards.append(
            f'<article draggable="true" class="card {"conflict" if conflicts else ""}" data-id="{h(course_id)}" data-pkg="{h(pkg)}">'
            + course_button(course_id, label, css="open", tooltip="查看课程详情")
            + f'<span class="conflicttext">{text}</span>'
            + course_button(course_id, "预览调整", css="try", action="preview", package_id=pkg)
            + "</article>"
        )
    return (
        f'<aside class="panel pad"><div class="panelhead"><h2>候补课程</h2><span class="meta">{len(cards)} 门</span></div>'
        '<p class="hint">点课程看详情，拖入课表或点击「预览调整」。</p>'
        + ("".join(cards) or '<p class="hint">当前没有其他推荐课程。</p>')
        + "</aside>"
    )


def timetable(view, courses):
    schedule = view.get("schedule") or {"picks": [], "credits": 0}
    meetings, untimed, legend = [], [], []
    pins = (view.get("profile") or {}).get("pins", [])
    for index, pick in enumerate(schedule["picks"]):
        ident = pick["course_id"]
        pkg = package_for(courses.get(ident, {}), pick["package_id"])
        legend.append(course_button(ident, h(ident + (" · 固定" if ident in pins else ""))))
        if not pkg.get("meetings") and "async" in str(pkg.get("timing", "")).lower():
            untimed.append(course_button(ident, f"{h(ident)} · {h(display_credits(pick['credits']))} 学分"))
        for meeting in pkg.get("meetings", []):
            for day in meeting["days"]:
                meetings.append((day, meeting["start"], meeting["end"], ident, index, date_span(meeting)))
    first = min([9] + [m[1] // 60 for m in meetings])
    last = max([15] + [math.ceil(m[2] / 60) for m in meetings])
    day_count = max([5] + [m[0] + 1 for m in meetings])
    hours = max(1, last - first)
    height = max(275, hours * 38)
    header = '<div class="dow"></div>' + "".join(
        f'<div class="dow">周{day}</div>' for day in DAYS[:day_count]
    )
    times = "".join(
        f'<span style="top:{(hr - first) / hours * 100:.2f}%">{hr}:00</span>' for hr in range(first, last)
    )
    columns = []
    for day in range(day_count):
        blocks = []
        for d, start, end, ident, index, dates in meetings:
            if d != day:
                continue
            top = (start - first * 60) / (hours * 60) * 100
            span = (end - start) / (hours * 60) * 100
            span_label = f"{time_label(start)}–{time_label(end)}"
            # Different parts of term may share a clock slot. Stack their buttons side by side.
            overlap = [item for item in meetings if item[0] == d and start < item[2] and item[1] < end]
            position = overlap.index((d, start, end, ident, index, dates))
            lane = (
                f"left:calc({position / len(overlap) * 100:.2f}% + 1px);width:calc({100 / len(overlap):.2f}% - 2px);"
                if len(overlap) > 1
                else ""
            )
            title = f"{ident} 周{DAYS[d]} {span_label}{dates}"
            blocks.append(
                f'<button class="slot {COLORS[index % len(COLORS)]}" style="top:{top:.3f}%;height:{span:.3f}%;{lane}" '
                f'data-action="detail" data-id="{h(ident)}" aria-label="{h(title)}" title="{h(title)}">'
                f"{h(ident)}<small>{span_label}</small></button>"
            )
        columns.append('<div class="day">' + "".join(blocks) + "</div>")
    return (
        '<section class="panel week" aria-label="每周课表">'
        f'<div class="panelhead"><h2>每周课表</h2><span class="meta">{h(display_credits(schedule["credits"]))} 学分 · {len(schedule["picks"])} 门</span></div>'
        f'<div class="cal" style="--days:{day_count};--height:{height}px;--hour:{height / hours:.2f}px">{header}'
        f'<div class="times">{times}</div>{"".join(columns)}</div>'
        + (
            '<div class="untimed"><b>异步课程 · 无固定时间</b> ' + "".join(untimed) + "</div>"
            if untimed
            else ""
        )
        + '<div class="legend">'
        + "".join(legend)
        + "</div></section>"
    )


def course_details(course, reason, package_id=None):
    if not course:
        return '<aside class="panel pad facts"><h2>课程详情</h2><p class="hint">点选一门课程查看简介和依据。</p></aside>'
    items = []
    for p in course.get("packages", []):
        pieces = []
        for m in p.get("meetings", []):
            days = "、".join("周" + DAYS[d] for d in m["days"])
            pieces.append(f"{days} {time_label(m['start'])}–{time_label(m['end'])}{date_span(m)}")
        schedule = "；".join(pieces) or (
            "明确异步" if "async" in str(p.get("timing")).lower() else "时间待定"
        )
        bounds = [display_credits(p.get(k)) for k in ("credit_min", "credit_max")]
        credit = bounds[0] if bounds[0] == bounds[1] else "–".join(bounds)
        prefix = "当前 · " if len(course.get("packages", [])) > 1 and p["id"] == package_id else ""
        items.append(f"<li>{h(prefix + p['id'])} · {h(credit)} 学分<br>{h(schedule)}</li>")
    evidence = "".join(
        f"<li>{h(e.get('label') or '评价')} · {h(e.get('text'))} {source_link(e.get('source'))} {h(e.get('date') or '')}</li>"
        for e in course.get("evidence", [])
    )
    hours = course.get("workload_hours")
    workload = f"课外投入估计：{h(hours)} 小时/周" if hours is not None else "课外投入：缺少可核实数据"
    has_review = any(
        any(tag in e.get("label", "").lower() for tag in ("review", "rating", "评价"))
        for e in course.get("evidence", [])
    )
    missing = "" if has_review else "<p>暂无可引用的教学或难度评价。</p>"
    return (
        '<aside class="panel pad facts"><div class="panelhead"><h2>课程详情</h2></div>'
        f'<span class="detail-code">{h(course["id"])}</span><div class="title">{h(course.get("title"))}</div>'
        f"<p>{h(course.get('description') or '尚无课程简介。')}</p><section><h3>授课与学分</h3>"
        f"<p>{h(course.get('instructor') or '教师待公布')}</p><ul>{''.join(items)}</ul></section>"
        f"<section><h3>推荐依据</h3><p>{h(reason or '可查看课程信息并与个人偏好对照。')}</p></section>"
        f"<section><h3>评价与投入</h3><p>{workload}</p>{missing}{('<ul>' + evidence + '</ul>') if evidence else ''}</section>"
        f"<section><h3>课程来源</h3><p>{source_link(course.get('source')) or '暂无来源记录'}</p></section></aside>"
    )


def board_markup(view, selected, detail=None):
    courses = {c["id"]: c for c in view["snapshot"]["courses"]}
    detail = detail or {}
    picked = (view.get("schedule") or {}).get("picks", [])
    pkg = next((p["package_id"] for p in picked if p["course_id"] == selected), None)
    return (
        '<div class="board">'
        + alternative_list(view, courses)
        + timetable(view, courses)
        + course_details(detail.get("course") or courses.get(selected), detail.get("reason"), pkg)
        + "</div>"
    )


def show_board(view, selected, detail):
    board = st.components.v2.component(
        "weekly_course_board", html='<div class="mount"></div>', css=CSS, js=JAVASCRIPT
    )
    result = board(
        data={"markup": board_markup(view, selected, detail), "revision": view["revision"]},
        key="course_board",
        on_action_change=lambda: None,
    )
    return result.action
