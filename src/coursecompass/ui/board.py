"""Accessible HTML weekly planner hosted by Streamlit's local component runtime."""

from __future__ import annotations

import math
from functools import partial
from html import escape
from urllib.parse import urlsplit

import streamlit as st

from coursecompass.ui.board_i18n import LOCALES, explanation_lines, label, localize_reason, weekdays
from coursecompass.ui.locales import REVIEW_TERMS
from coursecompass.ui.palette import PALETTE_CSS

COLORS = ("ruby", "blue", "jade", "amber", "gray")
COURSE_COLORS = "\n".join(
    f".{hue} {{--block-bg:var(--{hue}-3);--block-hover:var(--{hue}-4);"
    f"--block-edge:var(--{hue}-7);--block-ink:var(--{hue}-12)}}"
    for hue in COLORS
)
CSS = PALETTE_CSS + COURSE_COLORS + """
:host {color-scheme:light;color:var(--gray-12);font:var(--type-body)/1.45 "Source Sans 3",-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif}
*,*::before,*::after {box-sizing:border-box}
.mount {container-type:inline-size}
.board {display:grid;grid-template-columns:minmax(188px,.85fr) minmax(390px,2.45fr) minmax(204px,.95fr);gap:clamp(16px,1.8cqi,28px);align-items:start;color:var(--gray-12)}
h2,h3,p,ul,dl,dd {margin:0}
h2,h3,.facts .title {font-size:var(--type-body);line-height:1.35;font-weight:650}
h2 {letter-spacing:-.015em}
button,input,select,summary {font:inherit;color:inherit}
button,summary,select {cursor:pointer}
button,a,input,select,summary {scroll-margin:12px}
:focus-visible {outline:var(--hairline) solid var(--ruby-11);outline-offset:2px}
button:focus-visible,summary:focus-visible {text-decoration:underline;text-underline-offset:2px}
.panel {min-width:0}
.panelhead {min-height:46px;display:flex;align-items:baseline;align-content:end;justify-content:space-between;flex-wrap:wrap;gap:4px 12px;padding:0 0 12px}
.week .panelhead h2 {font:600 var(--type-title)/1.1 "STIX Two Text","Iowan Old Style",Georgia,"Songti SC",serif;letter-spacing:-.035em}
.week .panelhead .meta {color:var(--gray-12)}
.week .panelhead .meta span+span {border-inline-start:var(--hairline) solid var(--gray-7);padding-inline-start:10px}
.week-summary {margin-top:16px;padding:14px 0 4px;border-block-start:var(--hairline) solid var(--gray-6)}
.week-summary h2,.week-summary h3,.week-summary p,.week-summary ul {margin-bottom:8px}
.week-summary ul {padding-inline-start:20px}
.meta,.hint,.status,.field-label,.parallel {font-size:var(--type-meta);line-height:1.45;color:var(--gray-11)}
.meta {display:inline-flex;align-items:baseline;flex-wrap:wrap;gap:4px 10px;font-variant-numeric:tabular-nums}
.candidate-controls {padding:0 0 8px}
input[type="search"],select {appearance:auto;max-width:100%;width:100%;min-height:36px;border:var(--hairline) solid var(--gray-7);border-radius:var(--radius);background:var(--gray-1);padding:6px 8px;color:var(--gray-12)}
input[type="search"]:hover,select:hover {border-color:var(--gray-8)}
input::placeholder {color:var(--gray-11);opacity:1}
.candidate-results {max-height:clamp(330px,58vh,640px);overflow:auto;overscroll-behavior:contain;scrollbar-gutter:stable}
.card {padding:12px 6px;margin:0;border-block-end:var(--hairline) solid var(--gray-6)}
.card:first-child {border-block-start:var(--hairline) solid var(--gray-6)}
.card[draggable="true"] {cursor:grab}
.card.conflict,.card.blocked {background:var(--gray-2)}
.card.conflict .name,.card.blocked .name {color:var(--gray-11)}
.card[aria-current="true"] {background:var(--ruby-3)}
.card .open {display:block;width:100%;padding:0;text-align:start;border:0;background:transparent}
.code {display:block;font-weight:650;font-size:var(--type-meta);line-height:1.4;color:var(--gray-11);font-variant-numeric:tabular-nums}
.card[aria-current="true"] .code {color:var(--ruby-11)}
.name {display:block;overflow-wrap:anywhere;margin-top:2px;color:var(--gray-12);font-size:var(--type-body);line-height:1.35}
.status {margin-top:5px}
.conflicttext {color:var(--amber-11)}
button.try,.card select {margin-top:7px;min-height:30px;font-size:var(--type-meta);font-weight:600;color:var(--ruby-11)}
button.try {padding:3px 8px;border:var(--hairline) solid var(--ruby-7);border-radius:var(--radius-inner);background:var(--ruby-2)}
button.try:hover {border-color:var(--ruby-8);background:var(--ruby-4)}
.card select {width:auto}
.empty {padding:8px 0;color:var(--gray-11)}
[hidden] {display:none!important}
.week.dragover .calendar-scroll {outline:var(--hairline) dashed var(--ruby-11);outline-offset:2px;background:var(--ruby-3)}
.calendar-scroll {overflow-x:auto;border:var(--hairline) solid var(--gray-7);border-radius:var(--radius);background:var(--gray-1)}
.cal {display:grid;grid-template-columns:40px repeat(var(--days),minmax(50px,1fr));min-width:calc(40px + var(--days) * 50px)}
.dow {font-size:var(--type-meta);font-weight:650;padding:9px 1px;text-align:center;color:var(--ruby-1);background:var(--ruby-12)}
.dow:not(:first-child) {border-inline-start:var(--hairline) solid var(--ruby-11)}
.times,.day {height:var(--height);position:relative}
.times,.dow:first-child {position:sticky;inset-inline-start:0;z-index:1}
.times {background:var(--gray-2)}
.times span {position:absolute;inset-inline-end:6px;font-size:var(--type-meta);color:var(--gray-11);font-variant-numeric:tabular-nums;line-height:1.1}
.day {border-inline-start:var(--hairline) solid var(--gray-6);background:repeating-linear-gradient(to bottom,var(--gray-6) 0,var(--gray-6) var(--hairline),transparent var(--hairline),transparent var(--hour))}
.day:empty {background-color:var(--gray-2)}
.slot {position:absolute;display:flex;flex-direction:column;align-items:flex-start;container:meeting / size;left:2px;right:2px;border:var(--hairline) solid var(--block-edge);border-radius:var(--radius-inner);background:var(--block-bg);color:var(--block-ink);padding:3px;text-align:start;overflow:hidden;font-size:var(--type-meta);line-height:1.15;font-weight:650}
.slot .meeting-title {display:none}
@container meeting (min-width:94px) and (min-height:54px) {
  .slot .meeting-title {display:block;width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:400}
  .slot small {margin-top:auto}
}
.slot:hover,.legend button:hover {background:var(--block-hover)}
.slot[aria-pressed="true"] {background:var(--block-ink);border-color:var(--block-ink);color:var(--block-bg)}
.legend button[aria-pressed="true"] {background:var(--block-bg);border-color:var(--block-ink);color:var(--block-ink)}
.slot small {display:block;font:inherit;font-weight:400;white-space:nowrap;font-variant-numeric:tabular-nums}
.slot .until {display:none}
@container meeting (min-width:72px){.slot .until {display:inline}}
.legend,.untimed {display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 10px;padding-top:8px;font-size:var(--type-meta)}
.legend button,.untimed button {display:inline-flex;align-items:center;gap:6px;background:transparent;border:var(--hairline) solid transparent;border-radius:var(--radius-inner);padding:3px 4px;font-size:var(--type-meta);color:var(--gray-12);min-height:28px}
.legend button::before {content:"";width:8px;height:8px;background:var(--block-ink)}
.card .open:hover .code {text-decoration:underline;text-underline-offset:2px}
.facts .body {padding-bottom:8px;overflow:auto;max-height:clamp(400px,68vh,760px);scrollbar-gutter:stable}
.detail-code {display:block;font-size:var(--type-meta);font-weight:650;color:var(--ruby-11)}
.facts .title {margin:2px 0 12px;overflow-wrap:anywhere}
.facts p,.facts li {line-height:1.45;overflow-wrap:anywhere}
.facts dl {display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:8px;row-gap:2px}
.facts dt {color:var(--gray-11)}
.facts section,.facts details {border-top:var(--hairline) solid var(--gray-6);margin-top:10px;padding-top:8px}
.facts h3 {margin-bottom:4px}
.facts summary {color:var(--gray-12);font-size:var(--type-body);font-weight:600}
.facts details[open] > summary {margin-bottom:5px}
.facts a {color:var(--ruby-11);text-underline-offset:2px}
.facts ul {padding-inline-start:16px}
.facts .reason {white-space:pre-line}
.source-entry span,.source-entry small {display:block}
.source-entry small {color:var(--gray-11);font-size:var(--type-meta)}
@container (max-width:960px){.board{grid-template-columns:minmax(190px,1fr) minmax(0,2fr);gap:16px}.facts{grid-column:1/-1}.facts .body{max-height:none}}
@container (max-width:620px){.board{display:flex;flex-direction:column;gap:20px}.panel{width:100%}.week{order:-1}.candidate-results{max-height:320px}.panelhead{min-height:32px;padding-bottom:8px}}
"""
JAVASCRIPT = """
export default function({parentElement, data, setTriggerValue}) {
  const host = parentElement.querySelector('.mount');
  const sameSession = host.dataset.session === data.session;
  const oldSearch = sameSession ? host.querySelector('.course-search')?.value || '' : '';
  const oldScroll = sameSession ? host.querySelector('.candidate-results')?.scrollTop || 0 : 0;
  host.innerHTML = data.markup;
  host.dataset.session = data.session;
  const cards = Array.from(host.querySelectorAll('.card'));
  const byId = new Map(cards.map(card => [card.dataset.id,card]));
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
    const outgoing = select?.value || card?.dataset.out || null;
    if (select && type === 'preview') select.value = '';
    setTriggerValue('action', {type,course_id:id,package_id:pkg || null,
      outgoing_id:type==='preview' ? outgoing : null,
      revision:data.revision,nonce:crypto.randomUUID()});
  };
  const week = host.querySelector('.week');
  const requestedDetail = sameSession && host.dataset.focusDetail;
  if (requestedDetail && host.querySelector('.detail-code')?.textContent === requestedDetail) {
    const heading = host.querySelector('.facts h2');
    heading.focus({preventScroll:true});
    heading.scrollIntoView({block:'nearest', behavior:'instant'});
    delete host.dataset.focusDetail;
  }
  host.querySelectorAll('button[data-action]').forEach(button => {
    button.onclick = event => {
      if (button.dataset.action === 'detail' && (host.clientWidth <= 620 || event.detail === 0)) {
        host.dataset.focusDetail = button.dataset.id;
      }
      fire(button.dataset.action,button.dataset.id,button.dataset.pkg);
    };
  });
  host.querySelectorAll('.card select').forEach(select => {
    select.onchange = () => {
      const card = select.closest('.card');
      if (select.value) fire('preview', card.dataset.id, card.dataset.pkg);
    };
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
    return f" ({start or '…'} – {end or '…'})" if start or end else ""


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
        course = courses.get(course_id, {})
        conflicts = alt.get("conflicts") or []
        outgoing = alt.get("replacement_options") or []
        package = alt.get("package_id") or ""
        topics = (package_for(course, package) or {}).get("topics", [])
        title = " / ".join(topics) if topics else course.get("title", "")
        action = alt.get("action") or ("swap" if len(conflicts) == 1 else "add")
        editable = action != "blocked"
        classes = "card" + (" conflict" if conflicts else "") + (" blocked" if not editable else "")
        course_label = f'<span class="code">{h(course_id)}</span><span class="name">{h(title)}</span>'
        status = (
            f'<p class="status conflicttext">{h(t("Conflicts with {courses}", courses=", ".join(conflicts)))}</p>'
            if conflicts
            else ""
        )
        choose = ""
        if action == "choose":
            options = "".join(f'<option value="{h(other)}">{h(other)}</option>' for other in outgoing)
            choose = (
                f'<select required aria-label="{h(t("Course to replace with {course}", course=course_id))}" '
                f'data-required="{h(t("Select a scheduled course"))}">'
                f'<option value="">{h(t("Preview a swap…"))}</option>{options}</select>'
            )
        if action == "swap" and outgoing and not conflicts:
            status = f'<p class="status">{h(t("Can replace {course}", course=outgoing[0]))}</p>'
        if action == "blocked":
            reason = localize_reason(alt.get("reason") or "See course details.", locale)
            status = f'<p class="status">{h(reason)}</p>'
        button_text = h(t("Preview addition" if action == "add" else "Preview swap"))
        button = (
            course_button(course_id, button_text, css="try", action="preview", package_id=package)
            if editable and action != "choose"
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
    return (
        f'<aside class="panel candidates"><div class="panelhead"><h2>{h(t("Alternative courses"))}</h2>'
        f'<span class="meta">{h(course_count(len(cards), locale))}</span></div>'
        + controls
        + '<div class="candidate-results">'
        + (
            "".join(cards) + empty
            if cards
            else f'<p class="empty">{h(t("No other recommended courses."))}</p>'
        )
        + "</div></aside>"
    )


def timetable_summary(view, courses, locale):
    summary = view.get("summary")
    if not summary:
        return ""
    t = partial(label, locale)
    profile = view.get("profile") or {}

    def item(entry, *, alternative=False):
        course = courses[entry["course_id"]]
        package = package_for(course, entry["package_id"])
        title = " / ".join(package.get("topics") or []) or course["title"]
        phrases = []
        if entry["pinned"]:
            phrases.append(t("Required by you"))
        elif entry["manual"]:
            phrases.append(t("Added by you"))
        if entry["topics"]:
            phrases.append(t("Matches {topics}", topics=", ".join(entry["topics"])))
        if entry["supporting_topics"]:
            phrases.append(t("Touches on {topics}", topics=", ".join(entry["supporting_topics"])))
        if entry["optional_topics"]:
            phrases.append(t("Optional interest: {topics}", topics=", ".join(entry["optional_topics"])))
        if entry["reason"]:
            phrases.append(localize_reason(entry["reason"], locale))
        if not phrases:
            phrases.append(t("Fits the confirmed timetable") if not profile.get("interests") and not profile.get("goals")
                           else t("No confirmed topic match"))
        course_label = h(f'{course["id"]} · {title}' if alternative else course["id"])
        return f'<li>{course_button(course["id"], course_label)} — {h(" · ".join(phrases))}</li>'

    gaps = []
    for key, message in (
        ("uncovered_topics", "Directions still missing: {topics}"),
        ("uncovered_optional_topics", "Optional interests still open: {topics}"),
        ("campus_unknown", "Campus unconfirmed for {topics}"),
        ("campus_mismatch", "Outside your preferred campus: {topics}"),
    ):
        if summary[key]:
            gaps.append(f'<p>{h(t(message, topics=", ".join(summary[key])))}</p>')
    highlights = summary["highlights"]
    return (
        '<section class="week-summary" aria-labelledby="week-summary-heading">'
        f'<h2 id="week-summary-heading">{h(t("Timetable summary"))}</h2>'
        '<ul>' + "".join(item(entry) for entry in summary["selected"]) + '</ul>'
        + "".join(gaps)
        + f'<h3>{h(t("Also worth considering"))}</h3>'
        + ('<ul>' + "".join(item(entry, alternative=True) for entry in highlights) + '</ul>'
           if highlights else f'<p>{h(t("No additional courses have enough evidence to highlight."))}</p>')
        + "</section>"
    )


def timetable(view, courses, locale, selected=None, *, read_only=False):
    t = partial(label, locale)
    day_names = weekdays(locale)
    schedule = view.get("schedule") or {"picks": [], "credits": 0}
    meetings, untimed, legend = [], [], []
    titles = {}
    pins = (view.get("profile") or {}).get("pins", [])

    def legend_item(ident, text, color=""):
        if read_only:
            return f"<span>{text}</span>"
        return course_button(ident, text, css=color, pressed=ident == selected)

    for index, pick in enumerate(schedule["picks"]):
        ident = pick["course_id"]
        course = courses.get(ident, {})
        pkg = package_for(course, pick["package_id"])
        topics = pkg.get("topics", [])
        titles[ident] = " / ".join(topics) if topics else course.get("title", "")
        pinned_label = f" ({t('Pinned')})" if ident in pins else ""
        pick_label = h(ident + pinned_label)
        if pkg.get("meetings"):
            legend.append(legend_item(ident, pick_label, COLORS[index % len(COLORS)]))
        if not pkg.get("meetings") and "async" in str(pkg.get("timing", "")).lower():
            untimed.append(legend_item(ident, f"{pick_label} ({h(credit_label(pick['credits'], locale))})"))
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
            course_title = titles[ident]
            title = f"{ident}, {day_names[d]} {span_label}{dates}"
            if course_title:
                title += f", {course_title}"
            tag = "div" if read_only else "button"
            action = "" if read_only else (
                f'data-action="detail" data-id="{h(ident)}" aria-pressed="{str(ident == selected).lower()}" '
                f'aria-label="{h(title)}" '
            )
            blocks.append(
                f'<{tag} class="slot {COLORS[index % len(COLORS)]}" style="top:{top:.3f}%;height:{span:.3f}%;{lane}" '
                f'{action}title="{h(title)}">'
                f'<span>{h(ident)}</span><span class="meeting-title">{h(course_title)}</span>'
                f'<small>{time_label(start)}<span class="until">–{time_label(end)}</span></small></{tag}>'
            )
        columns.append('<div class="day">' + "".join(blocks) + "</div>")
    return (
        f'<section class="panel week" aria-label="{h(t("Weekly timetable"))}">'
        f'<div class="panelhead"><h2>{h(t("Weekly timetable"))}</h2><span class="meta">'
        f"<span>{h(credit_label(schedule['credits'], locale))}</span> <span>{h(course_count(len(schedule['picks']), locale))}</span></span></div>"
        f'<div class="calendar-scroll"><div class="cal" style="--days:{day_count};--height:{height}px;--hour:{height / hours:.2f}px">{header}'
        f'<div class="times">{times}</div>{"".join(columns)}</div></div>'
        + (
            f'<div class="untimed"><b>{h(t("No fixed meeting time"))}</b> '
            + "".join(untimed)
            + "</div>"
            if untimed
            else ""
        )
        + '<div class="legend">'
        + "".join(legend)
        + "</div>"
        + timetable_summary(view, courses, locale)
        + "</section>"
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
    topics = " / ".join(package.get("topics", []))
    restrictions = package.get("enrollment_restrictions") or []
    return (
        (f"<p>{h(topics)}</p>" if topics else "")
        + f"<strong>{h(credit_label(credit, locale))}</strong><ul>"
        + "".join(f"<li>{h(m)}</li>" for m in meetings)
        + "</ul>"
        + (
            f"<strong>{h(t('Published enrollment conditions'))}</strong><ul>"
            + "".join(f"<li>{h(note)}</li>" for note in restrictions)
            + "</ul>" if restrictions else ""
        )
    )


def course_details(course, reason, package_id=None, *, active=False, locale="en"):
    t = partial(label, locale)
    heading = h(t("Course details"))
    panel = (
        f'<aside class="panel facts" aria-label="{heading}"><div class="panelhead"><h2 tabindex="-1">{heading}</h2></div>'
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
        f'<li class="source-entry"><strong>{h(localize_reason(e.get("label") or "Source", locale))}</strong>'
        f'<span>{h(e.get("text"))}</span><small>{source_link(e.get("source"))} {h(e.get("date") or "")}</small></li>'
        for e in evidence
    )
    hours = course.get("workload_hours")
    workload = (
        t("Estimated out-of-class study: {n} hours per week.", n=hours)
        if hours is not None
        else t("No reliable estimate of weekly out-of-class study is available.")
    )
    has_review = any(
        any(tag in e.get("label", "").lower() for tag in REVIEW_TERMS) for e in evidence
    )
    review = (
        "" if has_review else f"<p>{h(t('No sourced reviews of teaching or difficulty are available.'))}</p>"
    )
    provenance = source_link(course.get("source")) or h(t("Source unavailable"))
    registration_note = (
        f'<p class="status">{h(t("Check the published enrollment conditions before registering."))}</p>'
        if course.get("enrollment_advisory") and (
            course.get("eligibility") == "unknown" or (package or {}).get("enrollment_restrictions")
        ) else ""
    )
    instructor = course.get("instructor")
    if not instructor or instructor == "Instructor unavailable":
        instructor = t("To be announced")
    return (
        panel
        + '<div class="body">'
        + f'<span class="detail-code">{h(course["id"])}</span><div class="title">{h(course.get("title"))}</div>'
        + registration_note
        + f'<dl class="parallel"><dt>{h(t("Instructor"))}</dt><dd>{h(instructor)}</dd>'
        + f'<dt>{h(t("Course source"))}</dt><dd>{provenance}</dd></dl>'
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


def show_read_only_timetable(view, schedule, *, key, locale="en"):
    courses = {course["id"]: course for course in view["snapshot"]["courses"]}
    grid = st.components.v2.component(
        "course_read_only_timetable",
        html='<div class="mount"></div>',
        css=CSS,
        js="""export default function({parentElement, data}) {
            parentElement.querySelector(".mount").innerHTML = data.markup;
        }""",
    )
    markup = timetable({"schedule": schedule, "profile": view["profile"]}, courses, locale, read_only=True)
    grid(data={"markup": markup}, key=key)
