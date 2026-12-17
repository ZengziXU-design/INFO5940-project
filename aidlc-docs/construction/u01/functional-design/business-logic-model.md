# U01 · Business logic model

[Functional Design plan and decisions](../../plans/u01-functional-design-plan.md) · [Business rules](business-rules.md) · [Entities](domain-entities.md) · [Interface](frontend-components.md)

## From a conversation to the first timetable

1. Start a local session in English with a published Cornell term, the course provider selected, and no preset subjects or credits. Students may switch to their own OpenAI credential. Keep manual planning available on provider failure. Synthetic data and a local parser are developer test inputs only.
2. The student describes the term, credit target, fixed or excluded courses, availability, interests and preferences. The model may request relevant catalog facts and propose typed fields. Validate its proposed values and course identifiers before showing them. A phrase such as “I want Fridays free” calls for a question about whether Friday classes are prohibited or merely undesirable. Ask only for missing or ambiguous decisions. Show the interpreted profile for the student's confirmation before searching.
3. Students type completed course IDs into the editor. A completed course is distinct from an explicit exclusion. Preserve Cornell enrollment conditions in details for registration review. Enforce separate structured restrictions when present. There is no student transcript upload or preference save control. The local API retains opt-in soft preference storage.
4. Use a snapshot for the confirmed term and normalize each eligible course into its supported combinations of required sections. Check the section association and all their meetings, including discussions and labs. Keep unresolved data visible in details. Apply the confirmed Q1 rule for TBA and asynchronous meetings and the Q2 credit selection before admitting a package to the search.
5. Select at most one complete package per course. Enforce both supplied credit bounds before ranking, including in a direction search. Confirm an initial feasible timetable only after independent validation. When a proven minimum shortfall has a nonempty verified draft, keep it inactive. Retain its exact sections in any completion proposal and recheck both bounds at confirmation. Explain incomplete searches without claiming a proven ceiling.
6. Derive the weekly blocks, untimed row, credit total, individual alternative cards and their conflict cues from that committed selection. Clicking a course from either entry point retrieves the same course and evidence. Explanations receive only validated facts, actual constraint outcomes and cited evidence. Model output cannot enable a failed edit or supply an absent score.

## Ranking and explanation

Use the six editable defaults from Inception: interest 25%, career or research relevance 20%, timetable convenience 20%, workload fit 15%, difficulty fit 10% and teaching evidence 10%. Reject negative, nonfinite or all-zero input. Let the student correct it or explicitly restore defaults. Normalize positive weight over the dimensions with relevant evidence. Show which dimensions contributed.

The planner combines direction evidence with soft scoring as follows.

- Use transparent matches between confirmed topics/goals and supported subject or course-description tags for interest and relevance. Display the matching terms. Score timetable convenience from the proportion of timed meetings that satisfy the student's stated *soft* availability; apply mandatory unavailability in feasibility. No expressed target means that dimension is unavailable.
- Where a scale or range has documented support, map observed fit to the common range from zero to one. Use the student's stated target for difficulty and outside-class hours. A course-specific teaching assessment requires attributed, permitted evidence. A professor's research biography has no teaching-quality value. For a whole-plan workload comparison, sum comparable estimates and show their coverage; suppress the plan-level workload score if an included course lacks an estimate.
- For each scored object, divide the weighted sum of available dimension fits by the sum of their positive weights. At plan level, summarize evidenced course fits per dimension before combining the weights, and compute schedule-wide time and workload fit on the combined plan. Preserve a coverage count and reasons for omitted fields. An object with no usable weighted evidence has no score. Do not describe it as a poor match.
- Rank verified plans by coverage of requested directions, strength of matches, campus and level preferences, supported soft scores and evidence coverage. Use a stable ordered tuple of course and package IDs to break remaining ties. If there is no defensible score for any feasible plan, return a verified starting plan using stable order and explain that preference ranking was unavailable. Rank each additional course separately and report compatibility against the active plan. The alternatives need not fit alongside one another.

## Changes after the first result

| Event | Preconditions and transition |
| --- | --- |
| Inspect a card or meeting | Resolve its term and course ID; update the detail selection. Keep the active revision and any pending change. |
| Preview an addition or swap | Resolve exactly one incoming package against the current revision. First check a direct addition, then present valid package or single elective removal choices as applicable. Multiple possible removals require a student selection, and an edit that needs two removals is blocked. Include exact delta, meetings, credits and conflict reasons. Do not mutate the active schedule. |
| Cancel | Clear only the matching pending ID. Preserve the profile, pins, schedule and total. |
| Confirm | Retrieve the stored proposal. Check expected revision, current snapshot and pending ID, and revalidate the entire proposed timetable. Commit the new selection and revision together, retire the proposal and refresh alternatives. A stale or repeated confirmation cannot apply an edit twice. |
| Change a soft preference | Present the updated preference and compute a suggestion against the edited timetable. Keep that timetable active until a verified suggestion is accepted; dismissing it preserves the student's edits. |
| Change a hard constraint | Show the specific field and ask for explicit confirmation. Until confirmation the previous profile applies. After confirmation, revalidate the active timetable. If invalid, show it only as a previous plan and explain the next available action. |

## Worked acceptance trace

For the synthetic DEMO test term, accept a 12–15 credit range, a hard Friday exclusion and a pin on DEMO 101. The fixture yields DEMO 101, 210 and 240 at four credits each. DEMO 315 overlaps both Tuesday and Thursday meetings of 210. An add would reach 16 credits and overlap; a preview replacing **one course**, 210, removes its **two meetings**, adds the two meetings of 315 and keeps the total at 12. Cancel must preserve 210. Confirm must preserve the 101 pin and Friday exclusion. Replaying that confirmation cannot change the plan again.

On the edited timetable, “keep the required class but reduce workload” must preserve the hard profile and keep the edited plan active until a new offer is accepted. Where the fixture has no workload evidence, disclose that gap and avoid promising fewer hours. Adding a hard Monday exclusion would clash with the sole Monday section of pinned 101 in this fixture. Explain that exact reason and present the student's choices.

## Partial property-based testing scope

The [domain entities](domain-entities.md) and [business rules](business-rules.md) define the inputs for later Hypothesis tests. Pure interval overlap must be symmetric; adjacent intervals must be compatible. Exact credit addition and valid package serialization must round-trip without rounding loss. Weight normalization must preserve relative positive weights, and unsupported dimensions must not influence the supported score. Use domain-shaped generators and shrinking for overlapping periods, compatible sections, partial evidence, variable credits and explicitly asynchronous components. Compare small complete searches with exhaustive enumeration. Use ordinary session-level integration tests for cancel, stale or repeated confirmation and provider failure. This stage specifies properties; test execution belongs to Construction code and Build and Test.
