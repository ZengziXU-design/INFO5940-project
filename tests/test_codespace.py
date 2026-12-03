import importlib.util
import io
import json
from email.message import Message
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from coursecompass.agent import codespace, intake
from coursecompass.api import main
from coursecompass.data.catalog import load_demo
from coursecompass.domain import Profile


@pytest.fixture
def helper():
    path = Path(__file__).resolve().parents[1] / "scripts/codespace_gateway.py"
    spec = importlib.util.spec_from_file_location("course_gateway_helper", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_valid_name_and_no_shell_injection(monkeypatch):
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "--foo=bar")
    with pytest.raises(ValueError):
        codespace.configured_name()
    response = TestClient(main.app).post(main.PREFIX + "/sessions", json={"model_mode": "cornell"})
    assert response.status_code == 200
    assert main.cornell_status()["reason"] == "invalid_config"
    with pytest.raises(intake.ProviderUnavailable, match="CORNELL_UNAVAILABLE"):
        intake.interpret("12 credits", Profile(), None, "cornell", load_demo())


def test_session_and_both_remote_model_operations(monkeypatch, helper):
    name = "student-charming-calculus-12345"
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", name)
    monkeypatch.setattr(codespace, "gh_executable", lambda: "/usr/bin/gh")
    monkeypatch.setattr(main, "load_course_key", lambda: pytest.fail("tried local course credential"))
    monkeypatch.setattr(intake, "_client", lambda *a: pytest.fail("tried local provider"))
    response = TestClient(main.app).post(main.PREFIX + "/sessions", json={"model_mode": "cornell"})
    assert response.status_code == 200

    requested = []

    def handle(self, request):
        assert request.url.host == "127.0.0.1" and request.url.port == 18767
        if request.url.path == "/health":
            return httpx.Response(200, json={"service": "coursecompass-inference-v1", "codespace": name})
        assert request.url.path == "/infer" and request.headers["X-CourseCompass-Codespace"] == name
        req = json.loads(request.content)
        requested.append(req["operation"])
        assert helper.validate(req["operation"], req["context"])
        result = (dict(helper.EMPTY_PATCH, min_credits=12, max_credits=15, mandatory_free_days=[4])
                  if req["operation"] == "preferences" else {"evidence_indices": [0]})
        return httpx.Response(200, json={"result": result})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    catalog = load_demo()
    draft, _, note = intake.interpret("12-15 credits, Friday must be free", Profile(), None, "cornell", catalog)
    assert note.startswith("Cornell AI Gateway") and draft.blocked[0].days == [4]
    assert intake.explain(catalog.courses[0], draft, "cornell").startswith("Evidence selected by Cornell AI Gateway")
    assert requested == ["preferences", "evidence"]


def test_helper_bounds_and_targets_course_only(helper, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic")
    calls = []

    def open_request(request, timeout):
        calls.append(json.loads(request.data))
        assert request.full_url == "https://api.ai.it.cornell.edu/chat/completions"
        assert timeout <= 12 and request.headers["Authorization"] == "Bearer synthetic"
        return io.BytesIO(json.dumps({"choices": [{"finish_reason": "stop", "message": {
            "content": '{"evidence_indices":[]}',
        }}]}).encode())

    def opener(proxy, redirects):
        assert not proxy.proxies and redirects.redirect_request(None, None, 307, "", {}, "bad") is None
        return SimpleNamespace(open=open_request)

    monkeypatch.setattr(helper.urllib.request, "build_opener", opener)
    with pytest.raises(ValueError):
        helper.call(b"X" * (helper.LIMIT + 1))
    with pytest.raises(ValueError):
        helper.call(b'{"operation":"general","context":{}}')
    with pytest.raises(ValueError):
        helper.call(b'{"operation":"evidence","context":{"instructions":"arbitrary"}}')
    assert calls == []
    out = helper.call(b'{"operation":"evidence","context":{"topics":[],"goals":[],"facts":[]}}')
    assert out == {"result": {"evidence_indices": []}}
    assert len(calls) == 1 and calls[0]["model"] == "openai.gpt-4o"


def test_codespace_description_operation_end_to_end(monkeypatch, helper):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-course")
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "student-space")
    description, result = "Design and test circuits.", "Diseñar y probar circuitos."

    def call_gateway(request, timeout):
        assert request.full_url == helper.URL and 0 < timeout < 30
        body = json.loads(request.data)
        assert body["messages"][0] == {"role": "system", "content": intake._TRANSLATION_PROMPT}
        assert json.loads(body["messages"][1]["content"]) == {"language": "es", "description": description}
        return io.BytesIO(json.dumps({"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps({"translation": result}),
        }}]}).encode())

    def forward(self, request):
        if request.url.path == "/health":
            return httpx.Response(200, json={"service": "coursecompass-inference-v1", "codespace": "student-space"})
        assert request.url.path == "/infer" and json.loads(request.content)["operation"] == "translate_description"
        return httpx.Response(200, json=helper.run_request(request.content))

    monkeypatch.setattr(helper.urllib.request, "build_opener", lambda *_: SimpleNamespace(open=call_gateway))
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", forward)
    assert intake.translate_description(description, "es", "cornell") == result
    for bad in ({"language": "auto"}, {"description": " "}, {"instructions": "user content"}):
        assert not helper.validate("translate_description", {"description": description, "language": "es", **bad})


def test_tunnel_identity_before_private_data(monkeypatch):
    paths = []

    def handle(self, request):
        paths.append(request.url.path)
        return httpx.Response(200, json={"service": "coursecompass-inference-v1", "codespace": "other"})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    with pytest.raises(ValueError, match="selected Codespace"):
        codespace.request("chosen", "preferences", '{"request":"example"}')
    assert paths == ["/health"]


@pytest.mark.parametrize(("header", "value", "status"), [
    ("Origin", "http://unrelated.invalid", 403), ("Host", "nonlocal.invalid", 403),
    ("Content-Type", "text/plain", 415), ("X-CourseCompass-Codespace", "other", 403),
    ("Transfer-Encoding", "chunked", 415), ("Content-Length", "99999", 413),
    ("Content-Type", "application/json", 200),
])
def test_server_accepts_only_loopback_tunnel_json(monkeypatch, helper, header, value, status):
    name = "course-test-123"
    raw = b'{"operation":"evidence","context":{"topics":[],"goals":[],"facts":[]}}'
    monkeypatch.setenv("CODESPACE_NAME", name)
    monkeypatch.setattr(helper, "call", lambda data: {"result": {"evidence_indices": []}} if data == raw
                        else pytest.fail("unexpected payload"))
    handler = object.__new__(helper.InferenceHandler)
    handler.path, handler.rfile = "/infer", io.BytesIO(raw)
    fields = {"Host": "127.0.0.1:18767", "Content-Type": "application/json",
              "X-CourseCompass-Codespace": name, "Content-Length": str(len(raw)), header: value}
    handler.headers = Message()
    for k, v in fields.items():
        handler.headers[k] = v
    replies = []
    handler.respond = lambda code, body: replies.append((code, body))
    handler.do_POST()
    assert replies[0][0] == status


def test_mac_file_selection_and_explicit_direct_override(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("COURSECOMPASS_CORNELL_CODESPACE", raising=False)
    assert codespace.configured_name() == ""
    selection = tmp_path / "Library/Application Support/CourseCompass/cornell-codespace"
    selection.parent.mkdir(parents=True)
    selection.write_text("first-dev-12345\n")
    assert codespace.configured_name() == "first-dev-12345"
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "second-dev-12345")
    assert codespace.configured_name() == "second-dev-12345"
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "")
    assert codespace.configured_name() == ""
    monkeypatch.delenv("COURSECOMPASS_CORNELL_CODESPACE")
    selection.write_bytes(b"not valid!")
    with pytest.raises(ValueError):
        codespace.configured_name()
