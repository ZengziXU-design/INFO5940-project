"""Validated records shared by the catalog, solver, session API and timetable."""

import re
from datetime import date as Date
from decimal import Decimal
from math import isfinite
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DEFAULT_WEIGHTS = {
    "interest": 25.0,
    "relevance": 20.0,
    "convenience": 20.0,
    "workload": 15.0,
    "difficulty": 10.0,
    "teaching": 10.0,
}
Credit = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]
Weekday = Annotated[int, Field(ge=0, le=6)]
CourseNumber = Annotated[int, Field(ge=1000, le=9999)]


def course_number(course_id: str) -> int | None:
    suffix = re.search(r"(?:^|\s)([0-9]{4})[A-Z]?$", course_id, re.IGNORECASE)
    return int(suffix[1]) if suffix else None


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Meeting(Record):
    days: list[Weekday] = Field(min_length=1)
    start: int = Field(ge=0, lt=1440)
    end: int = Field(gt=0, le=1440)
    start_date: Date | None = None
    end_date: Date | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.start >= self.end or (self.start_date and self.end_date and self.start_date > self.end_date):
            raise ValueError("The meeting must end after its start.")
        return self


class Package(Record):
    id: str
    meetings: list[Meeting] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    campuses: list[str] = Field(default_factory=list)
    enrollment_restrictions: list[str] = Field(default_factory=list)
    timing: Literal["scheduled", "async", "tba"] = "scheduled"
    complete: bool = True
    credit_min: Credit
    credit_max: Credit
    credit_step: Decimal | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def credit_bounds(self):
        if self.credit_min > self.credit_max:
            raise ValueError("Invalid package credit range.")
        return self


class Evidence(Record):
    label: str
    text: str
    source: str
    date: str | None = None


class Course(Record):
    id: str
    title: str
    description: str = ""
    instructor: str = ""
    tags: list[str] = Field(default_factory=list)
    packages: list[Package] = Field(default_factory=list)
    eligibility: Literal["eligible", "unknown", "ineligible"] = "eligible"
    enrollment_advisory: bool = False
    evidence: list[Evidence] = Field(default_factory=list)
    fits: dict[str, float] = Field(default_factory=dict)
    workload_hours: float | None = Field(default=None, ge=0)
    source: str = ""

    @property
    def has_generic_topic_title(self) -> bool:
        return bool(re.fullmatch(
            r"(?:special topics|graduate topics|undergraduate topics)(?: in .+)?",
            self.title.strip(),
            re.IGNORECASE,
        ))


class Snapshot(Record):
    id: str
    term: str
    courses: list[Course]
    source: str
    complete: bool = True


class Profile(Record):
    major: str | None = Field(default=None, max_length=100)
    degree_level: Literal["undergraduate", "masters", "doctoral"] | None = None
    course_level_min: CourseNumber | None = None
    course_level_max: CourseNumber | None = None
    course_level_mode: Literal["prefer", "only"] = "prefer"
    degree_program: str | None = Field(default=None, max_length=100)
    college: str | None = Field(default=None, max_length=100)
    campus: str | None = Field(default=None, max_length=100)
    preferred_campus: Literal["Ithaca", "Cornell Tech"] | None = None
    term: str = "DEMO"
    min_credits: Credit | None = None
    max_credits: Credit | None = None
    pins: list[str] = Field(default_factory=list)
    excluded: list[str] = Field(default_factory=list)
    completed: list[str] = Field(default_factory=list)
    eligible: list[str] = Field(default_factory=list)
    eligible_packages: list[str] = Field(default_factory=list)
    blocked: list[Meeting] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    goals: list[str] = Field(default_factory=list)
    optional_topics: list[str] = Field(default_factory=list)
    weights: dict[str, float] = Field(default_factory=lambda: DEFAULT_WEIGHTS.copy())
    credit_choices: dict[str, Credit] = Field(default_factory=dict)
    weekly_hours: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    preferred_free_days: list[Weekday] = Field(default_factory=list)

    @property
    def direction_topics(self) -> list[str]:
        return list(dict.fromkeys(topic.strip() for topic in [*self.interests, *self.goals] if topic.strip()))

    @property
    def has_course_level_range(self) -> bool:
        return self.course_level_min is not None or self.course_level_max is not None

    def matches_course_level(self, course_id: str) -> bool:
        if not self.has_course_level_range:
            return True
        number = course_number(course_id)
        return (number is not None
                and (self.course_level_min is None or number >= self.course_level_min)
                and (self.course_level_max is None or number <= self.course_level_max))

    def permits_course_level(self, course_id: str) -> bool:
        return self.course_level_mode != "only" or self.matches_course_level(course_id)

    def accepts_credits(self, amount: Decimal) -> bool:
        return (
            (self.min_credits is not None or self.max_credits is not None)
            and (self.min_credits is None or self.min_credits <= amount)
            and (self.max_credits is None or amount <= self.max_credits)
        )

    def credit_range_label(self) -> str:
        if self.min_credits is None:
            return f"≤ {self.max_credits}" if self.max_credits is not None else ""
        if self.max_credits is None:
            return f"≥ {self.min_credits}"
        return f"{self.min_credits}–{self.max_credits}"

    @field_validator("weights")
    @classmethod
    def valid_weights(cls, value):
        if (
            set(value) != set(DEFAULT_WEIGHTS)
            or not all(isfinite(v) and v >= 0 for v in value.values())
            or not any(value.values())
        ):
            raise ValueError("Use six finite, nonnegative weights and at least one positive weight.")
        return value

    @model_validator(mode="after")
    def valid_bounds(self):
        if self.min_credits is not None and self.max_credits is not None and self.max_credits < self.min_credits:
            raise ValueError("Maximum credits must be at least minimum credits.")
        if (self.course_level_min is not None and self.course_level_max is not None
                and self.course_level_max < self.course_level_min):
            raise ValueError("Maximum course number must be at least minimum course number.")
        return self


class Pick(Record):
    course_id: str
    package_id: str
    credits: Credit


class Schedule(Record):
    picks: list[Pick]
    credits: Credit


class ScheduleDiagnostics(Record):
    max_verified_credits: Credit | None = None
    draft_schedule: Schedule | None = None
    completion: Schedule | None = None
    completion_limited: bool = False
    completion_topics: dict[str, list[str]] = Field(default_factory=dict)
    eligible_course_ids: list[str] = Field(default_factory=list)
    eligible_package_ids: dict[str, list[str]] = Field(default_factory=dict)
    missing_section_count: int = Field(ge=0, default=0)
    direction_course_ids: list[str] = Field(default_factory=list)
    direction_blockers: dict[str, str] = Field(default_factory=dict)


class SummaryCourse(Record):
    course_id: str
    package_id: str
    topics: list[str] = Field(default_factory=list)
    supporting_topics: list[str] = Field(default_factory=list)
    optional_topics: list[str] = Field(default_factory=list)
    pinned: bool = False
    manual: bool = False
    reason: str = ""


class TimetableSummary(Record):
    selected: list[SummaryCourse]
    highlights: list[SummaryCourse]
    uncovered_topics: list[str]
    uncovered_optional_topics: list[str]
    campus_unknown: list[str]
    campus_mismatch: list[str]
