# U01 business rules

The validator applies these rules to the initial recommendation, every manual edit and each timetable proposed through chat. All three use the same confirmed profile and immutable catalog snapshot. The independently computed result controls whether the session can activate a proposed timetable.

## Admission to a verified plan

| Check | Decision | Example or recovery |
| --- | --- | --- |
| Term and identity | Every selection belongs to the requested term and snapshot. Include a course once, using one complete package. Resolve duplicate cross-listings only when the catalog supplies a shared offering identity. | A spring record can provide labeled historical context for a fall course. It cannot supply a missing fall meeting. |
| Sections | Each package contains a supported combination of all required components from a compatible enrollment group. Keep every meeting of each selected component. A missing or ambiguous association yields incomplete data. | A lecture requiring a discussion occupies both sets of meetings. Two sections from unrelated groups cannot make a package. |
| Time, including Q1=A | Compare scheduled occurrences in local roster time. A verified fully asynchronous course with no scheduled meetings occupies the untimed row and counts toward credits. A TBA time, unexplained blank or partial meeting record leaves the affected package inspectable and unresolved. | A timed lecture with a required TBA lab cannot enter a verified plan. Another complete package for the same course can still qualify. |
| Overlap | Two occurrences conflict on a shared actual meeting date when each starts before the other ends. Include required components within a package, other courses and confirmed unavailable blocks. Recurring events must share at least one applicable weekday within their intersecting date ranges. Use the term range for recurring patterns where the source defines that default. | 09:00–09:50 followed by 09:50–10:40 is valid. Two Monday classes in disjoint half-term date ranges can coexist. A hard Friday-off block covers the whole Friday. |
| Credit selection, Q2=A | Use a fixed published value directly. With a published range, require the student's choice to satisfy the published range and any allowed increment or set. If available information cannot establish whether the chosen value is permitted, request clarification. Count one exact decimal value per course, including an asynchronous course. Check each supplied student bound inclusively, including a maximum supplied alone. A topic match, preferred campus or pin never overrides a bound. | In a 12-credit plan, swapping a 4-credit course for a 1–4 credit course chosen at 3 gives 11 credits. A 12-credit minimum blocks confirmation. Never select 4 silently. |
| Pins, exclusions and eligibility | Every required course must appear. Excluded courses and known ineligible offerings are ineligible for selection. A completed course alone does not establish a repeat prohibition. Published Cornell prerequisites, corequisites and permission notes are registration advisories. Ask for clarification for unresolved structured non-advisory eligibility flags. For an unresolved elective, keep its details available and continue searching other verified offerings. | If the required course is absent from a complete catalog scope or has no eligible compatible section, name the course and cause. If the data source failed, report missing data. |
| Evidence and workload | Interpret weekly workload as outside-class time. Retain official facts, student-confirmed program constraints, permitted commentary and estimates with their sources. Label missing teaching, workload or difficulty evidence. Instructor research can support interest fit. | Missing instructor reviews leaves teaching quality unknown. A course with documented meeting times can still be timetable-eligible. |

## Ranking and edits

1. Apply hard constraints before ranking. Normalize the six nonnegative preference weights. An all-zero profile needs an explicit correction or restoration of defaults. For the eligible candidates, renormalize over positive-weight criteria with usable evidence. Display the evidence used and its coverage. When no criterion supports a score, show factual comparisons with an unavailable score. Use stable course and package identities to break equivalent ties.
2. Show one independently verified starting timetable and individually ranked alternatives. A recommendation card is inspectable even when it conflicts. Identify the course and affected meetings on that card. Recompute compatibility whenever the active timetable changes.
3. A click or drag proposes one incoming course and at most one outgoing course. The preview names the incoming and outgoing packages, affected meetings and resulting credit total. If an elective collides with two active courses, a one-course swap cannot repair both. Offer a verified combination of sections if one exists, otherwise list the blockers. A pin can change only through explicit profile confirmation.
4. An accepted preview belongs to one session, base revision and catalog snapshot. At commit, check current pending identity, repeat the full hard-constraint validation and atomically update the timetable once. Cancellation, duplicate or stale confirmation, an invalid credit value and a rejected pin replacement leave active course choices and credits intact. A later edit requires a fresh preview.
5. A soft-preference change stages a fresh recommendation while keeping an edited plan active until accepted. A proposed hard change stays in draft until confirmed. After confirmation, revalidate the active timetable against the changed profile. A timetable that fails can be shown as the previous plan but loses its active, verified status.

## Credit shortfalls and topic matches

The solver and independent validator must both reject an over-limit selection. With a maximum of 3, ECE 4740 at 4 credits cannot be activated or suggested for eligibility confirmation to resolve the gap. A student can explicitly revise the target or choose a different scope. A 4-credit maximum permits that same section if other constraints pass. A lower maximum invalidates an existing over-limit schedule when the new profile is confirmed.

After a proven shortfall, drop only the minimum to determine the largest verified draft. Respect the maximum, pins, exclusions, credit choices, required level and time blocks. A draft cannot become active directly. A separate, revalidated completion can add out-of-topic courses, must retain the draft sections and meet both bounds, and requires explicit confirmation. Never infer a proven ceiling from a truncated search.

## Diagnostic evidence

| Outcome | Evidence required | What the student sees |
| --- | --- | --- |
| Verified timetable | A complete incumbent passes independent checks. | One timetable, credit total, meeting blocks and evidence coverage. Disclose a search limit or incomplete catalog scope when it affects the optimality claim. |
| Required course needs action | A pin cannot be placed with current eligibility, credit choice, sections or confirmed constraints. | Name the pin and distinguish missing information from a known conflict. Offer a user-controlled change. |
| Incomplete data | Unknown meetings, ambiguous associations, unavailable term data or unresolved values could change the result. | Identify the missing fields, available alternatives or fallback source. |
| Search limit reached | The bounded search stops without a proof. | Show the limit. A verified incumbent may be shown with that limitation. |
| Proven infeasible | Complete relevant data and completed search support the claim, or a direct contradiction in confirmed hard constraints independently proves it. | Identify the checked scope and a concrete cause where known. Never generalize an exhausted or pruned candidate search to an entire published term. |

These rules cover FR-01 through FR-10. NFR-01 and NFR-03 govern the feasibility and evidence claims. NFR-02 governs the inputs described in [Domain entities](domain-entities.md).
