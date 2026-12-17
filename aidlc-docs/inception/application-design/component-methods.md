# CourseCompass Component Methods

[Components](components.md) · [Services](services.md) · [Dependencies](component-dependency.md)

The following Python-style names describe design responsibilities. Several share an implementation in the local FastAPI service. For concrete Pydantic types and route signatures see the [domain](../../../src/coursecompass/domain/__init__.py) and [local API](../../../src/coursecompass/api/main.py).

## Shared request and result types

| Type | Key fields and interpretation |
| --- | --- |
| StudentProfile | Term, inclusive credit bounds, pins, exclusions, unavailable intervals, manual course history, eligibility confirmations, academic background, preferred or required course-number range, campus preference, weights, goals, interests, optional topics and weekly hours outside class. |
| ProfileDraft | Proposed changes, missing fields, and ambiguities, including which constraints need explicit confirmation. |
| Course and SectionPackage | Stable term and course identity. A package contains compatible required components, their meeting intervals, credits, eligibility flags and source references. |
| CatalogSnapshot | Snapshot ID, selected term, sections and course metadata, source and retrieval time, coverage flags, and fixture provenance if applicable. |
| Schedule | Selected section-package IDs, total credits, verified meetings, score and evidence coverage. A plan can be active only after deterministic validation. |
| AlternativeCard | Course and candidate package IDs, reason and evidence coverage, fit and conflicts relative to the active timetable. Cards are independently ranked and can overlap one another. |
| CourseEdit | One incoming course and, for a swap, at most one outgoing course. Section ID may be supplied or selected from verified compatible packages during preview. |
| ChangePreview | Edit ID, base revision and snapshot ID, added and removed courses, time and credit delta, conflicts and feasibility status. Preview variants cover a one-course edit and a conversational suggestion. |
| SessionView | Session ID, revision, subject scope, draft and confirmed profile, active timetable, summary, individual alternatives, pending change, diagnostics, program references and provenance. |
| PlanningOutcome | A validated feasible result, proven infeasibility, a required-course clarification, incomplete data, or search limit reached. A verified incumbent may accompany an exhausted search and carries that limitation. |
| Error | Invalid request, stale revision or preview, blocked edit or missing local session. Stable reason codes and displayable detail accompany errors. |

## Component contracts

| Component | Method | Contract |
| --- | --- | --- |
| Timetable UI | render(view: SessionView) -> None | Present a single active weekly timetable, individual cards, course details and preview state. Conflict styling includes text. |
| Timetable UI | request_edit(course_id: CourseId, revision: Revision) -> CourseEditRequest | Map drag and click to one edit command. Official section meetings determine placement. |
| Local API | handle(request: ValidatedRequest) -> SessionView or OperationOutcome | Reject malformed payloads, forward the intended operation and map domain outcomes to typed responses. |
| Planning Service | start_session() -> SessionView | Open an empty local session and expose editable default weights. An explicit local API request can restore preferences. |
| Planning Service | interpret(session_id: SessionId, revision: Revision, message: str) -> ProfileDraft | Request clarification or return a proposed profile patch. Empty, invalid or ambiguous model responses leave the confirmed profile unchanged. |
| Planning Service | confirm_profile(session_id: SessionId, revision: Revision, draft: ConfirmedInput) -> SessionView | Accept only explicit user changes, including any hard-constraint change. Accept verified course IDs or manual edits in this path. |
| Planning Service | recommend(session_id: SessionId, revision: Revision) -> PlanningOutcome | Select and validate one feasible starting plan when available. If a compatible active plan is already present, keep it active and stage the fresh proposal for review. |
| Planning Service | preview_edit(session_id: SessionId, revision: Revision, edit: CourseEdit) -> ChangePreview | Compute affected courses, times and credits. Block edits requiring multiple removals or removing pinned courses. |
| Planning Service | confirm_change(session_id: SessionId, revision: Revision, preview_id: PreviewId) -> SessionView or Error | Revalidate the server-side preview against the current profile and snapshot. Commit atomically only if revision and preview ID still match and the result is feasible. |
| Planning Service | cancel_change(session_id: SessionId, revision: Revision, preview_id: PreviewId) -> SessionView or Error | Clear the matching pending preview while preserving active selection and credits. |
| Planning Service | course_detail(session_id: SessionId, course_id: CourseId) -> CourseDetails | Resolve both timetable and candidate cards against the same selected term. Preserve official facts, source categories and missing evidence flags. |
| Planning Service | restore_preferences(session_id: SessionId, revision: Revision) -> SessionView | Load the user's explicitly saved soft preferences into the draft for review. |
| Planning Service | save_preferences(session_id: SessionId, revision: Revision) -> SavedPreferences | Persist the confirmed soft preferences only when requested. |
| Session Store | read(session_id: SessionId) -> SessionView | Return a snapshot for computation against a known revision. |
| Session Store | transition(session_id: SessionId, expected: Revision, guard: PreviewGuard, change: StateTransition) -> SessionView or Error | Check revision and pending ID atomically. State changes atomically replace the revisioned view. Pending preview identity can change independently of the active revision. |
| Conversation | interpret_message(message: str, context: MinimizedContext) -> ProfileDraft | Use validated, allowlisted inference. Return proposed fields and questions. |
| Conversation | explain(facts: ExplanationInput) -> Explanation | Explain a validated result with cited evidence and limitations. A deterministic template remains available. |
| Catalog and Evidence | list_terms() -> TermListing | Return accessible published terms and the source or offline status. |
| Catalog and Evidence | load_term(term_id: TermId, mode: SourceMode) -> CatalogSnapshot or SourceFailure | Retrieve and normalize the selected term within bounded limits. Return a snapshot or explicit data failure. |
| Catalog and Evidence | details(snapshot: CatalogSnapshot, course_id: CourseId) -> CourseDetails | Resolve official course facts and optional attributed evidence. |
| Schedule Engine | normalize_weights(input: PreferenceWeights) -> NormalizedWeights or InputIssue | Require nonnegative finite inputs. An all-zero submission prompts for a positive weight or restoring defaults. |
| Schedule Engine | search(profile: StudentProfile, snapshot: CatalogSnapshot, current: Schedule or None, budget: SearchBudget) -> PlanningOutcome | Rank feasible results under the approved criteria. A revised recommendation is staged separately from the active schedule. Label bounded-search results. |
| Schedule Engine | alternatives(profile: StudentProfile, snapshot: CatalogSnapshot, schedule: Schedule) -> list[AlternativeCard] | Independently rank relevant individual courses, with current-timetable conflict text and remaining evidence coverage. |
| Schedule Engine | check(profile: StudentProfile, snapshot: CatalogSnapshot, schedule: Schedule) -> ValidationResult | Check term, all inclusive credit bounds, required course-number range, pins, exclusions, explicit ineligibility, campus-only conflicts, complete packages, duplicates and meeting conflicts. Cornell prerequisite notes are advisory. |
| Schedule Engine | preview(profile: StudentProfile, snapshot: CatalogSnapshot, schedule: Schedule, edit: CourseEdit) -> EditResult | Calculate one proposed edit, identify all conflicts and possible verified sections, and return a validation result with the exact changes. |
| Schedule Engine | summarize_timetable(profile, snapshot, schedule, alternatives, manual_courses) | Derive the active plan’s topic coverage, missing topics, alternatives and manual changes locally. |
| Local test helper | extract_ids(pdf_bytes: bytes) -> list[str] | Parse a text PDF in memory or raise a validation error. There is no PDF upload in the UI or API. |
| Preference Store | save(preferences: SavedPreferences) -> None | Save supported soft fields in local storage after explicit confirmation. |
| Preference Store | load() -> SavedPreferences or None | Return the current user's local profile if one was saved. |

## Local API operations

Use JSON under the `/api/v1` prefix. Streamlit submits completed-course identifiers through the profile editor. The following routes include Construction additions.

| Operation | Route |
| --- | --- |
| New session and session view | POST /sessions and GET /sessions/{session_id} |
| Provider status and reconnect | GET /capabilities and POST /capabilities/cornell/reconnect |
| Published terms and subjects | GET /terms and GET /subjects?term={term} |
| Change roster or model | POST /sessions/scope and POST /sessions/model |
| Parse, clarify or look up program credit guidance | POST /preferences/parse |
| Confirm a profile or patch | POST /preferences/confirm |
| Start planning or request a fresh recommendation | POST /schedules/recommend |
| Confirm a shortfall completion | POST /schedules/shortfall/confirm |
| Preview a manual change | POST /schedules/edits/preview |
| Confirm or cancel a pending change | POST /schedules/changes/{preview_id}/confirm and POST /schedules/changes/{preview_id}/cancel |
| Course details | GET /courses/{course_id} with session context |
| Restore or save preferences (API only) | POST /preferences/restore and POST /preferences/save |

Session mutations carry the expected revision and session ID. A stale edit returns HTTP 409. Reload the session before requesting a fresh preview. A shortfall completion uses the current server-held draft and proposal. Only the inactive draft can fall below the minimum. Even a perfect topic match cannot exceed the maximum. Confirming a completion preserves the original draft sections and rechecks the entire plan.
