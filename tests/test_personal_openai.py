"""Credential routing and failure behavior in the local HTTP API."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from coursecompass.api import main

api = TestClient(main.app, base_url="http://testserver" + main.PREFIX + "/")
header = "X-CourseCompass-OpenAI-Key"


def parse(plan, key=None):
    return api.post(
        "preferences/parse", headers={header: key} if key else {},
        json={"session_id": plan["session_id"], "revision": plan["revision"], "message": "Exactly 9 credits"},
    )


def details(plan, key=None):
    return api.get(
        "courses/DEMO 101", headers={header: key} if key else {}, params={"session_id": plan["session_id"]},
    )


def test_personal_key_is_request_scoped_and_used_for_chat_and_evidence(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-launch-key")
    monkeypatch.setenv("COURSECOMPASS_ENABLE_LIVE_MODEL", "1")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.invalid")
    keys = ["synthetic-first-student", "synthetic-second-student"]
    seen = []

    def reply(self, request):
        assert str(request.url) == "https://api.openai.com/v1/chat/completions"
        assert header not in request.headers
        body = json.loads(request.content)
        assert body["model"] == "gpt-4.1-mini" and all(key not in str(body) for key in keys)
        seen.append(request.headers["authorization"])
        if body["response_format"]["json_schema"]["name"] == "_EvidenceChoice":
            result = {"evidence_indices": [0]}
        else:
            result = dict.fromkeys(("min_credits", "max_credits"), 9)
            result.update({k: [] for k in (
                "pins_to_add", "pins_to_remove", "exclusions_to_add", "completed_to_add", "interests_to_add",
                "goals_to_add", "mandatory_free_days", "preferred_free_days", "unavailable_to_add",
                "weights_to_set",
            )})
            result.update(weekly_hours=None, clarification=None)
        return httpx.Response(200, json={
            "id": "test", "model": body["model"], "object": "chat.completion", "created": 1,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps(result)}}],
        })

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", reply)
    first = api.post("sessions", json={"model_mode": "live"}, headers={header: keys[0]}).json()
    second = api.post("sessions", json={"model_mode": "cornell"}).json()
    second = api.post("sessions/model", headers={header: keys[1]}, json={
        "session_id": second["session_id"], "revision": second["revision"], "model_mode": "live",
    }).json()
    assert not seen  # Choosing a key is not a billable verification call.
    for plan, key in zip([first, second], keys, strict=True):
        assert key not in str(plan) and key not in repr(main.session_for(plan["session_id"]))
        missing = parse(plan)
        assert missing.status_code == 422 and missing.json()["detail"] == "OPENAI_KEY_REQUIRED"
        assert details(plan).json()["reason"] == "OPENAI_KEY_REQUIRED"
        updated = parse(plan, key).json()
        assert float(updated["draft"]["min_credits"]) == 9 and key not in str(updated)
        evidence = details(updated, key).json()["reason"]
        assert evidence.startswith("Evidence selected by OpenAI gpt-4.1-mini\n") and key not in evidence
    assert seen == [f"Bearer {key}" for key in keys for _ in range(2)]


@pytest.mark.parametrize(("status", "code"), [
    (401, "OPENAI_KEY_REJECTED"), (403, "OPENAI_KEY_REJECTED"), (429, "OPENAI_QUOTA"),
    (307, "OPENAI_UNAVAILABLE"), (500, "OPENAI_UNAVAILABLE"),
])
def test_personal_key_errors_preserve_plan_and_do_not_echo_remote_text(monkeypatch, status, code):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("COURSECOMPASS_ENABLE_LIVE_MODEL", raising=False)
    key = "synthetic-rejected-token"
    seen = []

    def fail(self, request):
        seen.append(request.url.host)
        return httpx.Response(status, headers={"location": "https://unrelated.invalid"},
                              json={"error": {"message": f"Provider rejected {key}"}})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", fail)
    plan = api.post("sessions", json={"model_mode": "live"}, headers={header: key}).json()
    result = parse(plan, key)
    assert result.status_code == 503 and result.json() == {"detail": code}
    assert api.get("sessions/" + plan["session_id"]).json() == plan
    detail = details(plan, key).json()
    assert detail["reason"] == code and detail["course"]["id"] == "DEMO 101"
    assert seen == ["api.openai.com", "api.openai.com"]


def test_public_roster_opens_without_any_ai_key(monkeypatch):
    from coursecompass.agent import intake
    from coursecompass.data import catalog

    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "")
    monkeypatch.setattr(main, "load_course_key", lambda: None)
    monkeypatch.setattr(intake, "load_course_key", lambda: None)
    monkeypatch.delenv("COURSECOMPASS_ENABLE_LIVE_MODEL", raising=False)
    monkeypatch.setattr(catalog, "load_live", lambda term, subjects: catalog.load_demo().model_copy(
        update={"term": term}
    ))
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda *args: pytest.fail("made model request"))
    caps = api.get("capabilities").json()
    assert not caps["openai"]["configured"] and not caps["cornell"]["ready"]
    # Even if a wrong-provider header is supplied, it must never enable a Cornell call.
    plan = api.post("sessions", headers={header: "synthetic-wrong-key"}, json={
        "term": "SP27", "subjects": ["INFO"], "source_mode": "live", "model_mode": "cornell",
    }).json()
    result = parse(plan, "synthetic-wrong-key")
    assert plan["snapshot"]["term"] == "SP27" and plan["model_mode"] == "cornell"
    assert result.status_code == 503 and result.json()["detail"] == "CORNELL_UNAVAILABLE"
    assert api.get("sessions/" + plan["session_id"]).json() == plan


def test_invalid_header_never_appears_in_validation_error(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-launch-key")
    monkeypatch.setenv("COURSECOMPASS_ENABLE_LIVE_MODEL", "1")
    response = api.post("sessions", json={"model_mode": "live"}, headers={header: "synthetic invalid"})
    assert response.status_code == 422 and response.json() == {"detail": "OPENAI_KEY_REJECTED"}
