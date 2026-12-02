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
    html = board_markup(view, "DEMO 101")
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
    assert "异步课程 · 无固定时间" in html
    assert html.count('class="slot ') == 4


def test_text_fields_support_chinese_delimiters_and_do_not_split_course_codes():
    assert app.words("info 1300，cs 1110; INFO 1300", True) == ["INFO 1300", "CS 1110"]


def test_streamlit_intake_screen_boots_and_renders_chat(monkeypatch):
    from unittest.mock import MagicMock

    client = MagicMock()
    monkeypatch.setattr("httpx.Client", lambda **kwargs: client)
    view = classroom_view()
    view["schedule"] = None
    client.__enter__.return_value.request.return_value.json.return_value = view
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    assert not at.exception
    requested = client.__enter__.return_value.request.call_args.kwargs["json"]
    assert requested == {"source_mode": "live", "model_mode": "mock", "term": "SP27", "subjects": ["INFO"]}
    assert at.title[0].value == "CourseCompass"
    assert at.chat_input[0].placeholder == "输入选课需求或修改意见"
    assert any(b.label == "确认需求并生成课表" for b in at.button)


def test_classroom_buttons_use_real_session_service(monkeypatch):
    from contextlib import nullcontext

    from fastapi.testclient import TestClient

    from coursecompass.api.main import app as service

    client = TestClient(service)

    def recorded_roster(term, subjects):
        assert term == "SP27" and subjects == ["INFO"]
        return catalog.load_demo().model_copy(update={"term": term})

    monkeypatch.setattr(catalog, "load_live", recorded_roster)
    monkeypatch.setattr("httpx.Client", lambda **kwargs: nullcontext(client))
    at = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    assert at.session_state["view"]["source_mode"] == "live"
    next(r for r in at.radio if r.label == "课程来源").set_value("离线课堂示例").run()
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

    def response(method, url, *, json):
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
    next(b for b in at.button if b.label == "使用离线课堂示例").click().run()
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

    def response(method, url, *, json):
        requests.append(json)
        view = classroom_view()
        view.update(model_mode=json["model_mode"], source_mode=json["source_mode"], schedule=None)
        return httpx.Response(200, request=httpx.Request(method, url), json=view)

    client = MagicMock()
    client.request.side_effect = response
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(client))
    screen = AppTest.from_file(str(Path(app.__file__))).run(timeout=10)
    screen.radio(key="model_picker").set_value("cornell").run()
    next(b for b in screen.button if b.label == "使用所选来源开始新规划").click().run()
    assert not screen.exception
    assert requests[-1]["model_mode"] == "cornell" and requests[-1]["source_mode"] == "live"
    assert screen.session_state["view"]["model_mode"] == "cornell"
