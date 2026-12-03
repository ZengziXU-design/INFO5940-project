"""Check the screen's core calendar rendering and the initial user journey."""

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from coursecompass.data import catalog
from coursecompass.domain import Profile
from coursecompass.ui import app
from coursecompass.ui.board import board_markup, source_link


def classroom_view():
    profile = Profile(pins=["DEMO 101"]).model_dump(mode="json")
    snap = catalog.load_demo().model_dump(mode="json")
    picks = [
        {"course_id": c["id"], "package_id": c["packages"][0]["id"], "credits": "4"}
        for c in snap["courses"]
        if c["id"] in {"DEMO 101", "DEMO 210", "DEMO 240"}
    ]
    return {
        "session_id": "classroom",
        "revision": 0,
        "status": "intake",
        "question": None,
        "message": "",
        "model_mode": "mock",
        "source_mode": "demo",
        "confirmed": False,
        "previous": None,
        "pending": None,
        "profile": profile,
        "draft": profile,
        "snapshot": snap,
        "schedule": {"credits": "12", "picks": picks},
        "alternatives": [
            {
                "course_id": "DEMO 315",
                "package_id": "DEMO-315-001",
                "reason": "Illustrative candidate",
                "conflicts": ["DEMO 210"],
            }
        ],
    }


def test_semester_cover_follows_planning_and_preserves_term_context_on_board(monkeypatch):
    view = classroom_view()
    view.update(source_mode="live", subjects=["INFO"])
    view["snapshot"]["term"] = "SP27"
    state = {"language": "en", "planner_pane": "conversation"}
    monkeypatch.setattr(app.st, "session_state", state)
    rendered = []
    monkeypatch.setattr(app.st, "html", rendered.append)

    for pane, expected in (("conversation", "cc-term-cover"), ("timetable", "cc-term-strip")):
        state["planner_pane"] = pane
        app.source_context(view)
        html = rendered[-1]
        assert expected in html and ("cornell-campus.webp" in html) == (pane == "conversation")
        assert "Spring 2027" in html and ">SP27<" in html and ">INFO<" in html
        assert 'href="https://classes.cornell.edu/browse/roster/SP27"' in html


def test_board_has_matching_edit_and_inspection_targets():
    view = classroom_view()
    html = board_markup(view, "DEMO 101", locale="zh")
    assert 'draggable="true"' in html
    assert 'data-action="preview" data-id="DEMO 315"' in html
    assert 'data-action="detail" data-id="DEMO 315"' in html
    assert "与 DEMO 210 时间冲突" in html
    assert "·" not in html
    assert html.count('class="slot ') == 6
    assert "12 学分" in html and "3 门" in html
    assert "11:00–11:50" in html
    assert "周五" in html


def test_calendar_and_legend_highlight_the_course_being_inspected():
    html = board_markup(classroom_view(), "DEMO 210")
    buttons = [tag.split(">")[0] for tag in html.split("<button")[1:]]
    active = [tag for tag in buttons if 'aria-pressed="true"' in tag]
    assert len(active) == 3  # Two meetings and the corresponding course legend entry.
    assert all('data-id="DEMO 210"' in tag for tag in active)
    assert any('aria-pressed="false"' in tag and 'data-id="DEMO 101"' in tag for tag in buttons)


def test_untrusted_catalog_text_is_escaped_and_unknown_source_cannot_link():
    view = classroom_view()
    selected = view["snapshot"]["courses"][0]
    selected["title"] = '<img src=x onerror="bad()">'
    selected["source"] = "javascript:alert(1)"
    html = board_markup(view, selected["id"])
    assert "<img" not in html
    assert "&lt;img" in html
    assert 'href="javascript:' not in html
    assert 'rel="noopener noreferrer"' in source_link("https://classes.cornell.edu/")


def test_explicit_async_credit_appears_without_inventing_meeting():
    view = classroom_view()
    course = view["snapshot"]["courses"][0]
    pkg = course["packages"][0]
    pkg.update(timing="async", meetings=[])
    html = board_markup(view, course["id"])
    assert "No fixed meeting time" in html
    assert html.count('class="slot ') == 4


def test_board_localizes_all_controls_but_retains_roster_evidence():
    from string import Formatter

    from coursecompass.ui.board_i18n import LOCALES, _catalog, localize_reason, weekdays

    def fields(template):
        return sorted(name for _, name, _, _ in Formatter().parse(template) if name is not None)

    view = classroom_view()
    course = view["snapshot"]["courses"][0]
    # Catalog content is untrusted and should be displayed verbatim in every language.
    course.update(description="Cornell source <original>", instructor="Professor Díaz")
    alt = view["alternatives"][0]
    alt.update(action="blocked", reason="Confirm prerequisite or repeat eligibility for DEMO 315.")
    for locale in LOCALES:
        messages = _catalog(locale)
        assert messages.keys() == _catalog("en").keys()
        for key, translated in messages.items():
            assert translated and fields(key) == fields(translated), (locale, key)
        html = board_markup(view, course["id"], locale=locale)
        assert f'lang="{locale}"' in html and weekdays(locale)[4] in html
        for key in ("Alternative courses", "Weekly timetable", "Course details"):
            assert messages[key] in html
        assert localize_reason(alt["reason"], locale) in html
        assert "Cornell source &lt;original&gt;" in html and "Professor Díaz" in html
    assert board_markup(view, course["id"]) == board_markup(view, course["id"], locale="en")


def test_text_fields_support_chinese_delimiters_and_do_not_split_course_codes():
    assert app.words("info 1300，cs 1110; INFO 1300", True) == ["INFO 1300", "CS 1110"]


def unconfigured():
    return {"cornell": {"configured": False, "ready": False, "transport": "none", "reason": "not_configured"}}


def roster_directory(url):
    if url.endswith("/terms"):
        return {"terms": ["SP27", "FA26"]}
    if "/subjects?" in url:
        return {"subjects": [{"code": "INFO", "name": "Information Science"}]}
    return None


def test_streamlit_intake_screen_boots_and_renders_chat(monkeypatch):
    from unittest.mock import MagicMock

    client = MagicMock()
    monkeypatch.setattr("httpx.Client", lambda **kwargs: client)
    view = classroom_view()
    view["schedule"] = None
    def respond(method, url, **kwargs):
        from httpx import Request, Response

        data = roster_directory(url)
        if data is None:
            data = unconfigured() if url.endswith("/capabilities") else view
        return Response(200, request=Request(method, url), json=data)

    client.__enter__.return_value.request.side_effect = respond
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    assert not at.exception
    requested = next(call.kwargs["json"] for call in client.__enter__.return_value.request.call_args_list
                     if call.args[1].endswith("/sessions"))
    assert requested == {"source_mode": "live", "model_mode": "cornell", "term": "SP27", "subjects": []}
    assert at.title[0].value == "CourseCompass"
    assert "ECE undergraduate" in at.chat_input[0].placeholder
    assert any(b.label == "Generate timetable" for b in at.button)


def test_live_planner_chat_generation_and_manual_replacement(monkeypatch):
    from contextlib import nullcontext

    from fastapi.testclient import TestClient

    from coursecompass.agent import intake
    from coursecompass.api import main

    ready = {"configured": True, "ready": True, "transport": "codespace", "reason": "connected"}
    monkeypatch.setattr(main, "cornell_status", lambda: ready)
    client = TestClient(main.app)
    monkeypatch.setattr(catalog, "published_terms", lambda: ["SP27", "FA26"])
    monkeypatch.setattr(catalog, "published_subjects", lambda term: roster_directory("/subjects?"))

    def recorded_roster(term, subjects):
        assert term == "SP27" and subjects == ["INFO"]
        return catalog.load_demo().model_copy(update={"term": term})

    def recorded_reply(message, profile, question, model_mode, snapshot, *args, **kwargs):
        assert model_mode == "cornell" and "DEMO 101" in message
        assert float(profile.min_credits) == 12 and profile.max_credits is None
        draft = Profile.model_validate({**profile.model_dump(), "pins": ["DEMO 101"], "max_credits": 12})
        return draft, None, "Cornell AI Gateway · openai.gpt-4o · Review the interpreted profile before confirmation."

    monkeypatch.setattr(catalog, "load_live", recorded_roster)
    monkeypatch.setattr(intake, "interpret", recorded_reply)
    monkeypatch.setattr(intake, "translate_description", lambda *args, **kwargs: "用于课堂练习的课程简介。")
    monkeypatch.setattr("httpx.Client", lambda **kwargs: nullcontext(client))
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    at.selectbox(key="language").set_value("zh").run()
    assert at.session_state["view"]["source_mode"] == "live"
    assert at.session_state["view"]["model_mode"] == "cornell"
    assert not at.chat_input[0].disabled and not at.multiselect(key="subject_picker_SP27").value
    at.multiselect(key="subject_picker_SP27").select("INFO").run()
    minimum = next(w for w in at.number_input if w.label == "最低学分")
    assert minimum.value is None
    minimum.set_value(12.0).run()
    at.chat_input[0].set_value("我想保留 DEMO 101，最多修 12 学分。").run()
    assert at.session_state["view"]["draft"]["pins"] == ["DEMO 101"]
    assert not at.get("bidi_component")  # Follow-up hints should use normal Tab navigation.
    next(b for b in at.button if b.label == "生成课表").click().run()
    assert not at.exception
    view = at.session_state["view"]
    assert view["schedule"]["credits"] == "12"
    assert {p["course_id"] for p in view["schedule"]["picks"]} == {"DEMO 101", "DEMO 210", "DEMO 240"}
    saved_history = list(at.session_state["history"])
    revision = view["revision"]
    at.button(key="back_to_conversation").click().run()
    assert at.chat_input and at.session_state["history"] == saved_history
    assert at.session_state["view"]["revision"] == revision
    at.text_input(key=f"profile_{view['session_id']}_{revision}_major").set_value("Information Science").run()
    at.button(key="show_current_timetable").click().run()
    assert not at.chat_input and at.session_state["view"]["schedule"] == view["schedule"]
    at.button(key="back_to_conversation").click().run()
    assert at.text_input(key=f"profile_{view['session_id']}_{revision}_major").value == "Information Science"
    at.button(key="confirm_profile").click().run()
    assert not at.exception and at.button(key="back_to_conversation")
    assert at.session_state["view"]["profile"]["major"] == "Information Science"
    current_schedule = at.session_state["view"]["schedule"]
    for label in ("预览指定调整", "取消调整", "预览指定调整", "确认调整"):
        next(b for b in at.button if b.label == label).click().run(timeout=10)
        assert not at.exception
        assert bool(at.get("dialog")) == (label == "预览指定调整")
        if label != "确认调整":
            assert at.session_state["view"]["schedule"] == current_schedule
    assert {p["course_id"] for p in at.session_state["view"]["schedule"]["picks"]} == {
        "DEMO 101",
        "DEMO 315",
        "DEMO 240",
    }


def test_unavailable_roster_retries_real_courses_without_offering_demo(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    import httpx

    starts = []

    def response(method, url, *, json=None, **kwargs):
        request = httpx.Request(method, url)
        if url.endswith("/capabilities"):
            return httpx.Response(200, request=request, json=unconfigured())
        if data := roster_directory(url):
            return httpx.Response(200, request=request, json=data)
        if url.endswith("/sessions"):
            starts.append((json["source_mode"], json["model_mode"]))
        return httpx.Response(503, request=request, json={"detail": "Cornell unavailable"})

    client = MagicMock()
    client.request.side_effect = response
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(client))
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    assert not at.exception
    assert starts == [("live", "cornell")]
    assert not any("demo" in b.label.lower() for b in at.button)
    next(b for b in at.button if b.label == app.tr("en", "重新载入 Cornell 课程")).click().run()
    assert not at.exception
    assert starts == [("live", "cornell"), ("live", "cornell")]


def test_unanswered_friday_allows_explicit_manual_resolution():
    draft = {"blocked": [], "preferred_free_days": []}
    assert app.unresolved_friday("Friday free?", draft)
    assert not app.unresolved_friday("Friday free?", {**draft, "preferred_free_days": [4]})
    assert not app.unresolved_friday(
        "Friday free?", {**draft, "blocked": [{"days": [4], "start": 0, "end": 1440}]}
    )


def test_select_course_gateway_from_roster_controls(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    import httpx

    requests = []

    def response(method, url, *, json=None):
        if url.endswith("/capabilities"):
            return httpx.Response(200, request=httpx.Request(method, url), json=unconfigured())
        if data := roster_directory(url):
            return httpx.Response(200, request=httpx.Request(method, url), json=data)
        requests.append(json)
        view = classroom_view()
        view.update(model_mode=json["model_mode"], source_mode=json["source_mode"], schedule=None)
        view["snapshot"]["term"] = json["term"]
        view["subjects"] = json["subjects"]
        return httpx.Response(200, request=httpx.Request(method, url), json=view)

    client = MagicMock()
    client.request.side_effect = response
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(client))
    screen = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    screen.radio(key="model_picker").set_value("cornell").run()
    assert not any(b.label == "Start a new plan with these settings" for b in screen.button)
    assert len(requests) == 1
    assert not screen.exception
    assert requests[-1]["model_mode"] == "cornell" and requests[-1]["source_mode"] == "live"
    assert screen.session_state["view"]["model_mode"] == "cornell"


def test_connected_first_visit_and_language_switch_preserve_the_plan(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    import httpx

    calls = []
    view = classroom_view()
    view.update(model_mode="cornell", source_mode="live", schedule=None)

    def respond(method, url, *, json=None):
        calls.append((method, url, json))
        if url.endswith("/capabilities"):
            data = {
                "cornell": {
                    "configured": True,
                    "ready": True,
                    "transport": "codespace",
                    "reason": "connected",
                }
            }
        elif roster_directory(url):
            data = roster_directory(url)
        else:
            assert url.endswith("/sessions") and json["model_mode"] == "cornell"
            data = view
        return httpx.Response(200, request=httpx.Request(method, url), json=data)

    client = MagicMock()
    client.request.side_effect = respond
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(client))
    screen = AppTest.from_file(str(Path(app.__file__)))
    screen.query_params["lang"] = "ja"
    screen.run()
    menu = screen.selectbox(key="language")
    assert menu.options == ["English", "简体中文", "Español"]
    assert menu.value == "en"
    screen.number_input(key="profile_classroom_0_lo").set_value(13.0).run()
    for lang in app.LANGUAGES:
        screen.selectbox(key="language").set_value(lang).run()
        assert not screen.exception
        example = app.tr(lang, "我是 ECE 本科生，想修 12–15 学分，周五留空。")
        placeholder = app.tr(lang, "例如：{example}", example=example)
        assert screen.chat_input[0].placeholder == placeholder
        shortcut, = screen.get("bidi_component")
        assert json.loads(shortcut.proto.json) == {
            "suggestion": example, "placeholder": placeholder, "label": app.tr(lang, "填入示例")
        }
        assert screen.number_input(key="profile_classroom_0_lo").value == 13.0
        assert screen.session_state["view"]["session_id"] == "classroom"
        assert screen.radio(key="model_picker").value == "cornell"
    assert [method for method, _, _ in calls if method == "POST"] == ["POST"]


def test_reconnect_keeps_the_existing_cornell_conversation(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    import httpx

    statuses = []
    calls = []
    view = classroom_view()
    view.update(source_mode="live", model_mode="cornell", schedule=None)

    def respond(method, url, *, json=None):
        path = url.split("/api/v1")[1]
        calls.append(path)
        if path.startswith("/capabilities"):
            ready = bool(statuses)
            statuses.append(ready)
            data = {
                "cornell": {
                    "configured": True,
                    "ready": ready,
                    "transport": "codespace",
                    "reason": "connected" if ready else "tunnel_down",
                }
            }
            if path.endswith("/reconnect"):
                assert method == "POST" and json == {}
        elif roster_directory(url):
            data = roster_directory(url)
        elif path == "/sessions":
            data = view
        else:
            raise AssertionError(f"Unexpected operation during reconnect: {path}")
        return httpx.Response(200, request=httpx.Request(method, url), json=data)

    client = MagicMock()
    client.request.side_effect = respond
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(client))
    screen = AppTest.from_file(str(Path(app.__file__))).run()
    screen.session_state["history"] = [("user", "Keep my course.")]
    screen.button(key="reconnect_cornell").click().run()
    assert not screen.exception
    assert screen.session_state["view"]["model_mode"] == "cornell"
    assert screen.session_state["history"] == [("user", "Keep my course.")]
    assert [p for p in calls if not roster_directory(p)] == [
        "/capabilities", "/sessions", "/capabilities/cornell/reconnect"
    ]


def test_fallback_exposes_actual_http_status_without_formatting_it_as_success():
    text, note = app.assistant_message(
        {
            "question": None,
            "feedback": "Local demo fallback (Cornell AI Gateway · openai.gpt-4o HTTP 429) · Keep Tuesday free.",
        },
        "cornell",
    )
    assert text == "Keep Tuesday free."
    assert "HTTP 429" in note and "local rules" in note


def start_ece_planner(monkeypatch, roster):
    from contextlib import nullcontext

    from fastapi.testclient import TestClient

    from coursecompass.api import main

    client = TestClient(main.app)
    monkeypatch.setattr(main, "cornell_status", lambda: unconfigured()["cornell"])
    monkeypatch.setattr(catalog, "published_terms", lambda: ["SP27"])
    monkeypatch.setattr(catalog, "published_subjects", lambda term: {
        "subjects": [{"code": "ECE", "name": "Electrical and Computer Engineering"}],
    })
    monkeypatch.setattr(catalog, "load_live", lambda term, subjects: roster)
    monkeypatch.setattr("httpx.Client", lambda **kwargs: nullcontext(client))
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    at.multiselect(key="subject_picker_SP27").select("ECE").run()
    return at


def test_failed_generation_explains_credit_ceiling_and_accepts_individual_eligibility(monkeypatch):
    from coursecompass.domain import Course, Evidence, Meeting, Package, Snapshot

    def section(code, day):
        return Package(id=code, credit_min=4, credit_max=4,
                       meetings=[Meeting(days=[day], start=600, end=650)])

    roster = Snapshot(id="diagnosis-test", source="Cornell", term="SP27", complete=False, courses=[
        Course(id="ECE 1110", title="Available course", packages=[section("1110", 1)]),
        Course(id="ECE 2100", title="No published section"),
        Course(id="ECE 4740", title="Integrated circuits", eligibility="unknown", packages=[section("4740", 2)],
               source="https://classes.cornell.edu/browse/roster/SP27/class/ECE/4740",
               evidence=[Evidence(label="Published eligibility text", text="Permission of instructor.",
                                  source="https://classes.cornell.edu/")]),
    ])
    at = start_ece_planner(monkeypatch, roster)
    next(w for w in at.number_input if w.label == "Minimum credits").set_value(8.0).run()
    at.button(key="confirm_profile").click().run()
    assert not at.exception and any("up to 4 credits" in w.value and "8 credits" in w.value for w in at.warning)
    at.selectbox(key="language").set_value("es").run()
    assert any("hasta 4 créditos" in w.value for w in at.warning)
    at.selectbox(key="language").set_value("zh").run()
    assert any("最高为 4 学分" in w.value and "8 学分 还差 4 学分" in w.value for w in at.warning)
    assert all("ECE 2100" not in w.value for w in at.warning)
    review_picker = next(w for w in at.selectbox if w.label == "要核对的课程")
    review_picker.select("ECE 4740").run()
    details = "".join(node.proto.body for node in at.get("html"))
    assert "Permission of instructor." in details and "roster/SP27/class/ECE/4740" in details
    assert not at.session_state["view"]["profile"]["eligible"]
    next(b for b in at.button if b.label == "我确认自己符合 ECE 4740 的选课条件").click().run()
    assert not at.session_state["view"]["profile"]["eligible"]
    at.button(key="confirm_profile").click().run()
    view = at.session_state["view"]
    assert not at.exception and view["schedule"]["credits"] == "8" and not view["diagnostics"]
    assert view["profile"]["eligible"] == ["ECE 4740"] and view["profile"]["min_credits"] == "8.0"


def test_mixed_section_permissions_apply_only_to_the_reviewed_section(monkeypatch):
    from coursecompass.domain import Course, Evidence, Meeting, Package, Snapshot

    def section(code, day, condition):
        return Package(id=code, credit_min=4, credit_max=4, enrollment_restrictions=[condition],
                       meetings=[Meeting(days=[day], start=600, end=650)])

    roster = Snapshot(id="two-policies", source="Cornell", term="SP27", courses=[
        Course(id="ECE 4700", title="A course prerequisite plus section permissions", eligibility="unknown",
               evidence=[Evidence(label="Published eligibility text", text="Prerequisite: ECE 2000.", source="")],
               packages=[section("ECE-4700-A", 1, "Instructor permission for section A."),
                         section("ECE-4700-B", 2, "Department permission for section B.")]),
        Course(id="ECE 5100", title="Section-specific eligibility only",
               packages=[section("ECE-5100-A", 3, "Enrollment is limited to Cornell Tech students."),
                         section("ECE-5100-B", 4, "Prior approval for thesis students.")]),
    ])
    at = start_ece_planner(monkeypatch, roster)
    next(w for w in at.number_input if w.label == "Minimum credits").set_value(8.).run()
    next(w for w in at.selectbox if w.label == "Campus").select("Ithaca").run()
    at.button(key="confirm_profile").click().run()

    def choose_item(label, value):
        return next(w for w in at.selectbox if w.label == label).select(value).run()

    def selected_packages():
        return next(w for w in at.multiselect if w.label == "Sections you have confirmed eligibility for")

    choose_item("Course to review", "ECE 4700")
    choose_item("Review section-specific conditions", "ECE-4700-A")
    evidence = "".join(node.proto.body for node in at.get("html"))
    assert "Prerequisite: ECE 2000." in evidence and "Instructor permission for section A." in evidence
    assert "Department permission for section B." not in evidence
    assert not at.session_state["view"]["profile"]["eligible_packages"]
    next(b for b in at.button if b.label == "I meet the course and section ECE-4700-A conditions").click().run()
    assert selected_packages().value == ["ECE-4700-A"]
    choose_item("Course to review", "ECE 5100")
    picker = next(w for w in at.selectbox if w.label == "Review section-specific conditions")
    assert picker.options == ["ECE-5100-B"]
    picker.select("ECE-5100-B").run()
    next(b for b in at.button if b.label == "I meet the conditions for section ECE-5100-B").click().run()
    assert selected_packages().value == ["ECE-4700-A", "ECE-5100-B"]
    selected_packages().unselect("ECE-4700-A").run()
    assert selected_packages().value == ["ECE-5100-B"]
    choose_item("Course to review", "ECE 4700")
    choose_item("Review section-specific conditions", "ECE-4700-B")
    next(b for b in at.button if b.label == "I meet the conditions for section ECE-4700-B").click().run()
    at.button(key="confirm_profile").click().run()
    result = at.session_state["view"]
    assert not at.exception and result["profile"]["eligible"] == ["ECE 4700"]
    assert set(result["profile"]["eligible_packages"]) == {"ECE-4700-B", "ECE-5100-B"}
    assert {p["package_id"] for p in result["schedule"]["picks"]} == {"ECE-4700-B", "ECE-5100-B"}


def test_editor_keeps_unsaved_package_confirmations_only_within_same_term(monkeypatch):
    base = Profile(term="SP27").model_dump(mode="json")
    saved = {**base, "eligible_packages": ["ECE-4700-A"]}
    monkeypatch.setattr(app.st, "session_state", {
        "manual_draft": {"session_id": "student", "base": base, "profile": saved},
    })
    old = {"session_id": "student", "draft": base}
    assert app.profile_for_editor(old)[1]["eligible_packages"] == ["ECE-4700-A"]
    new = {"session_id": "student", "draft": {**base, "term": "FA27"}}
    assert app.profile_for_editor(new)[1]["eligible_packages"] == []


def test_description_follows_selected_course_language_and_connection(monkeypatch):
    from unittest.mock import Mock

    view = {"session_id": "plan", "model_mode": "cornell"}
    state = {"cornell_status": {"ready": True}}
    monkeypatch.setattr(app.st, "session_state", state)
    fetch = Mock(side_effect=[{"language": "es", "text": "Circuitos"},
                              {"language": "zh", "text": "电路"},
                              {"language": "zh", "text": None},
                              {"language": "zh", "text": "光学"}])
    monkeypatch.setattr(app, "api", fetch)
    course = {"id": "ECE 1", "description": "Circuits"}
    assert app.description_for_board(view, course, "en") is None
    assert app.description_for_board(view, {"description": ""}, "zh") is None
    assert not fetch.called
    assert app.description_for_board(view, course, "es")["text"] == "Circuitos"
    assert app.description_for_board(view, course, "es")["text"] == "Circuitos"
    assert fetch.call_count == 1
    assert app.description_for_board(view, course, "zh")["text"] == "电路"
    state["cornell_status"]["ready"] = False
    other = {"id": "ECE 2", "description": "Optics"}
    assert app.description_for_board(view, other, "zh") is None
    fetch.assert_called_with("GET", "/courses/ECE%202/description",
                             params={"session_id": "plan", "language": "zh", "cache_only": True})
    state["cornell_status"]["ready"] = True
    assert app.description_for_board(view, other, "zh")["text"] == "光学"
    assert fetch.call_count == 4
