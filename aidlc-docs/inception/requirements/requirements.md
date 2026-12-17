# CourseCompass Requirements

- **Status:** Original requirements approved at e45ec09. The timetable interaction revision was approved with Workflow Planning at f36a8ed. The user authorized implementation of the timetable summary and recommendation amendment.
- **Phase:** AI-DLC v1.0.1 Inception, Requirements Analysis
- **Baseline:** [Vision](../../../docs/vision.md), [Technical Environment](../../../docs/technical-environment.md), and [answered requirements questions](requirement-verification-questions.md)

## Construction changes to the timetable and profile

FR-06 and FR-08 include a summary below the weekly grid. It explains the selected sections, credits and confirmed manual choices using available evidence.

Highlight up to three relevant courses from the current term and subject scope that are outside the active timetable. Briefly state why each is worth considering and identify a known scheduling barrier when the planner has evidence for one. If the available data supports no highlighted alternatives, say so without adding weak candidates to fill the space. An unconfirmed edit leaves the summary based on the active timetable. Generating a new timetable or confirming a change refreshes the summary.

Keep the summary available without another model request. Use the interface language for the surrounding copy and retain official course or section titles. Update the README walkthrough and the relevant design documentation alongside implementation.

### Scheduling decisions

- Apply every supplied credit bound inclusively, with or without a topic. A below-minimum result is an inactive diagnostic draft. It must still respect the maximum. A completion preserves every draft section and adds only verified courses from the selected scope. Explain the additions and require explicit confirmation and validation before activation.
- Display Cornell prerequisite, corequisite and permission notes as advisory. Block known structured ineligibility and recognized campus restrictions. Distinguish the student’s home campus from preferred course location.

### Topic matching and evidence

- Interpret a primary direction and its examples separately. For example, recognize VLSI and ASIC courses from evidence of chip design, while preserving CPU/GPU and RTL as distinct areas to report when supported. Distinguish an optional introductory AI course from a primary direction.
- Preserve preferred campus information such as Ithaca in the planning draft. Use verified location information when available, and show uncertainty if the published record does not establish where the course meets.
- Report covered and missing topics. Explain an omission only when supported by a known reason. Use the [Build and Test record](../../construction/build-and-test/build-and-test-summary.md) to distinguish live Cornell checks from fixture tests.

- [x] Inspect the current timetable, confirmed profile and alternative data.
- [x] Document the summary behavior and verification cases for review.
- [x] Record the minimum-credit and prerequisite decisions and the additional baseline findings.
- [x] Record approval of the requirements amendment.

## Original intent analysis

| Item | Finding |
| --- | --- |
| User request | Complete the INFO 5940 midterm milestone for CourseCompass. Plan a conversational Cornell course recommender that translates student preferences into feasible semester schedules. |
| Request type | New project (greenfield). |
| Scope | Multiple components: a local web interface, LLM-assisted preference capture and explanation, official course data, documented evidence, and deterministic schedule optimization. |
| Complexity | Complex. Data may be incomplete, required class components must be combined correctly, and conversation updates must preserve hard constraints. |

CourseCompass serves Cornell students planning around required courses, elective interests or career goals. The [shared record](../../audit.md) documents revisions to the original answers. In particular, the team removed the transcript and saved-preferences panel. The student-facing path now uses manual IDs and session preferences.

## MVP boundary

- Retain F1–F8 as scoped below. Choose one published term at a time. A new plan can begin with empty subjects and credits. Live scheduling needs one to four selected subjects and at least one credit bound.
- Use Cornell Class Roster for published course descriptions and term-specific offerings. Use Cornell's catalog and official project or program pages for published degree requirements that students can consult and confirm for planning. Where information is unavailable or applicability is unclear, label it and allow the student to clarify.
- Support course planning with official evidence alone. The live adapter does not ingest community reviews. Leave reviews, difficulty and workload unknown without supporting evidence.
- The MVP runs locally. Institutional login, automatic enrollment, seat or waitlist guarantees, GPA prediction, multi-term scheduling, and a comprehensive individual degree audit are outside scope.

## Functional requirements

| ID | Vision / answers | Requirement and acceptance condition |
| --- | --- | --- |
| FR-01 | F1, Q1 | Capture credit targets, time constraints, course IDs and topic preferences from conversation or manual input. Show interpreted fields for review. Clarify ambiguous hard restrictions. Distinguish academic background from chosen subjects, preferred from required course-number ranges, and outside-class study hours from meeting hours. |
| FR-02 | F1, Q3 revised | Accept completed course IDs manually and allow corrections before confirmation. Keep explicit exclusions separate from prior coursework. Direct users to the editor for transcript-like messages. The web planner has no PDF import. |
| FR-03 | F2, Q2 | Load published Cornell courses for one term and one to four subjects. Retain source links, retrieval context and available section facts. A scope change invalidates the previous timetable and pending edits. Flag incomplete packages. |
| FR-04 | F3, Q6 | Display official course facts and sources. A connected model can select relevant supplied evidence for a course. Label unavailable teaching, workload and difficulty evidence. Program credit lookup distinguishes published degree totals from term requirements and asks for context or reports uncertainty. The student sets the planning target. |
| FR-05 | F4, Q4 revised | Offer six editable nonnegative weights and require at least one positive value. Use only supported criteria in scoring. Web preferences apply to the session. Explicit local save and restore of supported soft fields are API-only. |
| FR-06 | F5 | Select one validated timetable and individual alternatives for the confirmed profile. Check all supplied inclusive credit bounds, even with topic preferences, plus term, required number ranges, pins, exclusions, allowed credits, one compatible package per course and meeting conflicts. Apply the same checks to confirmed edits and completions. Keep shortfall drafts inactive. |
| FR-07 | F5 | Explain incomplete data, unavailable pins, conflicts or search limits. Distinguish advisory Cornell notes from blocking structured restrictions. Identify the credit gap for a verified partial result and offer a separate completion when possible. Avoid silently dropping pins or relaxing the maximum. |
| FR-08 | F6 | Prefill the weekly timetable with the recommended combination and list additional recommended courses individually. Clicking a course in either area opens its details and sources. A student can drag a course or use a click action to propose an addition or swap. Mute a candidate card with a time conflict and show a text cue. The card remains selectable for inspection and preview. Name affected courses and show the resulting credit total before confirmation. Canceling preserves the current timetable. Confirming applies the edit only if the resulting timetable passes deterministic checks. A pinned course remains protected unless the student explicitly changes that constraint. |
| FR-09 | F7 | Accept conversational revisions, confirm ambiguous changes, and recompute using the updated profile. For example, a request to reduce workload preserves confirmed hard constraints such as the required course and unavailable periods. Apply changes to hard constraints only when the user explicitly confirms them. |
| FR-10 | F8 | Label cached data and disclose retrieval failures. Allow manual planning against an available roster if hosted chat fails. Keep fixture and mock paths explicit in API and test scenarios. The web planner does not silently switch to synthetic courses. |

### Feasibility and ranking rules

1. Apply hard constraints before ranking and recheck them independently. Back-to-back meetings are allowed. Published advisory notes remain available for registration review.
2. Evaluate topic evidence, preferred campus and course level as applicable. The editable weights start at 25 for interest, 20 for relevance, 20 for timetable convenience, 15 for workload fit, 10 for difficulty and 10 for teaching evidence. Recompute alternative compatibility after an edit.
3. Renormalize over criteria with usable evidence. Show when estimates have limited coverage. When evidence is insufficient for meaningful comparison, show available factual differences without creating a synthetic rating.
4. Distinguish proven infeasibility from a search ending without a feasible result because of missing data or a time limit. Return a validated feasible candidate if available, and describe limitations accurately. Do not silently discard a fixed course to make a result fit.

## Non-functional requirements

| ID | Requirement | Verification in Construction |
| --- | --- | --- |
| NFR-01 Correctness | All active timetables pass independent local validation. Only an inactive draft can miss the minimum. No draft or plan can exceed a supplied maximum. | Check both bounds with topics, pins, edits, credit completions, component pairing, overlaps and back-to-back meetings. Compare small cases with exhaustive enumeration. |
| NFR-02 Privacy and safety | Bind the UI and API to loopback. Enter course IDs without uploading transcripts. Validate hosted responses and keep credentials outside Git. Save soft fields only on explicit API request. | Check rejected sensitive inputs, mock request content, key handling and allowed saved fields. |
| NFR-03 Provenance | External facts and evidence must be traceable to a source. Label missing, stale or unverified data and distinguish qualitative opinion from official information. | Inspect source links and fixture cases for missing coverage or stale information. |
| NFR-04 Reliability and responsiveness | Bound external requests and search time. Distinguish missing data, provider failures and limited searches. | Use the [U01 timing targets](../../construction/u01/nfr-requirements/nfr-requirements.md), fixtures and interruption cases with and without a validated result. |
| NFR-05 Usability | Make confirmed constraints, editable weights, the recommended timetable, and alternative-course previews visible. Course details and source links are reachable from both the timetable and the alternative list. | Walk through an initial timetable, a canceled and a confirmed swap, a follow-up revision, and an infeasible case. Check that a textual cue accompanies the conflict styling. |
| NFR-06 Reproducibility and testability | Keep extraction, data adaptation, scoring and optimization independently testable. Use documented local startup, fixtures and mock inference for repeatable tests. | Run API contract and scenario checks. Use Hypothesis with pytest for generated invariants and round-trips in scope. Use domain generators, shrinking and reproducible seeds. |

## Technical and workflow decisions

- Python 3.12 and uv, Streamlit, FastAPI and Uvicorn, Pydantic, httpx, OR-Tools CP-SAT and SQLite run locally. The default model is Cornell gateway GPT-4o. Personal OpenAI GPT-4.1 mini uses the student’s own account. Local code handles scheduling, summary and validation.
- Meet twice weekly for about 60 minutes, with short exchanges around class (Q7). Continue one shared AI-DLC workflow.
- Security and Resiliency Baseline extensions are disabled (Q8–Q9). The basic privacy, security, failure handling and local fallback requirements above remain part of the project.
- Property-Based Testing is enabled in Partial mode (Q10). PBT-02, PBT-03, PBT-07, PBT-08 and PBT-09 apply where relevant. Hypothesis covers generated invariants and round-trips.

## Acceptance scenarios

| Scenario | Expected outcome |
| --- | --- |
| New student needs 12–15 credits and cannot attend on Friday | After confirmation, prefill one validated timetable that satisfies the restrictions. Display weekly meetings, total credits, reasons, and any individually recommended alternatives. |
| Student tries an alternative that overlaps a scheduled elective | Mark the conflict and preview the courses affected and resulting credits. Canceling preserves the timetable. Confirmation applies a valid swap while preserving pinned courses and all confirmed hard constraints. |
| Student clicks a course with no review in either list or timetable | Show official course information and source links. Clearly indicate that review or workload evidence is unavailable. |
| Student enters completed course IDs | Review the list and select any exclusions separately. No transcript upload is required or offered. |
| Student asks to keep a required course and lower workload | Update the workload preference, preserve the required course and other confirmed hard constraints, and explain the resulting change. |
| Required course has no compatible section, or conditions conflict | Explain the problem and offer a user-controlled change. Do not present a conflicting course combination as feasible. |
| A chip-design course carries four credits and the student sets a three-credit maximum | Exclude the four-credit choice from active plans and drafts. An explicit topic cannot override the maximum. |
| Three verified credits match a 12–15 credit topic request | Show a nine-credit gap. Keep any completion inactive until the student confirms a validated combination within the range. |
| Cornell or the model is unavailable | Identify stale data or missing scope. Permit manual scheduling with usable data. Synthetic cases remain separately labeled for testing. |

## Traceability

See the [revised stories](../user-stories/stories.md), [U01 business rules](../../construction/u01/functional-design/business-rules.md) and [code summary](../../construction/u01/code/code-summary.md) for the observable cases, checks and implementation. The original questionnaire retains the decisions made at Inception.
