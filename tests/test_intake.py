import io

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from coursecompass.agent import intake
from coursecompass.data.catalog import load_demo
from coursecompass.domain import Profile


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

    def fake(schema, instruction, payload):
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
    reason = intake.explain(snap.courses[0], profile, "live")
    assert "OpenAI" in reason and snap.courses[0].evidence[0].source in reason


def test_failed_provider_uses_labeled_local_and_keeps_private_text(monkeypatch):
    calls = []

    def failed(*args):
        calls.append(1)
        raise ValueError("Unavailable")

    monkeypatch.setattr(intake, "_parsed", failed)
    snap = load_demo()
    profile, _, reply = intake.interpret("Keep DEMO 101", Profile(), None, "live", snap)
    assert profile.pins == ["DEMO 101"] and "fallback" in reply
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
