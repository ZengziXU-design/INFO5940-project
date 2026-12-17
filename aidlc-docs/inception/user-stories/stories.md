# CourseCompass User Stories

**Status:** Original stories approved at cd3ebd5. The timetable interaction revision was approved with Workflow Planning at f36a8ed.

**Basis:** [Requirements](../requirements/requirements.md), [approved generation plan](../plans/story-generation-plan.md), and [personas](personas.md).

These stories include the U01 revisions in the [shared record](../../audit.md). The original identifiers are retained. US-03 reflects the removal of transcript upload. US-06 and the synthetic portion of US-13 describe the local API and tests.

## 1. Establish the planning goal

### US-01 — Confirm the interpreted request

**As a** student planning a semester, **I want** to review the conditions CourseCompass understood, **so that** it schedules courses using the constraints I meant to specify.

**Personas:** P1, P2, P3. **Trace:** F1 / FR-01.

- **Given** a connected request for 12–15 credits and a mandatory free Friday, **when** the app interprets it, **then** the student can check both bounds and the Friday block. An ambiguous request can prompt a clarification.
- **Given** an empty subject selection or no credit target, **when** the student is ready to generate a plan, **then** the student can complete the missing fields before scheduling. A declared major does not force a search across that subject.
- **Given** a student specifies 8 study hours per week, **when** the profile is displayed, **then** it identifies those hours as study outside class and distinguishes workload estimates from class meeting times.

### US-02 — Enter and verify completed courses

**As a** student with prior coursework, **I want** to enter completed course identifiers and review the list, **so that** eligibility and repeat checks use the correct information.

**Personas:** P1, P2, P3. **Trace:** F1 / FR-02.

- **Given** two completed course identifiers typed by the student, **when** the list is reviewed, **then** the app shows the identifiers and allows corrections before using them.
- **Given** a completed course appears as a candidate, **when** repeat eligibility has not been verified and the student has not excluded it, **then** the app keeps the question separate from confirmed exclusions and makes the uncertainty visible where relevant.

### US-03 — Enter prior courses without sharing a transcript

**As a** student consulting my transcript, **I want** to provide only the course IDs needed for planning, **so that** my grades and personal records stay out of the request.

**Personas:** P1, P2, P3. **Trace:** F1 / FR-02, NFR-02.

- **Given** a student consulting a transcript, **when** they open the web editor, **then** they can enter completed course IDs directly. The editor offers no file upload.
- **Given** a message containing recognized transcript markers, **when** the hosted intake privacy check runs, **then** it directs the student to manual course entry instead of forwarding the message for interpretation.

## 2. Choose a term and set preferences

### US-04 — Use offerings for the selected term

**As a** student exploring courses across subjects, **I want** to see which offerings belong to my selected term, **so that** I can plan with courses that are listed for that term.

**Personas:** P1, P2, P3. **Trace:** F2 / FR-03, NFR-03.

- **Given** a published term and one to four selected subjects, **when** a student generates a timetable, **then** the search uses only that scope. Changing the scope requires a new recommendation.
- **Given** an offering with missing section data, **when** the planner evaluates it, **then** incomplete packages cannot enter a verified week. The planner reports gaps where known.
- **Given** a question about a program’s credit requirement, **when** a matching Cornell reference is available, **then** the response distinguishes term rules from degree totals. Uncertain cases request context or report missing evidence. The personal credit target stays under student control.

### US-05 — Adjust ranking preferences

**As a** student comparing realistic options, **I want** to adjust the relative importance of six preferences, **so that** I can favor a timetable that fits my goals.

**Personas:** P1, P2, P3. **Trace:** F4 / FR-05.

- **Given** a new profile, **when** the student opens its preferences, **then** the app offers editable defaults for career or research relevance, interest, teaching quality, workload fit, difficulty fit, and timetable convenience.
- **Given** the student increases timetable convenience, **when** recommendations are refreshed, **then** the app uses the revised weight and preserves confirmed hard constraints. Only criteria with usable evidence inform the score, and the recommendation explains which criteria were used and where evidence is missing.
- **Given** a course-number range, **when** it is preferred, **then** matching courses receive priority. When the range is required, an out-of-range course cannot be scheduled or swapped in.
- **Given** weights of 2 for interest and 6 for relevance with zeros elsewhere and evidence for both criteria, **when** they are applied, **then** they contribute 25% and 75%, respectively. Negative values are rejected.

### US-06 — Restore my own preferences through the local API

**As a** returning user of the local planning API, **I want** to restore soft preferences I chose to save, **so that** I can review them before applying them to another plan.

**Personas:** P1, P2, P3. **Trace:** F4 / FR-05, NFR-02.

- **Given** a confirmed profile, **when** the user explicitly saves and restores preferences through the API, **then** only supported soft fields return to the draft. Hard credit limits, pins, exclusions and completed courses are excluded from the saved record.
- **Given** a new web session, **when** the planner opens, **then** it starts with editable defaults. The web editor has no save or restore controls.

## 3. Review and customize the recommended timetable

### US-07 — Start with one validated timetable

**As a** student planning around degree requirements and time restrictions, **I want** the recommended course combination filled into a weekly timetable, **so that** I have a feasible starting point.

**Personas:** P1, P2, P3. **Trace:** F5 / FR-06, FR-07, NFR-01.

- **Given** a confirmed profile and a fixture with multiple ranked feasible schedules, **when** the planning view first opens, **then** exactly one timetable is prefilled with the highest-ranked validated combination found. It displays the term, meeting blocks, total credits, and grounded recommendation reasons.
- **Given** candidates with overlapping meetings, a missing required discussion, and back-to-back meetings, **when** feasibility is checked, **then** conflicting and incomplete combinations are excluded and back-to-back times are allowed. Each scheduled course appears once with one compatible section package.
- **Given** a topic and a 12–15 credit range, **when** a plan is activated, **then** both endpoints are allowed. Neither 11 nor 16 credits is acceptable. With only a maximum of three, a four-credit topic match cannot enter a plan or a draft.
- **Given** a 12-credit minimum and three verified topic credits, **when** the planner finds a shortfall, **then** it displays the inactive draft and nine-credit gap. A completion keeps the draft sections and identifies the proposed additions. Only explicit confirmation of a valid completion activates it.
- **Given** no verified completion, **when** the student inspects the shortfall, **then** the draft stays inactive and the student may revise the planning scope.

### US-08 — Try individual alternatives against the current timetable

**As a** student weighing timetable convenience and workload, **I want** to inspect and try alternative courses individually, **so that** I can personalize the recommendation while keeping my confirmed constraints.

**Personas:** P1, P2, P3. **Trace:** F5 and F6 / FR-06, FR-08, NFR-01, NFR-05.

- **Given** one feasible timetable and three relevant alternatives, **when** the result opens, **then** alternatives are presented as three individual course cards. Each card is visible even if the three alternatives could never form a feasible schedule together.
- **Given** a candidate section overlaps a scheduled elective, **when** the student drags it in or uses the click action, **then** the app marks and names the conflict, lists affected courses, and shows the resulting credits before confirmation. Canceling preserves the current timetable.
- **Given** the student confirms a replacement and the edited timetable passes deterministic checks, **when** the update is applied, **then** the weekly meeting blocks and credit total reflect the new combination and alternative compatibility is refreshed.
- **Given** a swap that removes a pin or violates a supplied credit bound, **when** it is previewed, **then** the original schedule remains active. A matching topic cannot override a bound.

### US-09 — Inspect a course and its sources

**As a** student considering an unfamiliar elective, **I want** to open the course details from the timetable or alternative list, **so that** I can verify official facts and decide how much weight to give opinions.

**Personas:** P1, P2, P3. **Trace:** F3 and F6 / FR-04, FR-08, NFR-03.

- **Given** a course on the timetable or in the alternatives, **when** the student opens it, **then** the panel shows available course details, sources and enrollment conditions. A connected model may select relevant evidence from the supplied facts.
- **Given** no sourced review or workload data, **when** the student inspects the course, **then** the missing evidence is labeled.
- **Given** an active week, **when** the student confirms a swap, **then** the local summary reflects the new choices, indicates uncovered topics and highlights up to three alternatives when available. A preview alone leaves it unchanged.

## 4. Refine the plan and recover from exceptions

### US-10 — Revise a plan without losing earlier constraints

**As a** student with a required course and a busy schedule, **I want** to revise a preference conversationally, **so that** I can improve an option without recreating the request.

**Personas:** P1, P2, P3. **Trace:** F7 / FR-09, NFR-01.

- **Given** a confirmed required course and an unavailable Friday block, **when** the student says “keep the required course and reduce workload,” **then** the next search changes the workload preference and retains the required course and Friday block.
- **Given** a follow-up that could remove a confirmed hard constraint, **when** the intent is ambiguous, **then** the app asks for confirmation and keeps the existing constraint until the student confirms a change.

### US-11 — Resolve an unavailable required course

**As a** student who pinned a required course, **I want** to know why the app cannot include it, **so that** I can verify my eligibility or decide whether to change my plan.

**Personas:** P1, P3. **Trace:** F5 / FR-07, NFR-01.

- **Given** a pinned course has no supported section package compatible with the current restrictions, **when** recommendations are requested, **then** the app identifies the course and the relevant conflict or data gap, and requests confirmation before changing the requirement.
- **Given** published Cornell prerequisites or permission notes, **when** the student views a course, **then** the conditions remain available for registration review. Recognized exclusive campus conflicts and structured ineligibility can block a course. Scheduling does not certify eligibility.

### US-12 — Understand why no schedule was found

**As a** student whose constraints may be too restrictive, **I want** an explanation and a choice of adjustments, **so that** I can decide what to change.

**Personas:** P1, P2, P3. **Trace:** F5 / FR-07, NFR-04.

- **Given** valid course data and a fixture where hard constraints are mutually incompatible, **when** the search establishes infeasibility, **then** the app says that no option meets the current constraints, explains the relevant restrictions, and offers user-controlled adjustments.
- **Given** no option was found before the search limit or required data was missing, **when** that result appears, **then** it describes the limit or data gap. Any feasible result already validated may be displayed with the limitation noted.

### US-13 — Recover from outages and reproduce a fixture scenario

**As a** team member demonstrating the product, **I want** to distinguish available live or cached data from synthetic test scenarios, **so that** the audience understands what the planner actually checked.

**Persona:** P4. **Trace:** F8 / FR-10, NFR-04, NFR-06.

- **Given** a retrieval failure, **when** a dated roster is available, **then** the student can identify its source. Without usable records, the planner reports the missing data. If chat is unavailable, the student can still edit preferences manually and plan with an available roster.
- **Given** a synthetic catalog and mock parser selected through the local API, **when** a team member runs the scripted tests, **then** the fixture path is distinguishable from live planning and can exercise recommendation, swap, revision and failure outcomes.

## Feature coverage

| Vision feature | Requirements | Stories |
| --- | --- | --- |
| F1 Conversational intake and confirmation | FR-01, FR-02 | US-01, US-02, US-03 |
| F2 Cornell course and section data | FR-03 | US-04 |
| F3 Course details and evidence | FR-04 | US-09 |
| F4 Editable weights and API preference storage | FR-05 | US-05, US-06 |
| F5 Feasibility, optimization and recovery | FR-06, FR-07 | US-07, US-08, US-11, US-12 |
| F6 Editable timetable and course details | FR-08 | US-08, US-09 |
| F7 Conversational revision | FR-09 | US-10 |
| F8 Recovery and test fixtures | FR-10 | US-13 |
