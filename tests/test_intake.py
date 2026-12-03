import io
import json

import httpx
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from coursecompass.agent import intake
from coursecompass.data.catalog import load_demo
from coursecompass.domain import Profile


@pytest.mark.parametrize(("mode", "language", "target", "host", "key"), [
    ("cornell", "zh", "学生利用信号分析方法完成两个实验。", "api.ai.it.cornell.edu", "synthetic-course-key"),
    ("live", "es", "El alumnado completa dos laboratorios de análisis de señales.", "api.openai.com",
     "synthetic-personal-key"),
])
def test_translate_description_routes_only_catalog_text(monkeypatch, mode, language, target, host, key):
    source = "Students complete two labs using signal analysis."
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "")
    monkeypatch.setattr(intake, "load_course_key", lambda: "synthetic-course-key")
    calls = []

    def reply(self, request):
        calls.append(request.url.host)
        assert request.headers["authorization"] == "Bearer " + key
        body = json.loads(request.content)
        assert max(body.get("max_tokens", 0), body.get("max_completion_tokens", 0)) >= 2048
        system, data = body["messages"]
        assert system["role"] == "system" and "Do not summarize" in system["content"]
        assert json.loads(data["content"]) == {"language": language, "description": source}
        return httpx.Response(200, json={
            "id": "test", "model": body["model"], "object": "chat.completion", "created": 1,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps({"translation": target})}}],
        })

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", reply)
    assert intake.translate_description(source, language, mode, "synthetic-personal-key") == target
    assert calls == [host]


@pytest.mark.parametrize("invalid", ["", "   ", "Signal processing.", "電路。"])
def test_reject_untranslated_description(monkeypatch, invalid):
    monkeypatch.setattr(intake.codespace, "configured_name", lambda: "test-space")
    monkeypatch.setattr(intake.codespace, "request", lambda *_: {"translation": invalid})
    with pytest.raises(intake.ProviderUnavailable):
        intake.translate_description("Signal processing.", "es", "cornell")


def test_original_description_skips_inference(monkeypatch):
    monkeypatch.setattr(intake, "_parsed", lambda *args: pytest.fail("called a provider"))
    assert intake.translate_description("Signal processing.", "en", "live") == "Signal processing."
    with pytest.raises(intake.ProviderUnavailable):
        intake.translate_description("a" * 8001, "es", "live")


@pytest.mark.parametrize(
    ("opening", "answer"),
    [
        (
            "I need 12 to 15 credits. Keep DEMO 101. I want Fridays free.",
            "Friday off is a hard requirement. No Friday classes.",
        ),
        ("我想选12–15学分，保留DEMO 101，希望周五没课。", "必须，周五不能有课。"),
    ],
)
def test_conversation_then_revision_keeps_pin_and_friday(opening, answer):
    snap = load_demo()
    draft, q, reply = intake.interpret(opening, Profile(), None, "mock", snap)
    assert q and "Friday" in q and not draft.blocked and "Local" in reply
    assert draft.pins == ["DEMO 101"]
    draft, q, reply = intake.interpret(answer, draft, q, "mock", snap)
    assert q is None and [(m.days, m.start, m.end) for m in draft.blocked] == [([4], 0, 1440)]
    revised, q, _ = intake.interpret("Lower the workload and keep my fixed class.", draft, None, "mock", snap)
    assert (
        revised.weights["workload"] > draft.weights["workload"]
        and revised.blocked == draft.blocked
        and revised.pins == draft.pins
    )


def test_preference_and_invalid_bound():
    snap = load_demo()
    old = Profile()
    soft, q, _ = intake.interpret("I prefer Fridays free", old, None, "mock", snap)
    assert not q and soft.preferred_free_days == [4] and not soft.blocked
    invalid, q, reply = intake.interpret("18 to 3 credits", soft, None, "mock", snap)
    assert invalid == soft and "preserved" in reply


def test_hosted_uses_validated_change_and_explanation(monkeypatch):
    snap = load_demo()

    def fake(schema, instruction, payload, model_mode, personal_key):
        assert model_mode == "live"
        if schema is intake._EvidenceChoice:
            return schema(evidence_indices=[0])
        return schema(
            min_credits=12,
            max_credits=15,
            pins_to_add=["DEMO 101"],
            pins_to_remove=[],
            exclusions_to_add=[],
            completed_to_add=[],
            interests_to_add=["design"],
            goals_to_add=[],
            mandatory_free_days=[],
            preferred_free_days=[4],
            unavailable_to_add=[],
            weights_to_set=[],
            weekly_hours=None,
            clarification=None,
        )

    monkeypatch.setattr(intake, "_parsed", fake)
    profile, _, reply = intake.interpret("Keep DEMO 101", Profile(), None, "live", snap)
    assert profile.pins == ["DEMO 101"] and "OpenAI" in reply
    assert profile.min_credits is None and profile.max_credits is None
    target, _, _ = intake.interpret("I want 12–15 credits. Keep DEMO 101.", profile, None, "live", snap)
    assert (target.min_credits, target.max_credits) == (12, 15)
    unchanged, _, _ = intake.interpret("Keep DEMO 101", target, None, "live", snap)
    assert (unchanged.min_credits, unchanged.max_credits) == (12, 15)
    reason = intake.explain(snap.courses[0], profile, "live")
    assert "OpenAI" in reason and snap.courses[0].evidence[0].source in reason


def test_failed_provider_preserves_profile_and_keeps_private_text_local(monkeypatch):
    calls = []

    def failed(*args):
        calls.append(1)
        raise ValueError("Unavailable")

    monkeypatch.setattr(intake, "_parsed", failed)
    snap = load_demo()
    profile = Profile()
    with pytest.raises(intake.ProviderUnavailable, match="OPENAI_UNAVAILABLE"):
        intake.interpret("Keep DEMO 101", profile, None, "live", snap)
    assert not profile.pins
    intact, _, reply = intake.interpret("Official transcript: GPA...", profile, None, "live", snap)
    assert len(calls) == 1 and intact == profile and "privacy" in reply


def test_transcript_parser_reads_text_locally():
    writer = PdfWriter()
    page = writer.add_blank_page(width=400, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 20 250 Td (INFO 1300 / CS 1110 / INFO 1300) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(content)
    buffer = io.BytesIO()
    writer.write(buffer)
    assert intake.extract_ids(buffer.getvalue()) == ["INFO 1300", "CS 1110"]
    with pytest.raises(ValueError, match="manually"):
        intake.extract_ids(b"unreadable file")


def test_cornell_gateway_validates_replies_for_both_features(monkeypatch):
    seen = []
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "")
    monkeypatch.setattr(intake, "load_course_key", lambda: "course-test-only")
    monkeypatch.setenv("OPENAI_API_KEY", "commercial-test-only")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.invalid")

    def handle_request(self, request):
        assert str(request.url) == "https://api.ai.it.cornell.edu/chat/completions"
        assert request.headers["authorization"] == "Bearer course-test-only"
        payload = json.loads(request.content)
        assert payload["model"] == "openai.gpt-4o" and payload["max_tokens"] > 0
        system = payload["messages"][0]["content"]
        assert "JSON schema" in system
        if "evidence_indices" in system:
            output = {"evidence_indices": [0]}
        else:
            output = {
                "min_credits": 12,
                "max_credits": 15,
                "pins_to_add": [],
                "pins_to_remove": [],
                "exclusions_to_add": [],
                "completed_to_add": [],
                "interests_to_add": ["human-centered design"],
                "goals_to_add": [],
                "mandatory_free_days": [4],
                "preferred_free_days": [],
                "unavailable_to_add": [],
                "weights_to_set": [],
                "weekly_hours": None,
                "clarification": None,
            }
        seen.append(request.url.host)
        return httpx.Response(
            200,
            json={
                "id": "test",
                "model": "openai.gpt-4o",
                "object": "chat.completion",
                "created": 1,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json.dumps(output)},
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle_request)
    snap = load_demo()
    draft, _, reply = intake.interpret("请帮我规划设计方向的课程", Profile(), None, "cornell", snap)
    assert reply.startswith("Cornell AI Gateway (openai.gpt-4o)\n") and "fallback" not in reply
    assert draft.interests == ["human-centered design"] and draft.blocked[0].days == [4]
    evidence = intake.explain(snap.courses[0], draft, "cornell")
    assert evidence.startswith("Evidence selected by Cornell AI Gateway") and snap.courses[0].evidence[0].source in evidence
    assert "privacy" in intake.interpret("Official transcript: GPA", draft, None, "cornell", snap)[2]
    assert len(seen) == 2


@pytest.mark.parametrize("status", [200, 307, 401])
def test_cornell_rejects_bad_results_and_never_follows_redirects(monkeypatch, status):
    monkeypatch.setenv("COURSECOMPASS_CORNELL_CODESPACE", "")
    monkeypatch.setattr(intake, "load_course_key", lambda: "course-test-only")
    calls = []

    def handle_request(self, request):
        calls.append(request.url.host)
        if status == 307:
            return httpx.Response(307, headers={"location": "https://unrelated.invalid/chat/completions"})
        if status == 401:
            return httpx.Response(401, json={"error": {"message": "sensitive response text"}})
        return httpx.Response(
            200,
            json={
                "id": "bad",
                "model": "openai.gpt-4o",
                "object": "chat.completion",
                "created": 1,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": '{"interests_to_add":["invalid"]}'},
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle_request)
    original = Profile()
    with pytest.raises(intake.ProviderUnavailable) as failure:
        intake.interpret("12 to 15 credits", original, None, "cornell", load_demo())
    assert str(failure.value) == ("CORNELL_KEY_REJECTED" if status == 401 else "CORNELL_UNAVAILABLE")
    assert calls == ["api.ai.it.cornell.edu"] and original == Profile()



@pytest.mark.parametrize("message", [
    "これが私の成績証明書です", "제 학번과 성적표입니다", "Esta es mi matrícula estudiantil y mi expediente académico",
    "यह मेरी अंकतालिका है", "My student ID is here",
])
def test_private_academic_records_stay_local_in_supported_languages(monkeypatch, message):
    monkeypatch.setattr(intake, "_parsed", lambda *args: pytest.fail("private message reached the model"))
    _, _, note = intake.interpret(message, Profile(), None, "cornell", load_demo())
    assert "privacy" in note


@pytest.mark.parametrize(("text", "pending", "expected"), [
    ("I'd like 12–15", None, True),
    ("exactly 12", None, True),
    ("12", None, True),
    ("My limit is 12 hours per week", None, False),
    ("Tell me about credits", None, False),
    ("twelve, please", "How many credits?", True),
    ("Me gustaría cursar doce créditos", None, True),
    ("我想修十二学分", None, True),
    ("Keep Fridays free", "How many credits?", False),
    ("Keep CS 1110", "How many credits?", False),
    ("只想周五没课", "多少学分？", False),
    ("8 hours a week", "How many credits?", False),
    ("十二，谢谢", "多少学分？", True),
])
def test_conversational_credit_evidence(text, pending, expected):
    assert intake._mentions_credits(text, pending) == expected
