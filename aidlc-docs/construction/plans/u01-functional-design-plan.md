# U01 Functional Design plan

**Status:** Q1 and Q2 answered by the team representative. The four Functional Design artifacts are ready for team review. Inception baseline `d9b19f0`.
**Unit:** [Local CourseCompass application](../../inception/application-design/unit-of-work.md) · [Story map](../../inception/application-design/unit-of-work-story-map.md) · [Execution plan](../../inception/plans/execution-plan.md)

For the December 3 class, open the [illustrated walkthrough](coursecompass-classroom-walkthrough.pdf) in a PDF viewer. Its links move between drawings of the proposed interface. Course codes beginning with DEMO, meeting times and chat responses are illustrative. Live catalog, model, scheduling and test results will come from the application during Code Generation and Build and Test.

## Walk through a semester together

| Action | What the student should see | What to check in class |
| --- | --- | --- |
| Ask for 12–15 credits and a free Friday. Pin DEMO 101. | The agent asks whether Friday is mandatory or preferred. The student marks it mandatory and confirms the interpreted profile. | Can the student see which requirements the planner must preserve? |
| Generate the first plan. | An initial 12-credit timetable with DEMO 101, 210 and 240, four credits each. A panel beside the timetable lists individual alternatives, and a separate details panel opens from either area. | Both weekly meetings of each course appear. Friday is empty. The three-course plan already fills the week view when it opens. |
| Inspect DEMO 315, then try a swap. | This individual alternative overlaps DEMO 210 on Tuesday and Thursday, 11:00–11:50. Its muted card names the conflict and still opens. The preview identifies both courses and shows 12 credits before and after. | Opening details leaves the timetable alone. Dragging a card and using the click action should give the same preview in the built product. |
| Cancel, then repeat and confirm. | Cancel returns to DEMO 210 in the original plan. Confirm replaces its two meetings with DEMO 315, keeps the pin on DEMO 101 and refreshes the alternatives. | Can another person tell which timetable is active before and after confirmation? |
| Ask to reduce workload after editing. | Carry forward the active, edited timetable. Stage a proposed change for acceptance. Show the evidence available for estimated *outside-class* hours. | Missing teaching, difficulty or workload evidence should be visible in the details panel. |
| Try a blocked case. | Explain the specific constraint that prevents keeping a required course. Return control to the student before changing the profile. | Can the student identify which requirement to reconsider? Can the student leave the previous plan intact? |

## Two decisions for the team

On December 2, the team representative selected A for both decisions and adopted the proposed rationale. The choices affect the catalog, solver and timetable together.

### Q1 · Sections with unknown or asynchronous meeting times

A) Keep a package with any required time marked TBA inspectable as unresolved. Admit a package explicitly identified as fully asynchronous with no scheduled meetings if its other requirements pass. Show it in a separate untimed row with its credits. A blank meeting field alone does not establish asynchronous delivery.

B) Keep both TBA and fully asynchronous packages inspectable only. Verify timetables using packages with published, scheduled meetings for every required component.

X) Other (describe how the timetable and student-visible message should work).

[Answer]: A — A TBA meeting cannot be verified against the other courses. Explicit asynchronous delivery can carry credits without reserving a clock time.

### Q2 · Courses with a published credit range

A) Show the published range and ask the student to select a permitted credit value before using that course in a verified plan or swap. Carry the selected value into the preview and recheck both credit limits.

B) Keep variable-credit courses visible in course details. Include only fixed-credit courses in the initial release's verified plans and swaps.

X) Other (describe when a credit value becomes definite and how the bounds should be checked).

[Answer]: A — A student's chosen, permitted credit value makes both the initial credit check and a swap's before-and-after total reproducible.

## Functional design work for this unit

- [x] Read the approved unit, dependencies, requirements and story-to-module mapping. Trace the confirmed profile, one timetable, individual alternatives and edit preview across the five modules.
- [x] Prepare the illustrated classroom scenario and identify the unresolved schedule rules above.
- [x] Record the team's two answers and resolve any conflicting interpretations.
- [x] Write [business-logic-model.md](../u01/functional-design/business-logic-model.md) for confirmed intake, catalog normalization, evidence-aware ranking, deterministic validation and the preview/confirm lifecycle. Cover a preference-only change after a manual edit.
- [x] Write [business-rules.md](../u01/functional-design/business-rules.md) for selected-term isolation, eligibility, compatible required components, credit range, pins, incomplete data, evidence gaps and every validation outcome. Include a failed multi-course replacement and a stale confirmation.
- [x] Write [domain-entities.md](../u01/functional-design/domain-entities.md) for course and section-package identities, time intervals, credit choices, profile, evidence, active revision and pending edits. Identify serialization round trips and invariants for pure scheduling logic under Partial property-based testing.
- [x] Write [frontend-components.md](../u01/functional-design/frontend-components.md) for conversation, profile confirmation, timetable, individual alternatives, details and change preview. Specify the matching drag and click actions, disabled confirmation reasons and the representation of undetermined times.
- [x] Team approved the four documents at revision `bc18187`. Record the actual gate decision in [audit](../../audit.md) and [state](../../aidlc-state.md). Then continue with U01 NFR Requirements.

## One real catalog record to inspect

A read-only check on December 2 returned a successful response from Cornell's [term list](https://classes.cornell.edu/api/2.0/config/rosters.json) and [Fall 2024 INFO course data](https://classes.cornell.edu/api/2.0/search/classes.json?roster=FA24&subject=INFO). In the first enrollment group for INFO 1300, *Introductory Design and Programming for the Web*, both credit bounds were 4.0 and the available components included LEC and DIS. Meeting records carried a day pattern, start and end dates, and start and end times. This is an example for the catalog reviewer to check against the [historical listing](https://classes.cornell.edu/browse/roster/FA24/class/INFO/1300). A planner must resolve compatible section pairings before displaying a complete course. The illustrated walkthrough uses its own fictional term and data.

## Proposed review leads for four people

| Lead | Review focus | Evidence to bring back from the first running build |
| --- | --- | --- |
| Catalog and evidence (M1) | Section pairings, actual meeting data, official and missing review evidence | Trace one course from the selected term to every block shown on the timetable. |
| Conversation and profile (M2) | Ambiguity, confirmation, course history and provider privacy | Show how a real LLM interprets a request and which fields the student confirms. Verify raw transcript content stays local. |
| Schedule and feasibility (M3) | Hard constraints, ranking and credit calculations | Reproduce a feasible plan, a protected pin and a proven no-solution case. |
| Planning service and interface (M4 + M5) | The boundary between preview and active timetable | Run the cancel, confirm and stale-preview paths. Have another teammate try the click and drag interactions unaided. |

Select names in class. Keep one driver per session. Everyone reviews gate decisions and runs the product on their own laptop. Before recording, have one teammate independently follow the README in a clean checkout, then rehearse the real LLM interaction and the schedule change on the laptop that will be recorded.
