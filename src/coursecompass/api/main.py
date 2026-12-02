"""Local session authority. Only this service can commit a checked timetable."""

import os
from dataclasses import dataclass, field
from threading import RLock
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from coursecompass.agent import codespace, intake
from coursecompass.agent.cornell import load_course_key
from coursecompass.data import catalog, store
from coursecompass.domain import Course, Profile, Schedule, Snapshot
from coursecompass.optimizer import engine

app = FastAPI(title="CourseCompass", version="0.4.1")
PREFIX = "/api/v1"


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Start(Payload):
    term: str = Field(default="DEMO", min_length=1, max_length=12)
    subjects: list[str] = Field(default_factory=lambda: ["INFO"], max_length=12)
    source_mode: Literal["demo", "live"] = "demo"
    model_mode: Literal["mock", "live", "cornell"] = "mock"


class Mutation(Payload):
    session_id: str
    revision: int = Field(ge=0)


class SelectModel(Mutation):
    model_mode: Literal["mock", "live", "cornell"]


class Utterance(Mutation):
    message: str = Field(min_length=1, max_length=4000)


class ConfirmProfile(Mutation):
    profile: Profile | None = None


class Edit(Mutation):
    course_id: str
    package_id: str | None = None
    outgoing_id: str | None = None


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
    session_id: str = field(default_factory=lambda: uuid4().hex)
    revision: int = 0
    confirmed: bool = False
    question: str | None = None
    message: str = ""
    status: str = "intake"
    schedule: Schedule | None = None
    alternatives: list = field(default_factory=list)
    pending: dict | None = None
    previous: Schedule | None = None
    lock: RLock = field(default_factory=RLock)

    def view(self):
        return {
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
            )
        }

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
    return {"cornell": cornell_status()}


@app.post(PREFIX + "/capabilities/cornell/reconnect")
def reconnect_cornell(req: Payload):
    return {"cornell": cornell_status(reconnect=True)}


@app.get(PREFIX + "/terms")
def terms():
    try:
        return {"terms": catalog.published_terms()}
    except Exception as exc:
        raise HTTPException(503, "Cornell terms are unavailable. Retry or start the labeled demo.") from exc


@app.get(PREFIX + "/subjects")
def subjects(term: str = Query(pattern=r"^(?:SP|SU|FA|WI)[0-9]{2}$", max_length=4)):
    try:
        return catalog.published_subjects(term)
    except ValueError as exc:
        raise HTTPException(503, "Cornell subject directory unavailable for this term.") from exc


def check_model_config(model_mode):
    if model_mode == "cornell":
        try:
            name = codespace.configured_name()
            if name:
                codespace.gh_executable()
            elif not load_course_key():
                raise HTTPException(422, "请先双击 Connect-Cornell.command，在本机配置 Cornell 课程密钥，然后重试。")
        except ValueError as exc:
            raise HTTPException(422, "请检查已选择的 Codespace 名称和本机 GitHub CLI。") from exc
    if model_mode == "live" and not (
        os.getenv("COURSECOMPASS_ENABLE_LIVE_MODEL") == "1" and os.getenv("OPENAI_API_KEY")
    ):
        raise HTTPException(
            422,
            "Hosted inference requires a local API key and explicit live-model permission. Choose the labeled offline mode to continue.",
        )


@app.post(PREFIX + "/sessions/model", response_model=View)
def select_model(req: SelectModel):
    session = session_for(req.session_id)
    check_model_config(req.model_mode)
    if req.model_mode == "cornell" and not cornell_status()["ready"]:
        raise HTTPException(503, "Cornell connection unavailable. Reconnect and try again.")
    with session.lock:
        session.guard(req.revision)
        if session.model_mode != req.model_mode:
            session.model_mode = req.model_mode
            session.pending = None
            session.revision += 1
        return session.view()


@app.post(PREFIX + "/sessions", response_model=View)
def new_session(req: Start):
    check_model_config(req.model_mode)
    try:
        snapshot = (
            catalog.load_demo() if req.source_mode == "demo" else catalog.load_live(req.term, req.subjects)
        )
    except Exception as exc:
        raise HTTPException(
            503, "Could not load the selected roster. Retry or explicitly select the demo term."
        ) from exc
    if req.source_mode == "live" and snapshot.term != req.term:
        raise HTTPException(502, "Catalog term mismatch.")
    profile = Profile(term=snapshot.term)
    session = Session(snapshot, req.source_mode, req.model_mode, profile, profile.model_copy(deep=True))
    with registry_lock:
        sessions[session.session_id] = session
    return session.view()


@app.get(PREFIX + "/sessions/{session_id}", response_model=View)
def read_session(session_id: str):
    s = session_for(session_id)
    with s.lock:
        return s.view()


@app.post(PREFIX + "/preferences/parse", response_model=View)
def parse(req: Utterance):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        draft, question = s.draft.model_copy(deep=True), s.question
    try:
        updated, question, reply = intake.interpret(
            req.message.strip(), draft, question, s.model_mode, s.snapshot
        )
        updated = Profile.model_validate(updated.model_dump() if isinstance(updated, Profile) else updated)
    except Exception as exc:
        raise HTTPException(
            422, "Could not interpret that request. Try a shorter message or edit the profile fields."
        ) from exc
    with s.lock:
        s.guard(req.revision)
        s.draft, s.question, s.message = updated, question, reply
        s.pending = None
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
        if profile.term != s.snapshot.term:
            raise HTTPException(422, "Start a session for the selected term before confirming this profile.")
        s.pending = None
        if s.schedule and engine.validate(profile, s.snapshot, s.schedule.picks):
            s.previous, s.schedule, s.alternatives = s.schedule, None, []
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
        profile = s.profile
    schedule, status, message = engine.recommend(profile, s.snapshot)
    with s.lock:
        s.guard(req.revision)
        s.status, s.message, s.pending = status, message, None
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
def course_detail(course_id: str, session_id: str):
    s = session_for(session_id)
    course = next((c for c in s.snapshot.courses if c.id == course_id), None)
    if course is None:
        raise HTTPException(404, "Course is outside this session's roster.")
    with s.lock:
        profile = s.profile
    try:
        reason = intake.explain(course, profile, s.model_mode)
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
        store.save_preferences(
            s.profile.model_dump(
                mode="json", include={"weights", "interests", "goals", "weekly_hours", "preferred_free_days"}
            )
        )
        s.message = "Saved soft preferences on this laptop."
        return s.view()


@app.post(PREFIX + "/preferences/restore", response_model=View)
def restore(req: Mutation):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        saved = store.load_preferences()
        if saved:
            allowed = {"weights", "interests", "goals", "weekly_hours", "preferred_free_days"}
            s.draft = Profile.model_validate(
                {**s.draft.model_dump(), **{k: v for k, v in saved.items() if k in allowed}}
            )
            s.pending = None
            s.revision += 1
        s.message = "Review the restored fields." if saved else "No saved preferences on this laptop."
        return s.view()
