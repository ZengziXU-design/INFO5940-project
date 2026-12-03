"""Accessible HTML weekly planner hosted by Streamlit's local component runtime."""

from __future__ import annotations

import math
from functools import partial
from html import escape
from urllib.parse import urlsplit

import streamlit as st

from coursecompass.ui.board_i18n import LOCALES, explanation_lines, label, localize_reason, weekdays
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
.facts .description-text {white-space:pre-line}
.facts .description-note {margin-bottom:4px}
.device-translate {padding:2px 0;margin:2px 0 6px;border:0;background:transparent;color:var(--ruby-11);font-size:var(--type-meta);text-decoration:underline;text-underline-offset:2px}
.facts .original-description {border:0;margin-top:6px;padding:0}
.facts .original-description summary {color:var(--gray-11);font-size:var(--type-meta)}
.source-entry span,.source-entry small {display:block}
.source-entry small {color:var(--gray-11);font-size:var(--type-meta)}
@container (max-width:960px){.board{grid-template-columns:minmax(190px,1fr) minmax(0,2fr);gap:16px}.facts{grid-column:1/-1}.facts .body{max-height:none}}
@container (max-width:620px){.board{display:flex;flex-direction:column;gap:20px}.panel{width:100%}.week{order:-1}.candidate-results{max-height:320px}.panelhead{min-height:32px;padding-bottom:8px}}
"""
JAVASCRIPT = """
async function offerDeviceTranslation(host, section) {
  if (!section || typeof globalThis.Translator?.availability !== 'function') return;
  const source = section.querySelector('.description-text[lang="en"]');
  const language = section.dataset.locale;
  const key = JSON.stringify([language, source.textContent]);
  const options = {sourceLanguage:'en', targetLanguage:language};
  const cache = host.translatedDescriptions ??= new Map();
  const button = section.querySelector('.device-translate');
  const note = section.querySelector('.description-note');
  const isCurrent = () => host.contains(section);

  async function translate() {
    const translator = await Translator.create(options);
    try {
      const text = (await translator.translate(source.textContent)).trim();
      if (!text || text === source.textContent.trim()) throw Error('Empty translation');
      return text;
    } finally {
      translator.destroy();
    }
  }
  async function show() {
    if (!isCurrent()) return;
    button.hidden = true;
    note.textContent = section.dataset.working;
    let pending = cache.get(key);
    if (!pending) {
      pending = translate();
      cache.set(key, pending);
      if (cache.size > 64) cache.delete(cache.keys().next().value);
    }
    try {
      const text = await pending;
      if (!isCurrent()) return;
      const translated = document.createElement('p');
      translated.className = 'description-text';
      translated.lang = language;
      translated.textContent = text;
      const original = section.querySelector('.original-description');
      source.replaceWith(translated);
      original.appendChild(source);
      original.hidden = false;
      note.textContent = section.dataset.attribution;
    } catch {
      if (cache.get(key) === pending) cache.delete(key);
      if (!isCurrent()) return;
      note.textContent = section.dataset.unavailable;
      button.hidden = false;
    }
  }
  button.onclick = show;
  if (cache.has(key)) return show();
  try {
    const state = await Translator.availability(options);
    if (!isCurrent()) return;
    if (state === 'available') return show();
    if (state === 'downloadable' || state === 'downloading') {
      note.textContent = section.dataset.original;
      button.hidden = false;
    }
  } catch {
    // Keep the labeled English original if the browser disables native translation.
  }
}

export default function({parentElement, data, setTriggerValue}) {
  const host = parentElement.querySelector('.mount');
  const sameSession = host.dataset.session === data.session;
  const oldSearch = sameSession ? host.querySelector('.course-search')?.value || '' : '';
  const oldScroll = sameSession ? host.querySelector('.candidate-results')?.scrollTop || 0 : 0;
  const openOriginal = sameSession ? host.querySelector('.original-description[open]') : null;
  host.innerHTML = data.markup;
  const original = host.querySelector('.original-description');
  if (original && openOriginal && original.dataset.course === openOriginal.dataset.course &&
      original.dataset.locale === openOriginal.dataset.locale) original.open = true;
  host.dataset.session = data.session;
  void offerDeviceTranslation(host, host.querySelector('.device-description'));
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
        title = courses.get(course_id, {}).get("title", "")
        conflicts = alt.get("conflicts") or []
        outgoing = alt.get("replacement_options") or []
        package = alt.get("package_id") or ""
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


def timetable(view, courses, locale, selected=None):
    t = partial(label, locale)
    day_names = weekdays(locale)
    schedule = view.get("schedule") or {"picks": [], "credits": 0}
    meetings, untimed, legend = [], [], []
    pins = (view.get("profile") or {}).get("pins", [])
    for index, pick in enumerate(schedule["picks"]):
        ident = pick["course_id"]
        pkg = package_for(courses.get(ident, {}), pick["package_id"])
        pinned_label = f" ({t('Pinned')})" if ident in pins else ""
        pick_label = h(ident + pinned_label)
        if pkg.get("meetings"):
            legend.append(course_button(ident, pick_label, css=COLORS[index % len(COLORS)], pressed=ident == selected))
        if not pkg.get("meetings") and "async" in str(pkg.get("timing", "")).lower():
            untimed.append(course_button(ident, f"{pick_label} ({h(credit_label(pick['credits'], locale))})",
                                         pressed=ident == selected))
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
            course_title = courses.get(ident, {}).get("title") or ""
            title = f"{ident}, {day_names[d]} {span_label}{dates}"
            if course_title:
                title += f", {course_title}"
            blocks.append(
                f'<button class="slot {COLORS[index % len(COLORS)]}" style="top:{top:.3f}%;height:{span:.3f}%;{lane}" '
                f'data-action="detail" data-id="{h(ident)}" aria-pressed="{str(ident == selected).lower()}" '
                f'aria-label="{h(title)}" title="{h(title)}">'
                f'<span>{h(ident)}</span><span class="meeting-title">{h(course_title)}</span>'
                f'<small>{time_label(start)}<span class="until">–{time_label(end)}</span></small></button>'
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


def course_description(course, translation, locale):
    t = partial(label, locale)
    heading = f"<h3>{h(t('Course description'))}</h3>"
    source = (course.get("description") or "").strip()
    if not source or source == "Official description unavailable.":
        return f"<section>{heading}<p>{h(t('Course description unavailable.'))}</p></section>"
    original = f'<p class="description-text" lang="en">{h(source)}</p>'
    translated = translation.get("text") if isinstance(translation, dict) else None
    if locale == "en":
        content = original
    elif isinstance(translated, str) and translated.strip() and translation.get("language") == locale:
        content = (
            f'<p class="parallel description-note">{h(t("Machine translation"))}</p>'
            f'<p class="description-text" lang="{h(locale)}">{h(translated.strip())}</p>'
            f'<details class="original-description" data-course="{h(course["id"])}" data-locale="{h(locale)}">'
            f"<summary>{h(t('English original'))}</summary>{original}</details>"
        )
    else:
        notice = h(t("Translation unavailable. English original below."))
        return (
            f'<section class="device-description" data-locale="{h(locale)}" data-unavailable="{notice}" '
            f'data-original="{h(t("English original shown."))}" data-working="{h(t("Translating on this device…"))}" '
            f'data-attribution="{h(t("On-device translation"))}">{heading}'
            f'<p class="parallel description-note" aria-live="polite">{notice}</p>'
            f'<button type="button" class="device-translate" hidden title="{h(t("A language pack may be downloaded."))}">'
            f'{h(t("Translate on this device"))}</button>{original}'
            f'<details class="original-description" data-course="{h(course["id"])}" data-locale="{h(locale)}" hidden>'
            f'<summary>{h(t("English original"))}</summary></details></section>'
        )
    return f"<section>{heading}{content}</section>"


def course_details(course, reason, package_id=None, *, active=False, locale="en", description_translation=None):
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
        + f'<dl class="parallel"><dt>{h(t("Instructor"))}</dt><dd>{h(instructor)}</dd>'
        + f'<dt>{h(t("Course source"))}</dt><dd>{provenance}</dd></dl>'
        + course_description(course, description_translation, locale)
        + selected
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
            description_translation=detail.get("description_translation"),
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
