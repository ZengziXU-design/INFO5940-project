"""Accessible HTML weekly planner hosted by Streamlit's local component runtime."""

from __future__ import annotations

import math
from functools import partial
from html import escape
from urllib.parse import urlsplit

import streamlit as st

from coursecompass.ui.board_i18n import LOCALES, explanation_lines, label, localize_reason, weekdays

DAYS = ("一", "二", "三", "四", "五", "六", "日")
COLORS = ("sage", "blue", "clay", "mauve", "olive")
CSS = """
:host {color-scheme:light;color:#242a2b;font:15px/1.55 "Source Sans 3",-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif}
* {box-sizing:border-box}
.board {--ink:#242a2b;--muted:#4d5958;--edge:#cfd3cc;--wine:#90293e;display:grid;grid-template-columns:minmax(218px,1.05fr) minmax(400px,2.3fr) minmax(235px,1.15fr);gap:14px;align-items:start;color:var(--ink)}
h2,h3,p,ul {margin:0}
h2 {font-size:clamp(17px,1.5vw,21px);line-height:1.3;font-weight:680;letter-spacing:-.015em}
h3 {font-size:15px;line-height:1.45}
button,input,select,summary {font:inherit;color:var(--ink)}
button,summary,select {cursor:pointer}
button,a,input,select,summary {scroll-margin:12px}
:focus-visible {outline:3px solid #34717c;outline-offset:2px}
.panel {overflow:hidden;min-width:0;background:#fff;border:1px solid var(--edge);border-radius:10px}
.panelhead {display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:4px 8px;padding:17px 16px 12px}
.meta,.hint,.status,.field-label {font-size:13px;line-height:1.45;color:var(--muted)}
.hint {margin:0 16px 12px}
.candidate-controls {padding:0 14px 12px}
input[type="search"],select {border:1px solid #abb5ae;border-radius:5px;background:#fff;padding:7px 9px;max-width:100%;width:100%;color:var(--ink)}
input::placeholder {color:#515e5b;opacity:1}
.candidate-results {max-height:clamp(330px,49vh,570px);overflow:auto;overscroll-behavior:contain;scrollbar-gutter:stable;padding:0 10px 8px}
.card {margin:2px 0 6px;padding:9px 10px 10px;border:1px solid #e0e3dc;border-inline-start:3px solid transparent;background:#fafbf8;border-radius:5px}
.card[draggable="true"] {cursor:grab}
.card.conflict,.card.blocked {background:#eeefeb;border-color:#d8dcd5}
.card.conflict .name,.card.blocked .name {color:var(--muted)}
.card[aria-current="true"] {border-inline-start-color:var(--wine);background:#fbf1f2}
.card .open {display:block;width:100%;padding:2px 0;text-align:left;border:0;background:transparent}
.code {display:block;font-weight:750;line-height:1.35;font-size:15px}
.name {display:block;overflow-wrap:anywhere;margin-top:2px;color:#2d3837;font-size:14px}
.status {margin-top:5px}
.conflicttext {color:#784429}
button.try {display:inline-block;margin-top:7px;background:#fff;color:#79253a;border:1px solid #aa6c78;border-radius:5px;padding:4px 10px;font-size:13px;font-weight:650}
button.try:hover {color:white;background:#842139}
.card .field-label {display:block;margin:6px 0 2px}
.card select {font-size:13px}
.empty {padding:12px;color:var(--muted);font-size:14px}
[hidden] {display:none!important}
.week {padding-bottom:13px;border-top:4px solid var(--wine)}
.week .panelhead {padding-top:14px}
.week h2 {font-family:"STIX Two Text","Iowan Old Style",Georgia,"Songti SC",serif;font-size:clamp(21px,2.1vw,29px);font-weight:650}
.week .meta {font-variant-numeric:tabular-nums}
.week.dragover {outline:3px dashed var(--wine);outline-offset:-4px}
.calendar-scroll {overflow-x:auto;padding:0 9px}
.cal {display:grid;grid-template-columns:44px repeat(var(--days),minmax(53px,1fr));min-width:calc(44px + var(--days) * 53px)}
.dow {font-size:13px;font-weight:700;padding:7px 1px;text-align:center;color:#364140;background:#eff1eb;border-bottom:1px solid #acb5ae}
.times,.day {height:var(--height);position:relative}
.times span {position:absolute;transform:translateY(-2px);font-size:11px;color:var(--muted);left:1px;font-variant-numeric:tabular-nums}
.day {border-left:1px solid #dce0da;border-bottom:1px solid #cfd4cd;background:repeating-linear-gradient(to bottom,#d8ddd6 0,#d8ddd6 1px,transparent 1px,transparent var(--hour))}
.slot {position:absolute;left:2px;right:2px;border:0;border-left:3px solid var(--block-ink);border-radius:3px;background:var(--tint);color:var(--block-ink);padding:1px 3px;text-align:left;overflow:hidden;font-size:12px;line-height:1.18;font-weight:750}
.slot[aria-pressed="true"] {box-shadow:inset 0 0 0 1.5px var(--block-ink)}
.slot small {display:block;font-size:10px;font-weight:550;white-space:nowrap}
.sage {--block-ink:#204c43;--tint:#d9ede6}.blue {--block-ink:#153e64;--tint:#deebf6}.clay {--block-ink:#6b3921;--tint:#f8e6d8}.mauve {--block-ink:#553568;--tint:#eee4f4}.olive {--block-ink:#4b500e;--tint:#edeecf}
.legend,.untimed {display:flex;align-items:center;flex-wrap:wrap;gap:5px;padding:10px 12px 0}
.legend button,.untimed button {background:white;border:1px solid #adbbb4;border-radius:4px;padding:4px 7px;font-size:12px;color:var(--ink)}
.legend button {display:inline-flex;align-items:center;gap:5px}
.legend button::before {content:"";width:8px;height:8px;border-radius:50%;background:var(--block-ink)}
.legend button[aria-pressed="true"] {border-color:var(--block-ink);background:var(--tint)}
.legend button:hover,.untimed button:hover,.card .open:hover .code {text-decoration:underline}
.facts .body {padding:0 16px 16px;overflow:auto;max-height:clamp(435px,65vh,700px);scrollbar-gutter:stable}
.detail-code {display:block;color:var(--wine);font-weight:750;font-size:15px}
.facts .title {font-size:19px;font-weight:720;line-height:1.25;margin:3px 0 8px;overflow-wrap:anywhere}
.facts p,.facts li {font-size:14px;line-height:1.5;overflow-wrap:anywhere}
.facts section,.facts details {border-top:1px solid var(--edge);margin-top:10px;padding-top:8px}
.facts h3 {margin-bottom:5px}
.facts summary {color:#414e49;font-size:14px;font-weight:650}
.facts a {color:#79253a;text-underline-offset:2px}
.facts ul {padding-left:18px}
.facts .reason {white-space:pre-line}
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
      select.setCustomValidity(select.dataset.required);
      select.reportValidity();
      select.setCustomValidity('');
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
    return f" · {start or '…'} – {end or '…'}" if start or end else ""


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
    text = str(value)
    whole, point, fraction = text.partition(".")
    if point and whole.isdecimal() and fraction.isdecimal():
        return text.rstrip("0").rstrip(".")
    return text


def credit_label(value, locale):
    display = display_credits(value)
    try:
        singular = float(display) == 1
    except ValueError:
        singular = False  # Section detail may specify a credit range.
    return label(locale, "{n} credit" if singular else "{n} credits", n=display)


def course_count(count, locale):
    return label(locale, "{n} course" if count == 1 else "{n} courses", n=count)


def package_for(course, package_id):
    return next((p for p in course.get("packages", []) if p["id"] == package_id), {})


def course_button(course_id, label, *, css="", action="detail", package_id="", tooltip="", pressed=None):
    state = "" if pressed is None else f' aria-pressed="{str(pressed).lower()}"'
    return (
        f'<button type="button" class="{h(css)}" data-action="{h(action)}" '
        f'data-id="{h(course_id)}" data-pkg="{h(package_id or "")}" title="{h(tooltip)}"{state}>{label}</button>'
    )


def alternative_list(view, courses, selected, locale):
    t = partial(label, locale)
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
        course_label = f'<span class="code">{h(course_id)}</span><span class="name">{h(title)}</span>'
        status = (
            f'<p class="status conflicttext">{h(t("Time conflict · {courses}", courses=", ".join(conflicts)))}</p>'
            if conflicts
            else ""
        )
        choose = ""
        if action == "choose":
            options = "".join(f'<option value="{h(other)}">{h(other)}</option>' for other in outgoing)
            choose = (
                f'<label class="field-label">{h(t("Course to replace"))}<select required '
                f'aria-label="{h(t("Course to replace with {course}", course=course_id))}" '
                f'data-required="{h(t("Select a scheduled course"))}">'
                f'<option value="">{h(t("Select a scheduled course"))}</option>{options}</select></label>'
            )
        if action == "swap" and outgoing and not conflicts:
            status = f'<p class="status">{h(t("Can replace {course}", course=outgoing[0]))}</p>'
        if action == "blocked":
            reason = localize_reason(alt.get("reason") or "See course details.", locale)
            status += f'<p class="status">{h(t("Change unavailable."))} {h(reason)}</p>'
        button_text = h(t("Preview addition" if action == "add" else "Preview swap"))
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
            + course_button(course_id, course_label, css="open", tooltip=t("View course details"))
            + status
            + choose
            + button
            + "</article>"
        )
    controls = (
        f'<div class="candidate-controls"><input class="course-search" type="search" '
        f'aria-label="{h(t("Search alternative courses"))}" placeholder="{h(t("Search by code or title"))}"></div>'
        if len(cards) > 5
        else ""
    )
    empty = (
        f'<p class="empty matches-empty" hidden>{h(t("No matches. Try another course code or title."))}</p>'
    )
    hint = t(
        "Select a course to see its details. Drag it onto the timetable or use a preview button to try a change."
    )
    return (
        f'<aside class="panel candidates"><div class="panelhead"><h2>{h(t("Alternative courses"))}</h2>'
        f'<span class="meta">{h(course_count(len(cards), locale))}</span></div><p class="hint">{h(hint)}</p>'
        + controls
        + '<div class="candidate-results">'
        + (
            "".join(cards) + empty
            if cards
            else f'<p class="empty">{h(t("No other recommended courses."))}</p>'
        )
        + "</div></aside>"
    )


def timetable(view, courses, locale, selected=None):
    t = partial(label, locale)
    day_names = weekdays(locale)
    schedule = view.get("schedule") or {"picks": [], "credits": 0}
    meetings, untimed, legend = [], [], []
    pins = (view.get("profile") or {}).get("pins", [])
    for index, pick in enumerate(schedule["picks"]):
        ident = pick["course_id"]
        pkg = package_for(courses.get(ident, {}), pick["package_id"])
        legend.append(
            course_button(ident, h(ident + (" · " + t("Pinned") if ident in pins else "")),
                          css=COLORS[index % len(COLORS)], pressed=ident == selected)
        )
        if not pkg.get("meetings") and "async" in str(pkg.get("timing", "")).lower():
            untimed.append(course_button(ident, f"{h(ident)} · {h(credit_label(pick['credits'], locale))}"))
        for meeting in pkg.get("meetings", []):
            for day in meeting["days"]:
                meetings.append((day, meeting["start"], meeting["end"], ident, index, date_span(meeting)))
    first = min([9] + [m[1] // 60 for m in meetings])
    last = max([15] + [math.ceil(m[2] / 60) for m in meetings])
    day_count = max([5] + [m[0] + 1 for m in meetings])
    hours = max(1, last - first)
    height = max(340, hours * 54)
    header = '<div class="dow"></div>' + "".join(
        f'<div class="dow">{h(day)}</div>' for day in day_names[:day_count]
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
            title = f"{ident} · {day_names[d]} {span_label}{dates}"
            blocks.append(
                f'<button class="slot {COLORS[index % len(COLORS)]}" style="top:{top:.3f}%;height:{span:.3f}%;{lane}" '
                f'data-action="detail" data-id="{h(ident)}" aria-pressed="{str(ident == selected).lower()}" '
                f'aria-label="{h(title)}" title="{h(title)}">'
                f"{h(ident)}<small>{span_label}</small></button>"
            )
        columns.append('<div class="day">' + "".join(blocks) + "</div>")
    return (
        f'<section class="panel week" aria-label="{h(t("Weekly timetable"))}">'
        f'<div class="panelhead"><h2>{h(t("Weekly timetable"))}</h2><span class="meta">'
        f"{h(credit_label(schedule['credits'], locale))} · {h(course_count(len(schedule['picks']), locale))}</span></div>"
        f'<div class="calendar-scroll"><div class="cal" style="--days:{day_count};--height:{height}px;--hour:{height / hours:.2f}px">{header}'
        f'<div class="times">{times}</div>{"".join(columns)}</div></div>'
        + (
            f'<div class="untimed"><b>{h(t("Asynchronous · No fixed time"))}</b> '
            + "".join(untimed)
            + "</div>"
            if untimed
            else ""
        )
        + '<div class="legend">'
        + "".join(legend)
        + "</div></section>"
    )


def package_summary(package, locale):
    t = partial(label, locale)
    day_names = weekdays(locale)
    meetings = []
    for m in package.get("meetings", []):
        days = ", ".join(day_names[d] for d in m["days"])
        meetings.append(f"{days} {time_label(m['start'])}–{time_label(m['end'])}{date_span(m)}")
    timing = package.get("timing")
    if timing == "tba":
        meetings.append(t("Some meeting times are still to be announced."))
    elif timing == "async" and not meetings:
        meetings.append(t("Asynchronous with no fixed meeting time."))
    bounds = [display_credits(package.get(k)) for k in ("credit_min", "credit_max")]
    credit = bounds[0] if bounds[0] == bounds[1] else "–".join(bounds)
    return (
        f"<strong>{h(credit_label(credit, locale))}</strong><ul>"
        + "".join(f"<li>{h(m)}</li>" for m in meetings)
        + "</ul>"
    )


def course_details(course, reason, package_id=None, *, active=False, locale="en"):
    t = partial(label, locale)
    heading = h(t("Course details"))
    panel = (
        f'<aside class="panel facts" aria-label="{heading}"><div class="panelhead"><h2>{heading}</h2></div>'
    )
    if not course:
        return (
            panel
            + f'<p class="hint">{h(t("Select a course code to see meeting times and sources."))}</p></aside>'
        )
    packages = course.get("packages") or []
    package = package_for(course, package_id) or (packages[0] if packages else None)
    others = [p for p in packages if package and p["id"] != package["id"]]
    if package:
        heading = (
            "Scheduled sections" if active else "Recommended sections" if package_id else "Example sections"
        )
        selected = (
            f'<section><h3>{h(t(heading))}</h3><p class="parallel">{h(package["id"])}</p>'
            + package_summary(package, locale)
            + "</section>"
        )
    else:
        selected = (
            f"<section><h3>{h(t('Meeting times'))}</h3>"
            f"<p>{h(t('No verified section combination is available.'))}</p></section>"
        )
    if others:
        selected += (
            f"<details><summary>{h(t('Other section combinations ({n})', n=len(others)))}</summary><ul>"
        )
        selected += (
            "".join(
                f'<li><span class="parallel">{h(p["id"])}</span>{package_summary(p, locale)}</li>'
                for p in others
            )
            + "</ul></details>"
        )
    description = course.get("description")
    if not description or description == "Official description unavailable.":
        description = t("Course description unavailable.")
    if len(description) > 240:
        desc = f"<details><summary>{h(t('Course description'))}</summary><p>{h(description)}</p></details>"
    else:
        desc = f"<p>{h(description)}</p>"
    evidence = course.get("evidence") or []
    items = "".join(
        f"<li>{h(localize_reason(e.get('label') or 'Source', locale))} · {h(e.get('text'))} "
        f"{source_link(e.get('source'))} {h(e.get('date') or '')}</li>"
        for e in evidence
    )
    hours = course.get("workload_hours")
    workload = (
        t("Estimated out-of-class study: {n} hours per week.", n=hours)
        if hours is not None
        else t("No reliable estimate of weekly out-of-class study is available.")
    )
    has_review = any(
        any(tag in e.get("label", "").lower() for tag in ("review", "rating", "评价")) for e in evidence
    )
    review = (
        "" if has_review else f"<p>{h(t('No sourced reviews of teaching or difficulty are available.'))}</p>"
    )
    provenance = source_link(course.get("source")) or h(t("Source unavailable"))
    instructor = course.get("instructor")
    if not instructor or instructor == "Instructor unavailable":
        instructor = t("To be announced")
    return (
        panel
        + '<div class="body">'
        + f'<span class="detail-code">{h(course["id"])}</span><div class="title">{h(course.get("title"))}</div>'
        + f'<p class="parallel">{h(t("Instructor"))} · {h(instructor)}</p>'
        + f'<p class="parallel">{h(t("Course source"))} · {provenance}</p>'
        + selected
        + desc
        + (
            f"<details><summary>{h(t('Why this course'))}</summary>"
            f'<p class="reason">{h(explanation_lines(reason, locale))}</p></details>'
            if reason
            else ""
        )
        + f"<details><summary>{h(t('Reviews and workload'))}</summary><p>{h(workload)}</p>{review}</details>"
        + (
            f"<details><summary>{h(t('Sources ({n})', n=len(evidence)))}</summary><ul>{items}</ul></details>"
            if evidence
            else ""
        )
        + "</div></aside>"
    )


def board_markup(view, selected, detail=None, locale="en"):
    locale = locale if locale in LOCALES else "en"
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
        f'<div class="board" lang="{locale}">'
        + alternative_list(view, courses, selected, locale)
        + timetable(view, courses, locale, selected)
        + course_details(
            detail.get("course") or courses.get(selected),
            detail.get("reason"),
            pkg,
            active=active,
            locale=locale,
        )
        + "</div>"
    )


def show_board(view, selected, detail, locale="en"):
    board = st.components.v2.component(
        "weekly_course_board", html='<div class="mount"></div>', css=CSS, js=JAVASCRIPT
    )
    result = board(
        data={
            "markup": board_markup(view, selected, detail, locale),
            "revision": view["revision"],
            "session": view["session_id"],
        },
        key="course_board",
        on_action_change=lambda: None,
    )
    return result.action
