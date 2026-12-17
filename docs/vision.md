# Vision Document — CourseCompass

**Project type:** New, local-first LLM-integrated web application  
**Audience:** Cornell students across majors and degree programs who are planning a semester
**Planning horizon:** Inception by November 24, 2026; functional MVP by December 16, 2026
**Status:** Original baseline approved at e45ec09. The timetable interaction revision was approved with Workflow Planning at f36a8ed. The scope below incorporates changes from U01. See the [shared record](../aidlc-docs/audit.md) for decisions and [current workflow status](../aidlc-docs/aidlc-state.md) for approvals.

## 1. Executive Summary

CourseCompass helps Cornell students turn a request such as “12–15 credits, ECE, Fridays free” into an editable weekly plan. A hosted model helps interpret the request. The student reviews the fields before a local solver checks section combinations for one published term and up to four selected subjects. The result is one recommended week and individual alternatives to inspect or swap. If topic matches fall short, the student can review a partial draft and consider additional courses before committing.

## 2. Problem Statement

A student selecting courses must jointly consider credits, meeting times, prerequisites, degree progress, topic fit, instructor experience, assessment style, workload, and individual schedules. Cornell's catalog and official program pages provide published degree and program requirements. The Cornell Class Roster provides course descriptions and term-specific section details. Qualitative information can be scattered across department sites and student discussions. Optimizing courses one at a time can produce an infeasible or unbalanced schedule once the student combines them.

Students can see how changing one course affects the rest of their week. Planning checks cover scheduling constraints. Cornell determines registration and degree eligibility.

## 3. Target Users and Primary Jobs

CourseCompass serves students across Cornell majors and degree programs. The examples below are organized by planning goals.

| Persona | Need | Example request |
| --- | --- | --- |
| Student planning around program requirements | Use published requirements to identify required courses, then balance prerequisites, interests, credits, and meeting times | “I need to take a course required by my program, reach 12–15 credits, and keep Friday afternoon free.” |
| Student exploring another field | Compare electives across subjects while managing workload | “I want to try a public policy or design elective that fits around my required courses.” |
| Research-oriented student | Prioritize technical depth and research relevance | “I want theory-focused classes but not three heavy proof courses together.” |

The program lookup links to published Cornell rules when available. Students decide which rules to apply and enter a personal credit target separately. They type completed course IDs in the editor and specify any courses to exclude. The team removed transcript upload to keep the form focused on the identifiers needed for planning.

## 4. User Inputs and Preference Categories

**Hard constraints.** Each active timetable must satisfy both inclusive credit bounds when supplied, even for a specific topic. A student can also set only one bound. The planner honors the selected term, pins, exclusions, required course-number limits, blocked times and supported component pairings. Each course uses one package of sections. Meetings may touch but cannot overlap. A below-minimum result is an inactive draft. A completion must preserve its sections, satisfy every bound and receive confirmation. The maximum also applies to drafts.

**Study time.** The weekly budget covers study outside class. Workload estimates require evidence for each course in the combination.

**Soft preferences.** Students can edit six nonnegative weights. The initial values are interest 25, career or research relevance 20, convenience 20, workload 15, difficulty 10 and teaching 10. Scoring normalizes over supported criteria with positive weight. Missing evidence does not count as a poor rating.

**Profile lifetime.** The web editor keeps preferences for the current planning session. The local API supports explicit save and restore of selected soft preferences. Those actions are absent from the web interface.

**Academic context.** Students may enter major, degree level, program, college and campus. Course-number bounds can be preferred or required. A preferred course campus and optional topics guide comparison without guaranteeing a match.

## 5. Full Product Vision (Beyond MVP)

In a mature product, CourseCompass could support multiple universities and terms, multi-term prerequisite planning, official program-specific degree audits, deeper authorized academic-record integrations, richer evidence from permitted course evaluation sources, enrollment-status monitoring, and integration with personal calendars. Future optimization could model travel time, exam clustering, uncertainty in workload, and multi-term opportunity costs.

## 6. MVP Scope — Features In

| ID | Feature | User value and expected behavior |
| --- | --- | --- |
| F1 | Conversation and review | Use the connected model for request interpretation and clarification. Review fields and manually enter completed course IDs before generating a plan. |
| F2 | Cornell offerings | Choose one published term and one to four subjects. Show available course and section data, source links and the date of cached records. |
| F3 | Course information | Inspect official facts, published enrollment conditions and the evidence behind recommendations. Identify missing teaching, difficulty and workload data. |
| F4 | Editable weighted preference profile | Expose six preference weights, allow user adjustments, normalize weights, and distinguish soft preferences from hard constraints. |
| F5 | Feasibility and recovery | Verify one recommended week. Explain shortfalls, blockers or search limits. When possible, offer a completion for an inactive draft and check the same constraints on each edit. |
| F6 | Editable timetable | Open details from the weekly grid or alternatives. Drag or click to preview additions and swaps. Show conflicts, affected courses and resulting credits before confirmation. The local summary reports topic coverage and highlights up to three alternatives. |
| F7 | Conversational revision | Update one or more preferences and recompute a recommendation while preserving other hard constraints. |
| F8 | Local recovery and tests | Show cached course data when available and allow manual planning if the model is unavailable. Synthetic courses and mock inference are available through the API and automated tests. |

**Enrollment conditions.** Cornell prerequisites, corequisites and permission notes are advisory. Students review them before registering. The planner blocks explicit campus conflicts it can recognize, structured ineligibility and unverified section packages. A completed course alone does not forbid a repeat.

## 7. MVP Scope — Features Out

| Feature excluded | Reason | Future direction |
| --- | --- | --- |
| Automatic enrollment, add/drop, and Cornell authentication | Requires university systems and sensitive credentials | Later integration only with authorization |
| Full degree audit or graduation guarantee | Program rules and records are complex | Program-specific verified extension |
| Universities other than Cornell / unpublished or inaccessible offering data | The requested scope is Cornell’s data-accessible published roster | Future verified adapters |
| Live seat guarantees / waitlist prediction | Inventory changes and requires validated source | Future status checking |
| Unrestricted Rate My Professors / Reddit scraping | Terms, access, reliability, and privacy concerns | Only approved API/licensed or curated evidence |
| Grade predictions and guaranteed easy classes | Misleading and weak evidence | Relative workload indicators with uncertainty |
| Voice, mobile native app, and cloud deployment | Not required for meaningful MVP | Future UX iteration |

## 8. Data and Evidence Policy

Use the [Class Roster](https://classes.cornell.edu/) for section times, credits, instructors, descriptions and enrollment notes. The [Cornell catalog](https://catalog.cornell.edu/programs/) and official program pages inform credit lookup. A degree total is distinct from a semester target. The live adapter does not collect community reviews. Any supplied evidence in a fixture must remain attributable and clearly distinguishable from official facts. No instructor rating, workload or grade is inferred from a research area.

## 9. Success Metrics and Acceptance Targets

| Metric | Proposed verification method | Target |
| --- | --- | --- |
| Hard-constraint validity | Property and fixture tests over active plans and edits | Every active plan satisfies the supplied bounds, including topic searches. An incomplete draft cannot be activated directly. |
| Optimizer correctness | Compare solver with exhaustive enumeration on small instances | Match optimum for small seeded cases under the documented objective |
| Preference extraction quality | Labeled requests with explicit expected fields | Correct schema and user-confirmed constraints; numerical dataset/accuracy targets remain proposals for review |
| Manual course swaps | Fixture with a compatible replacement, an overlap, and a conflict with a pinned course | Only confirmed feasible swaps change the timetable |
| Conversational revisions | Follow-up scenarios with expected changes | Apply the requested update and preserve all unaffected hard constraints |
| Provenance | Audit displayed official course facts | All externally-derived facts carry a source or explicit unavailable flag |
| Demonstrability | README setup and a connected Cornell walkthrough, plus repeatable tests | Generate, inspect and change a timetable on a laptop |

## 10. Example User Journey

1. A student selects Spring 2027 and ECE and requests 12–15 credits with a mandatory free Friday.
2. The connected assistant proposes the credit bounds and Friday restriction. The student checks them and adds a preferred course-number range.
3. The student checks the selected subjects and confirms the request with **Generate timetable**.
4. The solver checks combinations in the selected roster. If a requested topic yields only three credits against a minimum of 12, the student sees a nine-credit gap and can inspect any verified completion before confirming it.
5. The active week shows meeting times and total credits. The student opens a course to inspect its description, enrollment notes and sources.
6. The student drags an alternative onto the timetable or clicks the replacement action. The app previews the affected courses, meetings, and credits, then applies a valid change only after confirmation.
7. The student uses **Back to planning** to request a change, checks the revised profile and generates a new recommendation. Unaffected hard constraints remain in force.

## 11. Risks and Mitigations

| Risk | Consequence | Mitigation |
| --- | --- | --- |
| Cornell API changes or outage | Missing course data | Use dated local data when available and disclose gaps. Keep fixtures separate from live planning. |
| Incomplete section component representation | False feasibility | Model mandatory components; fail conservatively if meeting data incomplete |
| Sparse ratings | Misleading recommendations | Label missing evidence and keep unsupported ratings out of scoring. |
| Incorrect model output | Wrong planning conditions | Validate the response schema, ask the student to review the fields and check each plan locally. |
| Combinatorial explosion | Slow optimization | Bounded candidate pool and per-request solver timeout, return feasible incumbent when available |
| Student misunderstands recommendations | Enrollment/degree mistakes | Clear disclaimer, links to source, no enrollment or degree guarantees |
| API costs or access | Interrupted chat | Allow manual editing with an available roster. Use synthetic scenarios for tests. |

## 12. Decision history

The [original answers](../aidlc-docs/inception/requirements/requirement-verification-questions.md) record Inception choices. The [current requirements](../aidlc-docs/inception/requirements/requirements.md) and [stories](../aidlc-docs/inception/user-stories/stories.md) track the revised scope. The [Build and Test summary](../aidlc-docs/construction/build-and-test/build-and-test-summary.md) separates measured outcomes from targets.
