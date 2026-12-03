import httpx
import pytest

from coursecompass.data import program_requirements as programs
from coursecompass.domain import Profile

DIRECTORY_ROWS = """<table><tr>
<td><a aria-describedby="majors" href="https://catalog.cornell.edu/programs/music-ba/">Music (BA)</a></td>
<td><a href="/arts-sciences/">College of Arts and Sciences</a></td></tr>
<tr><td><a aria-describedby="grad-fields" href="https://catalog.cornell.edu/programs/music-ms/">Music (MS)</a></td>
<td><a href="/graduate-school/">Graduate School</a></td></tr>
<tr><td><a aria-describedby="majors" href="https://sample.test/programs/wrong/">Wrong (BS)</a></td></tr></table>"""

CREDIT_HTML = """<h2>Program Information</h2><ul><li>Minimum Credits for Degree: 36</li></ul>
<h2>Program Requirements</h2><ul><li>Students must take at least 9 course credits per semester.</li>
<li>Students may not enroll in more than 18 credits per semester.</li>
<li>Students should take an average of 12 credits per semester.</li>
<li>Students must take at least 3 credits of studio coursework per semester.</li></ul>
<h2>University Graduation Requirements</h2><p>Students must take at least 16 credits per semester.</p>"""


@pytest.mark.parametrize("message", [
    "How many credits per semester does CS M.Eng. require?", "CS 的本科生要修多少学分？",
    "Does my program require 12 credits each semester?", "我是计算机科学专业的本科生。我的项目每学期至少需要 12 学分吗？",
    "¿Cuántos créditos por semestre se requieren en la maestría?", "look up my degree requirements",
])
def test_inquiry(message):
    assert programs.asks_about_requirements(message)


@pytest.mark.parametrize("message", ["I need 12 credits", "Can you plan 12 credits for me?",
                                   "我想修 12 学分，可以帮我排课吗？", "Show me CS classes on Tuesday"])
def test_intake_is_not_catalog_lookup(message):
    assert not programs.asks_about_requirements(message)


def test_program_reply_language_is_explicit(published):
    question = "我是 CS 本科生。查询我的项目每学期要修多少学分？"
    english = programs.lookup_requirements(question, Profile())
    assert english == programs.lookup_requirements(question, Profile(), "en")
    assert english == programs.lookup_requirements(question, Profile(), "unknown")
    for language in ("zh", "es"):
        localized = programs.lookup_requirements(question, Profile(), language)
        assert localized["text"] != english["text"]
        assert localized["sources"] == english["sources"]


def test_directory_only_returns_official_degree_links():
    rows = programs._parse_directory(DIRECTORY_ROWS)
    assert rows == [
        ["Music (BA)", "music-ba", "College of Arts and Sciences", "undergraduate"],
        ["Music (MS)", "music-ms", "Graduate School", "masters"],
    ]


def test_numbers_scoped_to_published_program_requirements():
    assert programs._program_numbers(CREDIT_HTML) == {"total": 36, "minimum": 9, "maximum": 18}
    just_total = CREDIT_HTML.replace("at least 9 course credits", "9 research credits").replace(
        "may not enroll in more than 18 credits", "are advised to average 18 credits")
    assert programs._program_numbers(just_total) == {"total": 36}
    conditional = CREDIT_HTML.replace("18 credits per semester.", "18 credits per semester without approval.")
    assert "maximum" not in programs._program_numbers(conditional)


@pytest.fixture
def published(monkeypatch):
    def read(url, parse):
        if url == programs.DIRECTORY:
            return list(programs._KNOWN) + programs._parse_directory(DIRECTORY_ROWS), "2026-12-02", "live"
        if url.endswith(("/music-ms/", "/music-ba/")):
            return parse(CREDIT_HTML), "2026-12-02", "live"
        return None, None, "unavailable"
    monkeypatch.setattr(programs, "_official_data", read)


def test_new_program_live_semester_limits_and_total(published):
    plan = Profile(major="Computer Science", degree_level="masters", degree_program="M.Eng.")
    result = programs.lookup_requirements("How many credits per semester does Music BA require?", plan)
    assert "36" in result["text"] and "9 credits per semester" in result["text"] and "18 credits" in result["text"]
    assert result["status"] == "verified" and result["basis"] == "live"
    assert any(s["url"].endswith("/music-ba/") for s in result["sources"])
    assert plan.major == "Computer Science" and plan.min_credits is None


def test_separates_academic_background_and_topic_of_question(published):
    result = programs.lookup_requirements(
        "I am a Computer Science undergraduate. How many credits does the Music MS require?", Profile())
    assert result["text"].startswith("Music (MS)")
    assert all("computer-science" not in ref["url"] for ref in result["sources"])


def test_campus_and_degree_clarification(published):
    prompt = "我是计算机科学硕士，项目每学期要求多少学分？"
    first = programs.lookup_requirements(prompt, Profile(), "zh")
    assert first["status"] == "clarify" and "Ithaca" in first["text"] and "Cornell Tech" in first["text"]
    for reply, clue in (("Ithaca M.Eng.", "12–20"), ("Cornell Tech M.Eng.", "平均"), ("M.S.", "论文")):
        chosen = programs.lookup_requirements(prompt + "\n" + reply, Profile(), "zh")
        assert chosen["status"] == "verified" and clue in chosen["text"] and programs.is_lookup_followup(reply)
    ece = programs.lookup_requirements("ECE MEng 学分要求？\nIthaca", Profile(), "zh")
    assert "36" in ece["text"] and "12–20" in ece["text"]


def test_undergraduate_full_time_is_not_the_degree_total(published):
    result = programs.lookup_requirements("CS 本科学分要求？\n工学院", Profile(), "zh")
    assert "12" in result["text"] and "123" in result["text"]
    assert any(s["url"].endswith("/computer-science-bs/") for s in result["sources"])


def test_historical_and_incomplete_results_use_bounded_claims(published):
    past = programs.lookup_requirements("Information Science MPS credit requirements?", Profile(term="FA24"), "zh")
    assert "30" in past["text"] and "39" in past["text"] and "19" in past["text"] and "历史" in past["text"]
    assert past["basis"] == "reviewed"
    assert programs.lookup_requirements("my program credit requirements", Profile())["status"] == "clarify"


def test_unavailable_directory_and_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path))
    calls = []

    async def get(url):
        calls.append(url)
        return DIRECTORY_ROWS

    monkeypatch.setattr(programs, "_download", get)
    assert programs._official_data(programs.DIRECTORY, programs._parse_directory)[2] == "live"
    assert programs._official_data(programs.DIRECTORY, programs._parse_directory)[2] == "cached"
    assert len(calls) == 1

    async def offline(url):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(programs, "_download", offline)
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path / "fresh"))
    result = programs.lookup_requirements("credit requirements?", Profile(major="Unknown Program"))
    assert result["status"] == "unavailable" and result["sources"] == [programs.DIRECTORY_SOURCE]
    fallback = programs.lookup_requirements("CS M.Eng. Ithaca credits?", Profile())
    assert "12–20" in fallback["text"] and fallback["basis"] == "reviewed" and fallback["as_of"] == programs.REVIEWED


@pytest.mark.parametrize("message", [
    "What are the credits for a Space Gastronomy MS program?",
    "查一下航天烹饪专业硕士的学分要求",
])
def test_unlisted_explicit_program_never_borrows_saved_background(published, message):
    saved = Profile(major="Computer Science", degree_level="masters", degree_program="M.S.")
    result = programs.lookup_requirements(message, saved)
    assert "34" not in result["text"] and result["sources"] == [programs.DIRECTORY_SOURCE]


def test_catalog_clarification_leaves_new_planning_turns_alone():
    assert not programs.is_lookup_followup("Add CS")
    assert not programs.is_lookup_followup("我想选心理学的课")
    assert programs.is_lookup_followup("Ithaca campus")


def test_saved_campus_survives_repeated_degree_and_can_be_overridden(published):
    saved = Profile(major="Computer Science", degree_level="masters", degree_program="M.Eng.", campus="Ithaca")
    for message in ("What are my program requirements?", "What are my CS M.Eng. credit requirements?"):
        answer = programs.lookup_requirements(message, saved)
        assert "12–20" in answer["text"] and answer["status"] == "verified"
    tech = programs.lookup_requirements("What about CS M.Eng. at Cornell Tech?", saved)
    assert "Cornell Tech" in tech["text"] and "12–20" not in tech["text"]


def test_older_degree_total_cache_does_not_change_live_shape(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path))
    url = programs.CATALOG + "music-ba/"
    programs.store.put("academic-program-v1:" + url, 123)

    async def get(_):
        return CREDIT_HTML

    monkeypatch.setattr(programs, "_download", get)
    numbers, _, origin = programs._official_data(url, programs._program_numbers)
    assert numbers["minimum"] == 9 and origin == "live"
