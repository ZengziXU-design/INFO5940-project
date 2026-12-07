import pytest

from coursecompass.domain import Course
from coursecompass.scoring.ranking import topic_fit


@pytest.mark.parametrize("target", [
    "IC设计", "攻读IC设计", "集成电路设计", "IC design", "diseño de circuitos integrados",
    "我想选芯片设计相关的课程", "I want courses related to chip design",
    "chip design (including CPU/GPU design)",
])
def test_broad_ic_design_goal_matches_documented_chip_design(target):
    course = Course(id="ECE 4740", title="Introduction to Digital (VLSI) Design")
    assert topic_fit(course, [target]) == 1
    course.title = "Digital ASIC Design"
    assert topic_fit(course, [target]) == 1
    course.title = "Basic Product Design"
    assert topic_fit(course, [target]) == 0


def test_specific_ic_interests_are_not_broadened_to_all_design():
    course = Course(id="ECE 4745", title="Digital ASIC Design")
    assert topic_fit(course, ["analog IC design"]) == 0
    assert topic_fit(course, ["IC设计", "robotics"]) == .5


def test_local_chat_records_chip_design_with_a_separate_credit_request():
    from coursecompass.agent.intake import interpret
    from coursecompass.data.catalog import load_demo
    from coursecompass.domain import Profile

    profile, _, _ = interpret(
        "我想选芯片设计相关的课程，12到15学分。", Profile(), None, "mock", load_demo()
    )
    assert profile.direction_topics == ["IC design"]


def test_direct_finance_title_outweighs_an_incidental_description():
    from coursecompass.scoring.ranking import topic_strengths

    title = Course(id="AEM 4570", title="Corporate Finance")
    other = Course(id="AEM 2555", title="Corporate Sustainability",
                   description="Topics include regulation. Explores climate. One example applies corporate finance.")
    assert topic_strengths(title, ["corporate finance"])["corporate finance"] > (
        topic_strengths(other, ["corporate finance"])["corporate finance"]
    )


def test_processor_use_is_not_evidence_of_processor_design():
    robotics = Course(id="ECE 4160", title="Fast Robots",
                      description="We design an autonomous vehicle using an embedded processor.")
    computing = Course(id="CS 4230", title="High-Performance Computing",
                       description="Topics include single-processor architecture and performance tuning.")
    architecture = Course(id="ECE 4750", title="Computer Architecture")
    assert topic_fit(robotics, ["CPU/GPU design"]) == 0
    assert topic_fit(computing, ["CPU/GPU design"]) == 0
    assert topic_fit(architecture, ["CPU/GPU design"]) == 1
