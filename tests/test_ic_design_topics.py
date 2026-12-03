import pytest

from coursecompass.domain import Course
from coursecompass.scoring.ranking import topic_fit


@pytest.mark.parametrize("target", ["IC设计", "攻读IC设计", "集成电路设计", "IC design", "diseño de circuitos integrados"])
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
