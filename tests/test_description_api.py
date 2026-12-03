from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient

from coursecompass.agent import intake
from coursecompass.api import main
from coursecompass.data import descriptions

api = TestClient(main.app, base_url="http://testserver" + main.PREFIX + "/")
personal = {"X-CourseCompass-OpenAI-Key": "synthetic-test-key"}


@pytest.fixture(autouse=True)
def local_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path))


def start(mode="cornell", headers=None):
    response = api.post("sessions", json={"model_mode": mode}, headers=headers)
    assert response.status_code == 200
    return response.json()


def detail(plan, lang, *, course="DEMO 101", headers=None, cache_only=False):
    return api.get(f"courses/{course}/description", headers=headers, params={
        "language": lang, "session_id": plan["session_id"], "cache_only": cache_only,
    })


def change_source(plan, source):
    session = main.session_for(plan["session_id"])
    with session.lock:
        courses = [
            c.model_copy(update={"description": source}) if c.id == "DEMO 101" else c
            for c in session.snapshot.courses
        ]
        session.snapshot = session.snapshot.model_copy(update={"courses": courses})


def test_localization_cache_key_and_offline_access(monkeypatch):
    seen = []
    def translate(source, lang, mode, key):
        seen.append((source, lang, mode, key))
        return {"es": "Descripción", "zh": "课程简介"}[lang]

    monkeypatch.setattr(intake, "translate_description", translate, raising=False)
    plan = start("live", personal)
    offline = start("mock")
    source = next(c["description"] for c in plan["snapshot"]["courses"] if c["id"] == "DEMO 101")
    assert detail(plan, "en").json() == {"language": "en", "text": source}
    assert detail(plan, "es", cache_only=True).json()["text"] is None
    assert detail(plan, "es").json()["text"] is None
    assert detail(offline, "es").json()["text"] is None
    assert not seen
    assert detail(plan, "es", headers=personal).json() == {"language": "es", "text": "Descripción"}
    assert detail(offline, "es", cache_only=True).json()["text"] == "Descripción"
    assert detail(plan, "es").json()["text"] == "Descripción"
    assert detail(plan, "zh", headers=personal).json()["text"] == "课程简介"
    change_source(plan, source + " Updated.")
    assert detail(plan, "es", cache_only=True).json()["text"] is None
    assert detail(plan, "es", headers=personal).json()["text"] == "Descripción"
    assert seen == [(text, lang, "live", "synthetic-test-key") for text, lang in
                    [(source, "es"), (source, "zh"), (source + " Updated.", "es")]]


def test_failed_translations_can_retry_without_mutating_plan(monkeypatch):
    plan = start()
    source = next(c["description"] for c in plan["snapshot"]["courses"] if c["id"] == "DEMO 101")
    attempts = iter([RuntimeError("private upstream error"), "", source, "Introducción"])
    def translate(*args):
        value = next(attempts)
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(intake, "translate_description", translate, raising=False)
    for _ in range(3):
        assert detail(plan, "es").json() == {"language": "es", "text": None}
    assert detail(plan, "es").json()["text"] == "Introducción"
    assert plan == api.get("sessions/" + plan["session_id"]).json()


def test_missing_or_unknown_description(monkeypatch):
    monkeypatch.setattr(intake, "translate_description", lambda *args: pytest.fail("Called model"), raising=False)
    plan = start()
    assert detail(plan, "fr").status_code == 422
    assert detail(plan, "zh", course="IMAGINARY 1").status_code == 404
    change_source(plan, "Official description unavailable.")
    for language in ("en", "zh"):
        assert detail(plan, language).json() == {"language": language, "text": None}


def test_concurrent_requests_share_a_translation():
    entered, release = Event(), Event()
    calls = []
    def translate():
        calls.append(True)
        entered.set()
        assert release.wait(3)
        return "简介"

    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(descriptions.resolve, "Published text.", "zh", translate)
        assert entered.wait(3)
        second = pool.submit(descriptions.resolve, "Published text.", "zh", translate)
        release.set()
        assert first.result() == second.result() == "简介"
    assert len(calls) == 1
