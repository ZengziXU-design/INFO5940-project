"""Local session authority. Only this service can commit a checked timetable."""

import re
from dataclasses import dataclass, field
from threading import RLock
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from coursecompass.agent import academic, codespace, course_levels, intake, subject_intent
from coursecompass.agent.cornell import load_course_key
from coursecompass.data import catalog, program_requirements, store
from coursecompass.domain import Course, Profile, Schedule, ScheduleDiagnostics, Snapshot, TimetableSummary
from coursecompass.i18n import program_language as grammar
from coursecompass.optimizer import engine

app = FastAPI(title="CourseCompass", version="0.10.1")
PREFIX = "/api/v1"
OpenAIKeyHeader = Annotated[
    SecretStr | None, Header(alias="X-CourseCompass-OpenAI-Key", include_in_schema=False)
]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


SubjectCode = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{2,8}$")]
SubjectCodes = Annotated[list[SubjectCode], Field(max_length=4)]


class Start(Payload):
    term: str = Field(default="DEMO", min_length=1, max_length=12)
    subjects: SubjectCodes = Field(default_factory=list)
    source_mode: Literal["demo", "live"] = "demo"
    model_mode: Literal["mock", "live", "cornell"] = "mock"


class Mutation(Payload):
    session_id: str
    revision: int = Field(ge=0)


class SelectModel(Mutation):
    model_mode: Literal["mock", "live", "cornell"]


class SelectScope(Mutation):
    term: str = Field(pattern=r"^(?:SP|SU|FA|WI)[0-9]{2}$")
    subjects: SubjectCodes


class Utterance(Mutation):
    profile: Profile | None = None
    message: str = Field(min_length=1, max_length=3000)
    language: Literal["en", "zh", "es"] = "en"
    reference_only: bool = False


class ConfirmProfile(Mutation):
    profile: Profile | None = None


class Edit(Mutation):
    course_id: str
    package_id: str | None = None
    outgoing_id: str | None = None


class ProgramSource(Payload):
    title: str
    url: str


class ProgramAdvice(Payload):
    text: str
    sources: list[ProgramSource]
    status: Literal["verified", "clarify", "partial", "unavailable"]
    as_of: str | None = None
    basis: Literal["reviewed", "live", "cached"] | None = None
    directory_origin: Literal["live", "cached", "unavailable"] | None = None
    directory_as_of: str | None = None


class View(Payload):
    session_id: str
    revision: int
    confirmed: bool
    question: str | None
    message: str
    status: str
    profile: Profile
    draft: Profile
    schedule: Schedule | None
    alternatives: list[dict]
    pending: dict | None
    previous: Schedule | None
    snapshot: Snapshot
    source_mode: str
    model_mode: str
    subjects: list[str]
    diagnostics: ScheduleDiagnostics | None = None
    program_advice: ProgramAdvice | None = None
    summary: TimetableSummary | None = None


class Detail(Payload):
    course: Course
    reason: str


@dataclass
class Session:
    snapshot: Snapshot
    source_mode: str
    model_mode: str
    profile: Profile
    draft: Profile
    subjects: list[str] = field(default_factory=list)
    personal_key_only: bool = False
    session_id: str = field(default_factory=lambda: uuid4().hex)
    revision: int = 0
    confirmed: bool = False
    question: str | None = None
    message: str = ""
    status: str = "intake"
    schedule: Schedule | None = None
    alternatives: list = field(default_factory=list)
    manual_courses: set[str] = field(default_factory=set)
    pending: dict | None = None
    previous: Schedule | None = None
    diagnostics: ScheduleDiagnostics | None = None
    program_advice: ProgramAdvice | None = None
    lookup_query: str | None = None
    lock: RLock = field(default_factory=RLock)

    def view(self):
        view = {
            key: getattr(self, key)
            for key in (
                "session_id",
                "revision",
                "confirmed",
                "question",
                "message",
                "status",
                "profile",
                "draft",
                "schedule",
                "alternatives",
                "pending",
                "previous",
                "snapshot",
                "source_mode",
                "model_mode",
                "subjects",
                "program_advice",
                "diagnostics",
            )
        }
        if self.schedule:
            view["summary"] = engine.summarize_timetable(
                self.profile, self.snapshot, self.schedule, self.alternatives, self.manual_courses,
            )
        return view

    def guard(self, revision):
        if revision != self.revision:
            raise HTTPException(409, "This view is out of date. Refresh and preview again.")


sessions: dict[str, Session] = {}
registry_lock = RLock()


def session_for(sid):
    with registry_lock:
        session = sessions.get(sid)
    if session is None:
        raise HTTPException(404, "Session expired. Start a new local session.")
    return session


def pending_change(session, kind, proposed, errors, course_id=None, outgoing_id=None):
    return {
        "id": uuid4().hex,
        "kind": kind,
        "revision": session.revision,
        "snapshot_id": session.snapshot.id,
        "course_id": course_id,
        "outgoing_id": outgoing_id,
        "proposed": proposed,
        "errors": errors,
    }


def require_active(session):
    if session.schedule is None:
        raise HTTPException(409, "Generate a verified timetable first.")


def cornell_status(reconnect=False):
    try:
        name = codespace.configured_name()
    except ValueError:
        return {"configured": True, "ready": False, "transport": "codespace", "reason": "invalid_config"}
    if not name:
        configured = bool(load_course_key())
        return {
            "configured": configured, "ready": configured, "transport": "direct" if configured else "none",
            "reason": "key_configured" if configured else "not_configured",
        }
    reason = codespace.forwarder.reconnect(name) if reconnect else codespace.tunnel_status(name)
    if reason == "tunnel_down":
        try:
            codespace.gh_executable()
        except ValueError:
            reason = "missing_cli"
    return {"configured": True, "ready": reason == "connected", "transport": "codespace", "reason": reason}


@app.get(PREFIX + "/capabilities")
def capabilities():
    return {"cornell": cornell_status(), "openai": {"configured": bool(intake.configured_openai_key())}}


@app.post(PREFIX + "/capabilities/cornell/reconnect")
def reconnect_cornell(req: Payload):
    return {"cornell": cornell_status(reconnect=True)}


@app.get(PREFIX + "/terms")
def terms():
    try:
        return {"terms": catalog.published_terms()}
    except Exception as exc:
        raise HTTPException(503, "Cornell terms are unavailable. Retry the roster request.") from exc


@app.get(PREFIX + "/subjects")
def subjects(term: str = Query(pattern=r"^(?:SP|SU|FA|WI)[0-9]{2}$", max_length=4)):
    try:
        return catalog.published_subjects(term)
    except ValueError as exc:
        raise HTTPException(503, "Cornell subject directory unavailable for this term.") from exc


def personal_openai_key(mode, header, *, personal_only=False):
    if mode != "live":
        return None
    if header is not None:
        key = header.get_secret_value().strip()
        if key and len(key) <= 4096 and key.isascii() and key.isprintable() and " " not in key:
            return key
        raise HTTPException(422, "OPENAI_KEY_REJECTED")
    if personal_only or not intake.configured_openai_key():
        raise HTTPException(422, "OPENAI_KEY_REQUIRED")
    return None


@app.post(PREFIX + "/sessions/model", response_model=View)
def select_model(req: SelectModel, openai_key: OpenAIKeyHeader = None):
    session = session_for(req.session_id)
    with session.lock:
        session.guard(req.revision)
        key = personal_openai_key(req.model_mode, openai_key, personal_only=session.personal_key_only)
        if session.model_mode != req.model_mode or session.personal_key_only != bool(key):
            session.model_mode = req.model_mode
            session.personal_key_only = bool(key)
            session.pending = None
            session.revision += 1
        return session.view()


def load_roster(term, subjects):
    if not subjects:
        if not catalog.is_roster_term(term):
            raise HTTPException(422, "Choose a valid Cornell term.")
        return Snapshot(id=f"{term}-unselected", term=term, source="Cornell Class Roster", courses=[], complete=False)
    try:
        snapshot = catalog.load_live(term, subjects)
    except Exception as exc:
        raise HTTPException(
            503, "Could not load the selected roster. Retry or select another term or subject."
        ) from exc
    if snapshot.term != term:
        raise HTTPException(502, "Catalog term mismatch.")
    return snapshot


@app.post(PREFIX + "/sessions", response_model=View)
def new_session(req: Start, openai_key: OpenAIKeyHeader = None):
    key = personal_openai_key(req.model_mode, openai_key)
    if req.source_mode == "live":
        snapshot = load_roster(req.term, req.subjects)
        profile = Profile(term=snapshot.term)
    else:
        snapshot = catalog.load_demo()
        profile = Profile(term=snapshot.term, min_credits=12, max_credits=15)
    session = Session(
        snapshot, req.source_mode, req.model_mode, profile, profile.model_copy(deep=True),
        subjects=list(dict.fromkeys(req.subjects)) if req.source_mode == "live" else [],
        personal_key_only=bool(key),
    )
    with registry_lock:
        sessions[session.session_id] = session
    return session.view()


def apply_scope(session, snapshot, subjects):
    term_changed = snapshot.term != session.snapshot.term
    if term_changed:
        session.lookup_query, session.program_advice = None, None

        def published_conditions(roster):
            return {
                course.id: {e.text for e in course.evidence if e.label == "Published eligibility text"}
                for course in roster.courses
            }

        old, new = published_conditions(session.snapshot), published_conditions(snapshot)
        unchanged = {cid for cid in old.keys() & new.keys() if old[cid] == new[cid]}

    def update_profile(profile):
        changes = {"term": snapshot.term}
        if term_changed:
            # Section numbers can be reused and course admission rules can change.
            changes["eligible_packages"] = []
            changes["eligible"] = [cid for cid in profile.eligible if cid in unchanged]
        return profile.model_copy(update=changes)

    session.profile = update_profile(session.profile)
    session.draft = update_profile(session.draft)
    session.snapshot, session.subjects = snapshot, subjects
    session.confirmed, session.status, session.message = False, "intake", ""
    session.schedule, session.previous, session.pending = None, None, None
    session.alternatives = []
    session.manual_courses.clear()
    session.diagnostics = None


@app.post(PREFIX + "/sessions/scope", response_model=View)
def select_scope(req: SelectScope):
    session = session_for(req.session_id)
    subjects = list(dict.fromkeys(req.subjects))
    with session.lock:
        session.guard(req.revision)
        if session.source_mode != "live":
            raise HTTPException(422, "Only a Cornell roster plan can change its scope.")
        if req.term == session.snapshot.term and set(subjects) == set(session.subjects):
            return session.view()
    snapshot = load_roster(req.term, subjects)
    with session.lock:
        session.guard(req.revision)
        apply_scope(session, snapshot, subjects)
        session.revision += 1
        return session.view()


@app.get(PREFIX + "/sessions/{session_id}", response_model=View)
def read_session(session_id: str):
    s = session_for(session_id)
    with s.lock:
        return s.view()


def parse_preferences(message, draft, question, snapshot, model_mode, personal_only, openai_key):
    try:
        key = personal_openai_key(model_mode, openai_key, personal_only=personal_only)
        updated, question, reply = intake.interpret(message, draft, question, model_mode, snapshot, key)
        return Profile.model_validate(updated.model_dump() if isinstance(updated, Profile) else updated), question, reply
    except course_levels.CourseLevelRangeError:
        raise HTTPException(422, "COURSE_LEVEL_RANGE_INVALID") from None
    except intake.ProviderUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
    except HTTPException:
        raise
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, "Could not interpret that request. Try a shorter message or edit the profile fields.") from exc


def stated_planning_requests(message):
    """Separate a student's own instructions from the credit policy they are asking about."""
    clauses = re.split(grammar.PLANNING_CLAUSES, message, flags=re.IGNORECASE)
    return " ".join(
        clause.strip() for clause in clauses
        if re.match(grammar.PERSONAL_REQUEST, clause.strip(), re.IGNORECASE)
        and not re.search(grammar.POLICY_QUESTION, clause, re.IGNORECASE)
        and not program_requirements.asks_about_requirements(clause)
    )


LOCAL_BACKGROUND_REPLY = "Academic background updated locally. Other preferences in this message may need review."
LOCAL_LEVEL_REPLY = "Course-number preference updated locally. Review the other preferences in your message."


def local_update(message, background, draft):
    try:
        updated = course_levels.extract_course_levels(message, background)
    except course_levels.CourseLevelRangeError:
        raise HTTPException(422, "COURSE_LEVEL_RANGE_INVALID") from None
    if updated is not background:
        return updated, LOCAL_LEVEL_REPLY
    if background != draft:
        return background, LOCAL_BACKGROUND_REPLY
    return None



@app.post(PREFIX + "/preferences/parse", response_model=View)
def parse(req: Utterance, openai_key: OpenAIKeyHeader = None):
    s = session_for(req.session_id)
    message = req.message.strip()
    if not message:
        raise HTTPException(422, "Enter a planning message.")
    with s.lock:
        s.guard(req.revision)
        model_mode, personal_only = s.model_mode, s.personal_key_only
        base = req.profile or s.draft
        if base.term != s.snapshot.term:
            raise HTTPException(422, "The requirements and selected term must agree.")
        draft, question, snapshot = base.model_copy(deep=True), s.question, s.snapshot
        original_subjects = list(s.subjects)
        live = s.source_mode == "live"
        pending_lookup = s.lookup_query

    followup = pending_lookup and program_requirements.is_lookup_followup(message)
    query = (pending_lookup + "\n" + message)[-6000:] if followup else message
    background = academic.extract_background(message, draft)
    selection = original_subjects
    advice = next_query = None
    if followup or program_requirements.asks_about_requirements(message):
        # Looking up a policy is independent of both the model and the student's credit target.
        advice = ProgramAdvice.model_validate(program_requirements.lookup_requirements(query, background, req.language))
        updated, reply = background, ""
        personal_request = stated_planning_requests(message)
        if personal_request:
            # Run only the separately stated planning clauses through the local parser.
            # The official rule and numbers inside the question must never become a target.
            updated, question, _ = parse_preferences(personal_request, background, question, snapshot, "mock", False, None)
        if advice.status == "clarify":
            next_query = query
    elif req.reference_only:
        local = local_update(message, background, draft)
        if local is None:
            raise HTTPException(503, "AI_CONNECTION_REQUIRED")
        updated, reply = local
    else:
        scope_names = set()
        if live:
            try:
                selection, scope_names = subject_intent.requested_subjects(message, original_subjects, snapshot.term)
            except subject_intent.SubjectError as exc:
                raise HTTPException(503 if str(exc) == "SUBJECT_DIRECTORY_UNAVAILABLE" else 422, str(exc)) from None
            if selection != original_subjects:
                snapshot = load_roster(snapshot.term, selection)
        try:
            updated, question, reply = parse_preferences(message, draft, question, snapshot, model_mode, personal_only, openai_key)
        except HTTPException as exc:
            if exc.status_code != 503 and exc.detail != "OPENAI_KEY_REQUIRED":
                raise
            local = local_update(message, background, draft)
            if local is None:
                raise
            updated, reply = local
            selection = original_subjects
        if scope_names:
            updated.interests = [
                topic for topic in updated.interests if topic in draft.interests or topic.strip().casefold() not in scope_names
            ]

    with s.lock:
        s.guard(req.revision)
        if selection != original_subjects and not reply.startswith("Local privacy check:"):
            apply_scope(s, snapshot, selection)
        s.draft, s.question, s.message = updated, question, reply
        s.program_advice, s.lookup_query = advice, next_query
        s.pending, s.diagnostics = None, None
        s.revision += 1
        return s.view()


@app.post(PREFIX + "/preferences/confirm", response_model=View)
def confirm_profile(req: ConfirmProfile):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        if s.question and req.profile is None:
            raise HTTPException(422, "Resolve the clarification or explicitly confirm the edited fields.")
        profile = req.profile or s.draft
        if profile.min_credits is None and profile.max_credits is None:
            raise HTTPException(422, "CREDIT_RANGE_REQUIRED")
        if s.source_mode == "live" and not s.subjects:
            raise HTTPException(422, "SUBJECTS_REQUIRED")
        if profile.term != s.snapshot.term:
            raise HTTPException(422, "Start a session for the selected term before confirming this profile.")
        s.pending, s.diagnostics = None, None
        if s.schedule and engine.validate(profile, s.snapshot, s.schedule.picks):
            s.previous, s.schedule, s.alternatives = s.schedule, None, []
            s.manual_courses.clear()
        elif s.schedule:
            s.alternatives = engine.alternatives(profile, s.snapshot, s.schedule)
        s.profile, s.draft, s.confirmed = profile, profile.model_copy(deep=True), True
        s.question, s.message, s.status = None, "Profile confirmed.", "confirmed"
        s.revision += 1
        return s.view()


@app.post(PREFIX + "/schedules/recommend", response_model=View)
def recommend(req: Mutation):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        if not s.confirmed or s.question or s.draft != s.profile:
            raise HTTPException(409, "Confirm your current planning profile first.")
        profile, snapshot = s.profile, s.snapshot
    schedule, status, message, diagnostics = engine.recommend_detailed(profile, snapshot)
    if diagnostics and diagnostics.draft_schedule and profile.direction_topics:
        completion = engine.recommend_detailed(profile, snapshot, draft=diagnostics.draft_schedule)
        diagnostics.completion = completion.schedule
        diagnostics.completion_limited = completion.status == "search_limit"
        if completion.schedule:
            kept = {pick.course_id for pick in diagnostics.draft_schedule.picks}
            summary = engine.summarize_timetable(profile, snapshot, completion.schedule, [], set())
            diagnostics.completion_topics = {
                item.course_id: item.topics + item.supporting_topics + item.optional_topics
                for item in summary.selected if item.course_id not in kept
            }
    with s.lock:
        s.guard(req.revision)
        s.status, s.message, s.pending, s.diagnostics = status, message, None, diagnostics
        if schedule is not None:
            errors = engine.validate(profile, s.snapshot, schedule.picks)
            if errors:
                raise HTTPException(500, "Independent schedule verification failed.")
            if s.schedule is None:
                s.schedule = schedule
                s.alternatives = engine.alternatives(profile, s.snapshot, schedule)
            elif s.schedule != schedule:
                s.revision += 1
                s.pending = pending_change(s, "recommendation", schedule, [])
                return s.view()
        s.revision += 1
        return s.view()


@app.post(PREFIX + "/schedules/shortfall/confirm", response_model=View)
def confirm_shortfall(req: Mutation):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        if not s.confirmed or s.question or s.draft != s.profile or not s.diagnostics:
            raise HTTPException(409, "Generate a current completion proposal before confirming it.")
        draft, proposal = s.diagnostics.draft_schedule, s.diagnostics.completion
        if not draft or not proposal:
            raise HTTPException(409, "Generate a current completion proposal before confirming it.")
        if (
            not s.profile.accepts_credits(proposal.credits)
            or any(pick not in proposal.picks for pick in draft.picks)
            or engine.validate(s.profile, s.snapshot, proposal.picks)
        ):
            raise HTTPException(422, "The completion no longer meets the confirmed requirements.")
        s.alternatives = engine.alternatives(s.profile, s.snapshot, proposal)
        s.schedule, s.pending, s.diagnostics = proposal, None, None
        s.manual_courses = {pick.course_id for pick in proposal.picks if pick not in draft.picks}
        s.status, s.message = "feasible", "Timetable updated."
        s.revision += 1
        return s.view()


@app.post(PREFIX + "/schedules/edits/preview", response_model=View)
def preview(req: Edit):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        require_active(s)
        proposed, errors, outgoing = engine.preview_edit(
            s.profile, s.snapshot, s.schedule, req.course_id, req.package_id, req.outgoing_id
        )
        s.pending = pending_change(s, "edit", proposed, errors, req.course_id, outgoing)
        s.message = (
            "Review the proposed course change." if not errors else "This change has scheduling blockers."
        )
        return s.view()


def current_preview(s, req, preview_id):
    s.guard(req.revision)
    if (
        not s.pending
        or s.pending["id"] != preview_id
        or s.pending["revision"] != s.revision
        or s.pending["snapshot_id"] != s.snapshot.id
    ):
        raise HTTPException(409, "The preview expired or was already handled. Preview again.")
    return s.pending


@app.post(PREFIX + "/schedules/changes/{preview_id}/confirm", response_model=View)
def confirm_edit(preview_id: str, req: Mutation):
    s = session_for(req.session_id)
    with s.lock:
        change = current_preview(s, req, preview_id)
        proposed = change["proposed"]
        if change["errors"] or not proposed or engine.validate(s.profile, s.snapshot, proposed.picks):
            raise HTTPException(422, "This change would violate the confirmed profile.")
        updated_cards = engine.alternatives(s.profile, s.snapshot, proposed)
        if change["kind"] == "edit":
            s.manual_courses.intersection_update(pick.course_id for pick in proposed.picks)
            s.manual_courses.add(change["course_id"])
        else:
            s.manual_courses.clear()
        s.schedule, s.alternatives, s.pending = proposed, updated_cards, None
        s.revision += 1
        s.status, s.message = "feasible", "Timetable updated."
        return s.view()


@app.post(PREFIX + "/schedules/changes/{preview_id}/cancel", response_model=View)
def cancel_edit(preview_id: str, req: Mutation):
    s = session_for(req.session_id)
    with s.lock:
        current_preview(s, req, preview_id)
        s.pending, s.message = None, "Preview canceled. Your timetable is unchanged."
        return s.view()


@app.get(PREFIX + "/courses/{course_id}", response_model=Detail)
def course_detail(course_id: str, session_id: str, openai_key: OpenAIKeyHeader = None):
    s = session_for(session_id)
    with s.lock:
        course = next((c for c in s.snapshot.courses if c.id == course_id), None)
        if course is None:
            raise HTTPException(404, "Course is outside this session's roster.")
        profile, model_mode, personal_only = s.profile, s.model_mode, s.personal_key_only
    try:
        key = personal_openai_key(model_mode, openai_key, personal_only=personal_only)
        reason = intake.explain(course, profile, model_mode, key)
    except HTTPException as exc:
        reason = exc.detail
    except intake.ProviderUnavailable as exc:
        reason = str(exc)
    except (ValueError, RuntimeError, OSError):
        reason = "Explanation unavailable. Inspect the attributed course facts."
    return {"course": course, "reason": reason}


@app.post(PREFIX + "/preferences/save", response_model=View)
def save(req: Mutation):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        if not s.confirmed:
            raise HTTPException(409, "Confirm your preferences first.")
        fields = store.soft_preference_fields(s.profile)
        store.save_preferences(s.profile.model_dump(mode="json", include=fields))
        s.message = "Saved soft preferences on this laptop."
        return s.view()


@app.post(PREFIX + "/preferences/restore", response_model=View)
def restore(req: Mutation):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        saved = store.load_preferences()
        if saved:
            allowed = store.soft_preference_fields(s.draft)
            s.draft = Profile.model_validate(
                {**s.draft.model_dump(), **{k: v for k, v in saved.items() if k in allowed}}
            )
            s.pending = None
            s.revision += 1
        s.message = "Review the restored fields." if saved else "No saved preferences on this laptop."
        return s.view()
