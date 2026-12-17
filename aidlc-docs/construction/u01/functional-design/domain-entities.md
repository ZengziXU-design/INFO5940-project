# U01 domain entities

The same identities connect the catalog, conversation, scheduling engine, local API and timetable. The [business rules](business-rules.md) determine when the objects below may represent a verified recommendation or edit.

## Catalog and profile

| Entity | Identity and meaning | Lifetime and relationships |
| --- | --- | --- |
| CatalogSnapshot | Identifies the selected term, source, retrieval time, coverage and provenance. Distinguish live Cornell, cached official and synthetic fixture data. | Immutable within one planning operation. A source refresh produces a new snapshot identity. |
| CourseOffering | A stable term and offering ID with catalog code, display title, description, instructors, source references and eligibility conditions. A published cross-listing may provide aliases for the same offering. | One snapshot contains many offerings. Each offering has zero or more inspectable section packages. |
| SectionPackage | Offering and enrollment-group identity plus selected section IDs for all required components. Records component pairing evidence, meeting disposition, credit options and any unresolved fields. | One timetable selects at most one complete package per offering. A component can have several meeting patterns. |
| MeetingPattern | For a scheduled pattern, retain weekdays, local start and end times, applicable dates and any explicit meeting-date exceptions supplied by the source. Date endpoints are inclusive and clock intervals are half-open. | Expand on dates needed for conflict checks. An explicitly untimed component and an unknown meeting are distinct values. A fully asynchronous package can have zero scheduled occurrences. |
| CreditOptions and SelectedCredit | Published fixed amount, discrete choices or published range with its constraints. A selected value carries the package and exact decimal amount. Fixed and student-selected values retain their origin. | Variable choices belong to the particular offering and package for which they are valid. Revalidate if the section or source snapshot changes. |
| EvidenceItem | Source reference, evidence category, relevant offering or instructor, retrieval or publication date when known, supported assertion, coverage and uncertainty. Missing evidence is an explicit state. | Multiple evidence items may support a detail view or an estimate. Preserve source attribution when summarizing. |
| ProfileDraft and StudentProfile | A draft carries proposed changes, unresolved fields and its base revision. The confirmed profile carries the term, credit bounds, pins, exclusions, blocked times, confirmed course history and eligibility, six soft weights, interests and outside-class study preferences. | Conversation proposes field-level changes. Confirmation binds the profile to the session. Retain a distinction among an absent value, an explicit removal and a rejected proposal. |

## Timetable and edits

| Entity | Identity and meaning | Relationships and visibility |
| --- | --- | --- |
| CourseSelection and Schedule | A selection references one package and its credit value. A schedule binds its selections to a term, snapshot and confirmed profile revision. Derive total credits and meetings from the selections. | Independent validation authorizes designation as the active timetable. Untimed selections contribute credits and appear separately. |
| AlternativeCard and CourseDetail | A card identifies an individual candidate, reason, evidence coverage, supported package choices and named conflicts relative to the active revision. Both the timetable and card resolve course details by the same offering identity. | Conflict styling affects the available actions. Inspecting a card changes only the interface selection. |
| CourseEdit and ChangePreview | An add or swap identifies an incoming offering, section and credit choice and an optional outgoing selection. A server-held preview includes its ID, base revision, snapshot, affected courses and meetings, blockers and the before/after credit totals. | A conversational suggestion may instead describe a whole candidate timetable. Both forms require explicit acceptance to replace an existing plan. |
| Session and PlanningOutcome | In-memory session ID and revision link the confirmed profile, active schedule, current pending change and latest diagnostic. Successful mutations return a fresh session view. | At most one current pending change. A later preview can supersede its ID even when the active timetable revision is unchanged. Each confirmation checks both. |
| Shortfall and completion | A verified but inactive draft, its proven credit ceiling, optional additions and the new total. | Keep the original section IDs. Only a current, fully validated and explicitly confirmed completion can become active. |
| SavedPreferences | An explicitly saved local copy of the student's approved soft preferences. | Keep this separate from session-only constraints, course history, raw conversation and personal documents. |

## Data boundaries

The editor accepts completed IDs manually. The optional PDF extraction utility is isolated from the student interface. The local save and restore routes remain API-only. Original bytes, raw transcript text, grades and credentials have no place in the provider payload, session audit or preference store. Inference receives the minimum allowed profile fields and grounded course facts for the current task. Keep independent provenance labels for catalog and inference so a live catalog paired with a mock model is represented accurately.

## Properties to verify during Construction

| Property | Example generated inputs | Expected result |
| --- | --- | --- |
| Domain serialization round trip | Term-scoped IDs, exact decimal credits, timed and untimed records, uncertainty and provenance values, profile and preview payloads | Decode after encoding preserves domain values, including optional-vs-unknown fields, precision and preview identity. |
| Overlap symmetry and boundaries | Back-to-back times, disjoint applicable dates, intersecting ranges sharing no actual weekday, multi-component packages | Swapping the two inputs preserves the overlap decision. Every valid schedule avoids shared occupied minutes. |
| Credit and course conservation | Variable-credit selections, fractional units, asynchronous courses and permutations of a selection list | Exact credit totals are independent of order. Every accepted edit matches the recalculated total, and each offering occurs once. |
| Solver validation | Tiny catalogs with pins, exclusions, ties, incomplete offerings, multiple section packages and a known complete candidate space | Each emitted plan passes a validator independent of the search. Exhaustive enumeration on small complete cases checks the claimed optimal score or lack of feasible plans. |

Use domain-aware Hypothesis generators with reproducible counterexamples and shrinking for these pure functions and serialization round trips. Exercise concurrent, stale and canceled session mutations separately with deterministic service tests. These are targets for future execution.
