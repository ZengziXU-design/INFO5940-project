"""Validated records shared by the catalog, solver, session API and timetable."""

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
    evidence: list[Evidence] = Field(default_factory=list)
    fits: dict[str, float] = Field(default_factory=dict)
    workload_hours: float | None = Field(default=None, ge=0)
    source: str = ""


class Snapshot(Record):
    id: str
    term: str
    courses: list[Course]
    source: str
    complete: bool = True


class Profile(Record):
    major: str | None = Field(default=None, max_length=100)
    degree_level: Literal["undergraduate", "masters", "doctoral"] | None = None
    degree_program: str | None = Field(default=None, max_length=100)
    college: str | None = Field(default=None, max_length=100)
    campus: str | None = Field(default=None, max_length=100)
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
    weights: dict[str, float] = Field(default_factory=lambda: DEFAULT_WEIGHTS.copy())
    credit_choices: dict[str, Credit] = Field(default_factory=dict)
    weekly_hours: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    preferred_free_days: list[Weekday] = Field(default_factory=list)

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
        return self


class ScheduleDiagnostics(Record):
    max_verified_credits: Credit | None = None
    eligible_course_ids: list[str] = Field(default_factory=list)
    eligible_package_ids: dict[str, list[str]] = Field(default_factory=dict)
    missing_section_count: int = Field(ge=0, default=0)


class Pick(Record):
    course_id: str
    package_id: str
    credits: Credit


class Schedule(Record):
    picks: list[Pick]
    credits: Credit
