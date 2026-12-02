import httpx
import pytest
from fastapi.testclient import TestClient

from coursecompass.agent import codespace
from coursecompass.api import main

api = TestClient(main.app)
base = main.PREFIX


def test_capabilities_probes_identity_without_inference(monkeypatch):
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "course-test")
    calls = []

    def serve(self, request):
        calls.append((request.method, request.url.path))
        return httpx.Response(200, json={"codespace": "course-test", "service": "coursecompass-inference-v1"})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", serve)
    assert api.get(base + "/capabilities").json()["cornell"] == {
        "configured": True,
        "ready": True,
        "transport": "codespace",
        "reason": "connected",
    }
    assert calls == [("GET", "/health")]


def test_reconnect_refuses_other_service(monkeypatch):
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "course-test")
    monkeypatch.setattr(
        httpx.HTTPTransport,
        "handle_request",
        lambda self, r: httpx.Response(200, json={"codespace": "another"}),
    )
    result = api.post(base + "/capabilities/cornell/reconnect", json={}).json()
    assert result["cornell"]["reason"] == "wrong_codespace" and not result["cornell"]["ready"]
    assert api.post(base + "/capabilities/cornell/reconnect").status_code == 422


def test_switch_preserves_existing_schedule_and_draft(monkeypatch):
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "")
    monkeypatch.setattr(main, "load_course_key", lambda: "synthetic")
    v = api.post(base + "/sessions", json={}).json()

    def change(path, v, **fields):
        return api.post(
            base + path, json={"session_id": v["session_id"], "revision": v["revision"], **fields}
        )

    v = change("/preferences/parse", v, message="Exactly 12 credits").json()
    v = change("/preferences/confirm", v).json()
    v = change("/schedules/recommend", v).json()
    assert v["schedule"]
    result = change("/sessions/model", v, model_mode="cornell")
    assert result.status_code == 200
    updated = result.json()
    assert updated["model_mode"] == "cornell" and updated["revision"] == v["revision"] + 1
    for field in ["session_id", "snapshot", "schedule", "draft", "status", "confirmed", "alternatives"]:
        assert updated[field] == v[field]
    assert change("/sessions/model", v, model_mode="mock").status_code == 409


def test_probe_direct_key_is_configuration_only(monkeypatch):
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "")
    monkeypatch.setattr(main, "load_course_key", lambda: None)
    assert api.get(base + "/capabilities").json()["cornell"]["reason"] == "not_configured"
    monkeypatch.setattr(main, "load_course_key", lambda: "synthetic")
    assert api.get(base + "/capabilities").json()["cornell"]["reason"] == "key_configured"


def test_reconnect_launch_and_reuse(monkeypatch):
    from unittest.mock import Mock

    results = iter(["tunnel_down", "connected", "connected"])
    monkeypatch.setattr(codespace, "tunnel_status", lambda name: next(results))
    monkeypatch.setattr(codespace, "gh_executable", lambda: "/usr/bin/gh")
    monkeypatch.setattr(codespace.time, "sleep", lambda seconds: None)
    spawn = Mock()
    spawn.return_value.poll.return_value = None
    monkeypatch.setattr(codespace.subprocess, "Popen", spawn)
    forwarder = codespace.Forwarder()
    assert forwarder.reconnect("course-test") == "connected"
    assert forwarder.reconnect("course-test") == "connected"
    spawn.assert_called_once()
    assert spawn.call_args.args[0] == [
        "/usr/bin/gh",
        "codespace",
        "ports",
        "forward",
        "18766:18767",
        "-c",
        "course-test",
    ]
    forwarder.close()
    spawn.return_value.terminate.assert_called_once()


def test_gateway_quota_feedback_differs_from_tunnel_outage(monkeypatch):
    from coursecompass.agent import intake
    from coursecompass.data.catalog import load_demo
    from coursecompass.domain import Profile

    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "course-test")

    def respond(self, req):
        if req.url.path == "/health":
            return httpx.Response(
                200, json={"codespace": "course-test", "service": "coursecompass-inference-v1"}
            )
        return httpx.Response(200, json={"error": "http_429"})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    with pytest.raises(intake.ProviderUnavailable, match="CORNELL_QUOTA"):
        intake.interpret("12–15 credits", Profile(), None, "cornell", load_demo())
