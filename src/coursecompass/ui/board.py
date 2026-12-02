"""Accessible HTML weekly planner hosted by Streamlit's local component runtime."""

from __future__ import annotations

import math
from html import escape
from urllib.parse import urlsplit

import streamlit as st

DAYS = ("一", "二", "三", "四", "五", "六", "日")
COLORS = ("sage", "blue", "clay", "mauve", "olive")
CSS = """
:host {color-scheme:light;color:#172d3a;font:15px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
* {box-sizing:border-box}
.board {--ink:#172d3a;--muted:#415765;--edge:#c4cfd5;--wine:#9f263e;display:grid;grid-template-columns:minmax(218px,1.05fr) minmax(400px,2.3fr) minmax(235px,1.15fr);gap:14px;align-items:start;color:var(--ink)}
h2,h3,p,ul {margin:0}
h2 {font-size:19px;line-height:1.25;font-weight:750}
h3 {font-size:15px;line-height:1.45}
button,input,select,summary {font:inherit;color:var(--ink)}
button,summary,select {cursor:pointer}
button,a,input,select,summary {scroll-margin:12px}
:focus-visible {outline:3px solid #146182;outline-offset:2px}
.panel {overflow:hidden;min-width:0;background:#fff;border:1px solid var(--edge);border-radius:10px}
.panelhead {display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:4px 8px;padding:15px 16px 10px}
.meta,.hint,.status,.field-label {font-size:13px;line-height:1.45;color:var(--muted)}
.hint {margin:0 16px 12px}
.candidate-controls {padding:0 14px 12px}
input[type="search"],select {border:1px solid #9aabb5;border-radius:5px;background:#fff;padding:7px 9px;max-width:100%;width:100%;color:var(--ink)}
input::placeholder {color:#526875;opacity:1}
.candidate-results {max-height:clamp(330px,49vh,570px);overflow:auto;overscroll-behavior:contain;scrollbar-gutter:stable;padding:0 10px 8px}
.card {margin:2px 0 6px;padding:9px 10px 10px;border-left:3px solid transparent;background:#f3f6f8;border-radius:4px}
.card[draggable="true"] {cursor:grab}
.card.conflict,.card.blocked {background:#f3f3f2}
.card[aria-current="true"] {border-left-color:var(--wine);background:#fcf2f4}
.card .open {display:block;width:100%;padding:2px 0;text-align:left;border:0;background:transparent}
.code {display:block;font-weight:750;line-height:1.35;font-size:15px}
.name {display:block;overflow-wrap:anywhere;margin-top:2px;color:#263d4b;font-size:14px}
.status {margin-top:5px}
.conflicttext {color:#784429}
button.try {display:inline-block;margin-top:7px;background:#fff;color:#822039;border:1px solid #ae6373;border-radius:5px;padding:4px 10px;font-size:13px;font-weight:650}
button.try:hover {color:white;background:#842139}
.card .field-label {display:block;margin:6px 0 2px}
.card select {font-size:13px}
.empty {padding:12px;color:var(--muted);font-size:14px}
[hidden] {display:none!important}
.week {padding-bottom:13px}
.week.dragover {outline:3px dashed #9f263e;outline-offset:-4px}
.calendar-scroll {overflow-x:auto;padding:0 9px}
.cal {display:grid;grid-template-columns:44px repeat(var(--days),minmax(53px,1fr));min-width:calc(44px + var(--days) * 53px)}
.dow {font-size:13px;font-weight:700;padding:7px 1px;text-align:center;background:#f0f4f6;border-bottom:1px solid #a5b3bb}
.times,.day {height:var(--height);position:relative}
.times span {position:absolute;transform:translateY(-2px);font-size:11px;color:var(--muted);left:1px;font-variant-numeric:tabular-nums}
.day {border-left:1px solid #d8e0e4;border-bottom:1px solid #c3d0d7;background:repeating-linear-gradient(to bottom,#cbd6db 0,#cbd6db 1px,transparent 1px,transparent var(--hour))}
.slot {position:absolute;left:2px;right:2px;border:0;border-left:3px solid var(--block-ink);border-radius:3px;background:var(--tint);color:var(--block-ink);padding:1px 3px;text-align:left;overflow:hidden;font-size:12px;line-height:1.18;font-weight:750}
.slot small {display:block;font-size:10px;font-weight:550;white-space:nowrap}
.sage {--block-ink:#204c43;--tint:#d9ede6}.blue {--block-ink:#153e64;--tint:#deebf6}.clay {--block-ink:#6b3921;--tint:#f8e6d8}.mauve {--block-ink:#553568;--tint:#eee4f4}.olive {--block-ink:#4b500e;--tint:#edeecf}
.legend,.untimed {display:flex;align-items:center;flex-wrap:wrap;gap:5px;padding:10px 12px 0}
.legend button,.untimed button {background:white;border:1px solid #aab9c1;border-radius:4px;padding:4px 7px;font-size:12px;color:var(--ink)}
.legend button:hover,.untimed button:hover,.card .open:hover .code {text-decoration:underline}
.facts .body {padding:0 16px 16px;overflow:auto;max-height:clamp(435px,65vh,700px);scrollbar-gutter:stable}
.detail-code {display:block;color:var(--wine);font-weight:750;font-size:15px}
.facts .title {font-size:19px;font-weight:720;line-height:1.25;margin:3px 0 8px;overflow-wrap:anywhere}
.facts p,.facts li {font-size:14px;line-height:1.5;overflow-wrap:anywhere}
.facts section,.facts details {border-top:1px solid #d4dde2;margin-top:10px;padding-top:8px}
.facts h3 {margin-bottom:5px}
.facts summary {color:#284b62;font-size:14px;font-weight:650}
.facts a {color:#16536e;text-underline-offset:2px}
.facts ul {padding-left:18px}
.facts .parallel {font-size:13px;color:var(--muted)}
@container (max-width:890px){.board{grid-template-columns:minmax(202px,1fr) minmax(0,2fr)}.facts{grid-column:1/-1}.facts .body{max-height:420px}}
@container (max-width:620px){.board{display:flex;flex-direction:column;gap:10px}.panel{width:100%}.week{order:-1}.candidate-results{max-height:300px}.facts .body{max-height:none}}
.mount {container-type:inline-size}
"""
JAVASCRIPT = """
export default function({parentElement, data, setTriggerValue}) {
  const host = parentElement.querySelector('.mount');
  const sameSession = host.dataset.session === data.session;
  const oldSearch = sameSession ? host.querySelector('.course-search')?.value || '' : '';
  const oldScroll = sameSession ? host.querySelector('.candidate-results')?.scrollTop || 0 : 0;
  const oldSelection = sameSession ? Array.from(host.querySelectorAll('.card select'), el => [el.closest('.card').dataset.id, el.value]) : [];
  host.innerHTML = data.markup;
  host.dataset.session = data.session;
  const cards = Array.from(host.querySelectorAll('.card'));
  const byId = new Map(cards.map(card => [card.dataset.id,card]));
  for (const [id,val] of oldSelection) {
    const sel = byId.get(id)?.querySelector('select');
    if (val && sel && Array.from(sel.options).some(o => o.value===val)) sel.value = val;
  }
  const search = host.querySelector('.course-search');
  if (search) {
    const filter = () => {
      const key = search.value.trim().toLowerCase();
      let found = 0;
      for (const card of cards) {
        card.hidden = !card.dataset.search.includes(key);
        if (!card.hidden) found++;
      }
      host.querySelector('.matches-empty').hidden = found > 0;
    };
    search.value = oldSearch;
    search.oninput = filter;
    filter();
  }
  const results = host.querySelector('.candidate-results');
  if (results) results.scrollTop = oldScroll;
  const fire = (type, id, pkg) => {
    const card = byId.get(id);
    const select = card?.querySelector('select');
    if (type === 'preview' && select && !select.value) {
      select.reportValidity();
      select.focus();
      return;
    }
    setTriggerValue('action', {type,course_id:id,package_id:pkg || null,
      outgoing_id:type==='preview' ? (select?.value || card?.dataset.out || null) : null,
      revision:data.revision,nonce:crypto.randomUUID()});
  };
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
    const card = byId.get(e.dataTransfer.getData('application/x-coursecompass'));
    if (card?.dataset.editable === 'true') fire('preview',card.dataset.id,card.dataset.pkg);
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


def alternative_list(view, courses, selected):
    cards = []
    for alt in view.get("alternatives", []):
        course_id = alt["course_id"]
        title = courses.get(course_id, {}).get("title", "")
        conflicts = alt.get("conflicts") or []
        outgoing = alt.get("replacement_options") or []
        package = alt.get("package_id") or ""
        action = alt.get("action") or ("swap" if len(conflicts) == 1 else "add")
        editable = action != "blocked"
        classes = "card" + (" conflict" if conflicts else "") + (" blocked" if not editable else "")
        label = f'<span class="code">{h(course_id)}</span><span class="name">{h(title)}</span>'
        status = (
            f'<p class="status conflicttext">时间冲突 · {h("、".join(conflicts))}</p>' if conflicts else ""
        )
        choose = ""
        if action == "choose":
            options = "".join(f'<option value="{h(other)}">{h(other)}</option>' for other in outgoing)
            choose = (
                f'<label class="field-label">换下哪门课<select required aria-label="{h(course_id)} 换下哪门课">'
                f'<option value="">选择已排课程</option>{options}</select></label>'
            )
        if action == "swap" and outgoing and not conflicts:
            status = f'<p class="status">可替换 {h(outgoing[0])}</p>'
        if action == "blocked":
            status += f'<p class="status">暂不能调整。{h(alt.get("reason") or "查看课程详情。")}</p>'
        button_text = "预览加入" if action == "add" else "预览换课"
        button = (
            course_button(course_id, button_text, css="try", action="preview", package_id=package)
            if editable
            else ""
        )
        cards.append(
            f'<article class="{classes}" draggable="{str(editable).lower()}" aria-current="{str(course_id == selected).lower()}" '
            f'data-id="{h(course_id)}" data-pkg="{h(package)}" data-editable="{str(editable).lower()}" '
            f'data-out="{h(outgoing[0] if action == "swap" and len(outgoing) == 1 else "")}" '
            f'data-search="{h((course_id + " " + title).lower())}">'
            + course_button(course_id, label, css="open", tooltip="查看课程详情")
            + status
            + choose
            + button
            + "</article>"
        )
    controls = (
        '<div class="candidate-controls"><input class="course-search" type="search" aria-label="搜索候补课程" '
        'placeholder="搜索课程编号或名称"></div>'
        if len(cards) > 5
        else ""
    )
    empty = '<p class="empty matches-empty" hidden>没有匹配的候补课。试试另一个编号或名称。</p>'
    return (
        f'<aside class="panel candidates"><div class="panelhead"><h2>候补课程</h2><span class="meta">{len(cards)} 门</span></div>'
        '<p class="hint">点击课程查看详情，拖入课表或点预览按钮试排。</p>'
        + controls
        + '<div class="candidate-results">'
        + ("".join(cards) + empty if cards else '<p class="empty">当前没有其他推荐课程。</p>')
        + "</div></aside>"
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
    height = max(340, hours * 54)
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
        f'<div class="calendar-scroll"><div class="cal" style="--days:{day_count};--height:{height}px;--hour:{height / hours:.2f}px">{header}'
        f'<div class="times">{times}</div>{"".join(columns)}</div></div>'
        + (
            '<div class="untimed"><b>异步课程 · 无固定时间</b> ' + "".join(untimed) + "</div>"
            if untimed
            else ""
        )
        + '<div class="legend">'
        + "".join(legend)
        + "</div></section>"
    )


def package_summary(package):
    meetings = []
    for m in package.get("meetings", []):
        days = "、".join("周" + DAYS[d] for d in m["days"])
        meetings.append(f"{days} {time_label(m['start'])}–{time_label(m['end'])}{date_span(m)}")
    timing = package.get("timing")
    if timing == "tba":
        meetings.append("有尚未确定的上课时间")
    elif timing == "async" and not meetings:
        meetings.append("明确异步，无固定上课时间")
    bounds = [display_credits(package.get(k)) for k in ("credit_min", "credit_max")]
    credit = bounds[0] if bounds[0] == bounds[1] else "–".join(bounds)
    return f"<strong>{h(credit)} 学分</strong><ul>" + "".join(f"<li>{h(m)}</li>" for m in meetings) + "</ul>"


def course_details(course, reason, package_id=None, *, active=False):
    panel = '<aside class="panel facts" aria-label="课程详情"><div class="panelhead"><h2>课程详情</h2></div>'
    if not course:
        return panel + '<p class="hint">点课程编号查看授课时间与来源。</p></aside>'
    packages = course.get("packages") or []
    package = package_for(course, package_id) or (packages[0] if packages else None)
    others = [p for p in packages if package and p["id"] != package["id"]]
    selected = ""
    if package:
        heading = "课表中的教学班" if active else "推荐教学班" if package_id else "教学班示例"
        selected = f'<section><h3>{heading}</h3><p class="parallel">{h(package["id"])}</p>{package_summary(package)}</section>'
    if others:
        selected += f"<details><summary>其他教学班组合（{len(others)}）</summary><ul>"
        selected += (
            "".join(
                f'<li><span class="parallel">{h(p["id"])}</span>{package_summary(p)}</li>' for p in others
            )
            + "</ul></details>"
        )
    if not package:
        selected = "<section><h3>上课安排</h3><p>尚无可核实的教学班组合。</p></section>"
    description = course.get("description") or "尚无课程简介。"
    if len(description) > 240:
        desc = f"<details><summary>课程简介</summary><p>{h(description)}</p></details>"
    else:
        desc = f"<p>{h(description)}</p>"
    evidence = course.get("evidence") or []
    items = "".join(
        f"<li>{h(e.get('label') or '资料')} · {h(e.get('text'))} {source_link(e.get('source'))} {h(e.get('date') or '')}</li>"
        for e in evidence
    )
    hours = course.get("workload_hours")
    workload = f"课外投入估计：每周 {h(hours)} 小时。" if hours is not None else "每周课外投入暂无可靠数据。"
    has_review = any(
        any(tag in e.get("label", "").lower() for tag in ("review", "rating", "评价")) for e in evidence
    )
    review = "" if has_review else "<p>暂无可引用的教学或难度评价。</p>"
    provenance = source_link(course.get("source")) or "暂无来源记录"
    return (
        panel
        + '<div class="body">'
        + f'<span class="detail-code">{h(course["id"])}</span><div class="title">{h(course.get("title"))}</div>'
        + f'<p class="parallel">教师 · {h(course.get("instructor") or "待公布")}</p>'
        + f'<p class="parallel">课程来源 · {provenance}</p>'
        + selected
        + desc
        + (f"<details><summary>推荐依据</summary><p>{h(reason)}</p></details>" if reason else "")
        + f"<details><summary>评价与课外投入</summary><p>{workload}</p>{review}</details>"
        + (
            f"<details><summary>参考资料（{len(evidence)}）</summary><ul>{items}</ul></details>"
            if evidence
            else ""
        )
        + "</div></aside>"
    )


def board_markup(view, selected, detail=None):
    courses = {c["id"]: c for c in view["snapshot"]["courses"]}
    detail = detail or {}
    picked = (view.get("schedule") or {}).get("picks", [])
    pkg = next((p["package_id"] for p in picked if p["course_id"] == selected), None)
    active = pkg is not None
    if not active:
        pkg = next(
            (c.get("package_id") for c in view.get("alternatives", []) if c["course_id"] == selected), None
        )
    return (
        '<div class="board">'
        + alternative_list(view, courses, selected)
        + timetable(view, courses)
        + course_details(
            detail.get("course") or courses.get(selected), detail.get("reason"), pkg, active=active
        )
        + "</div>"
    )


def show_board(view, selected, detail):
    board = st.components.v2.component(
        "weekly_course_board", html='<div class="mount"></div>', css=CSS, js=JAVASCRIPT
    )
    result = board(
        data={
            "markup": board_markup(view, selected, detail),
            "revision": view["revision"],
            "session": view["session_id"],
        },
        key="course_board",
        on_action_change=lambda: None,
    )
    return result.action
