"""Check the screen's core calendar rendering and the initial user journey."""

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


def test_board_has_matching_edit_and_inspection_targets():
    view = classroom_view()
    html = board_markup(view, "DEMO 101", locale="zh")
    assert 'draggable="true"' in html
    assert 'data-action="preview" data-id="DEMO 315"' in html
    assert 'data-action="detail" data-id="DEMO 315"' in html
    assert "时间冲突 · DEMO 210" in html
    assert html.count('class="slot ') == 6
    assert "12 学分 · 3 门" in html
    assert "11:00–11:50" in html
    assert "周五" in html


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
    assert "Asynchronous · No fixed time" in html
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
        for key in ("Alternative courses", "Weekly timetable", "Course details", "Change unavailable."):
            assert messages[key] in html
        assert localize_reason(alt["reason"], locale) in html
        assert "Cornell source &lt;original&gt;" in html and "Professor Díaz" in html
    assert board_markup(view, course["id"]) == board_markup(view, course["id"], locale="en")


def test_text_fields_support_chinese_delimiters_and_do_not_split_course_codes():
    assert app.words("info 1300，cs 1110; INFO 1300", True) == ["INFO 1300", "CS 1110"]


def unconfigured():
    return {"cornell": {"configured": False, "ready": False, "transport": "none", "reason": "not_configured"}}


def test_streamlit_intake_screen_boots_and_renders_chat(monkeypatch):
    from unittest.mock import MagicMock

    client = MagicMock()
    monkeypatch.setattr("httpx.Client", lambda **kwargs: client)
    view = classroom_view()
    view["schedule"] = None
    client.__enter__.return_value.request.return_value.json.side_effect = [unconfigured(), view]
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    assert not at.exception
    requested = client.__enter__.return_value.request.call_args.kwargs["json"]
    assert requested == {"source_mode": "live", "model_mode": "mock", "term": "SP27", "subjects": ["INFO"]}
    assert at.title[0].value == "CourseCompass"
    assert at.chat_input[0].placeholder == "Describe your preferences or request a change"
    assert any(b.label == "Confirm and generate timetable" for b in at.button)


def test_classroom_buttons_use_real_session_service(monkeypatch):
    from contextlib import nullcontext

    from fastapi.testclient import TestClient

    from coursecompass.api.main import app as service

    monkeypatch.setattr("coursecompass.api.main.cornell_status", lambda: unconfigured()["cornell"])
    client = TestClient(service)

    def recorded_roster(term, subjects):
        assert term == "SP27" and subjects == ["INFO"]
        return catalog.load_demo().model_copy(update={"term": term})

    monkeypatch.setattr(catalog, "load_live", recorded_roster)
    monkeypatch.setattr("httpx.Client", lambda **kwargs: nullcontext(client))
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    assert at.session_state["view"]["source_mode"] == "live"
    at.selectbox(key="language").set_value("zh").run()
    at.radio(key="source_picker").set_value("demo").run()
    assert at.session_state["view"]["source_mode"] == "live"
    next(b for b in at.button if b.label == "使用所选来源开始新规划").click().run()
    assert at.session_state["view"]["source_mode"] == "demo"
    for label in ("试用示例 · 保留 DEMO 101，周五留空", "周五必须无课", "确认需求并生成课表"):
        next(b for b in at.button if b.label == label).click().run(timeout=10)
        assert not at.exception
        if label.startswith("试用示例"):
            assert next(b for b in at.button if b.label == "确认需求并生成课表").disabled
    view = at.session_state["view"]
    assert view["schedule"]["credits"] == "12"
    assert {p["course_id"] for p in view["schedule"]["picks"]} == {"DEMO 101", "DEMO 210", "DEMO 240"}
    for label in ("预览指定调整", "取消调整", "预览指定调整", "确认调整"):
        next(b for b in at.button if b.label == label).click().run(timeout=10)
        assert not at.exception
    assert {p["course_id"] for p in at.session_state["view"]["schedule"]["picks"]} == {
        "DEMO 101",
        "DEMO 315",
        "DEMO 240",
    }


def test_initial_unavailable_roster_keeps_source_choice_explicit(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    import httpx

    calls = []

    def response(method, url, *, json=None):
        if url.endswith("/capabilities"):
            return httpx.Response(200, request=httpx.Request(method, url), json=unconfigured())
        if "/subjects?" in url:
            return httpx.Response(503, request=httpx.Request(method, url), json={"detail": "Cornell unavailable"})
        calls.append(json["source_mode"])
        request = httpx.Request(method, url)
        if json["source_mode"] == "live":
            return httpx.Response(503, request=request, json={"detail": "Cornell unavailable"})
        view = classroom_view()
        view["schedule"] = None
        return httpx.Response(200, request=request, json=view)

    client = MagicMock()
    client.request.side_effect = response
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(client))
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    assert not at.exception
    assert calls == ["live"]
    next(b for b in at.button if b.label == "Use the offline classroom demo").click().run()
    assert at.session_state["view"]["source_mode"] == "demo"
    assert calls == ["live", "demo"]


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
        requests.append(json)
        view = classroom_view()
        view.update(model_mode=json["model_mode"], source_mode=json["source_mode"], schedule=None)
        view["snapshot"]["term"] = json["term"]
        return httpx.Response(200, request=httpx.Request(method, url), json=view)

    client = MagicMock()
    client.request.side_effect = response
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(client))
    screen = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    screen.radio(key="model_picker").set_value("cornell").run()
    next(b for b in screen.button if b.label == "Start a new plan with these settings").click().run()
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
        assert screen.chat_input[0].placeholder == app.tr(lang, "输入选课需求或修改意见")
        assert screen.number_input(key="profile_classroom_0_lo").value == 13.0
        assert screen.session_state["view"]["session_id"] == "classroom"
        assert screen.radio(key="model_picker").value == "cornell"
    assert [method for method, _, _ in calls if method == "POST"] == ["POST"]


def test_reconnect_switches_the_existing_conversation_to_cornell(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    import httpx

    statuses = []
    calls = []
    view = classroom_view()
    view.update(source_mode="live", schedule=None)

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
        elif path == "/sessions":
            data = view
        else:
            assert path == "/sessions/model"
            assert json == {"session_id": "classroom", "revision": 0, "model_mode": "cornell"}
            data = dict(view, model_mode="cornell", revision=1)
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
    assert calls == ["/capabilities", "/sessions", "/capabilities/cornell/reconnect", "/sessions/model"]


def test_fallback_exposes_actual_http_status_without_formatting_it_as_success():
    text, note = app.assistant_message(
        {
            "question": None,
            "feedback": "Local demo fallback (Cornell AI Gateway · openai.gpt-4o HTTP 429) · Keep Tuesday free.",
        },
        "cornell",
    )
    assert text == "Keep Tuesday free."
    assert "HTTP 429" in note and "Offline rules" in note
