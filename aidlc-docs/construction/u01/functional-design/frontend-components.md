# U01 frontend components

This design covers the local Streamlit interface in M5 and its interactions with M2 and M4. The student confirms a profile, receives one verified timetable, then inspects and edits individual courses. The classroom example uses fictional DEMO courses.

## Session view and navigation

### Real-roster first use and legibility

The student can start with a published Cornell term directly on the main page. For this classroom build use Spring 2027 (SP27), INFO by default, with the term, subject and source visible and editable. Preserve the synthetic scenario as an explicit option. A failed official request offers a retry or explicit source switch. The roster and conversation provider are independent choices, and the source stays visible after generation.

Use a compact heading, legible chat and form surfaces, and a visible path from conversation to confirmed profile to timetable. Text, placeholders, input values, conflict messages, credits and the confirm/cancel actions must have readable foreground and background pairs under light and dark system appearance. Keep the week and selected course in reach with a large real roster. Surface valid additions and one-for-one swaps, group or label unavailable options and make multiple possible outgoing courses an explicit selection. A preview and its confirmation retain the same revision guards as before.

Exercise a real published section in a browser, compare the original and proposed credit total, cancel and then confirm a manual replacement. Check source links, the free-day rule and selected-course meeting blocks. Preserve the offline regression separately.

The planning service owns the confirmed profile, active schedule, revision, catalog snapshot, alternatives, pending edit, outcomes and provenance. The screen keeps the selected course, unsent message, unconfirmed form values and focus target locally. A rerender restores the latest service view. Opening a detail panel, choosing a card, or dropping a card cannot commit a timetable change.

| Surface | Input and local state | Student action and visible result |
| --- | --- | --- |
| Conversation and profile | Draft prompt, missing or ambiguous fields, confirmed values, selected term and six soft weights | Enter a request. The agent asks about ambiguous language such as “Fridays free.” Review and correct the draft; confirm which time restrictions are hard before generating a schedule. |
| Course history | Locally extracted identifiers or manual text, student edits and confirmation | Review or remove imported identifiers. A scanned or unreadable file opens manual entry. Only confirmed identifiers are passed to the planning API. A completed course and a confirmed exclusion have distinct controls. |
| Weekly timetable | Active schedule, term, credits, verified meeting intervals, pins and any explicitly asynchronous items | Open course details from any meeting block. Labeled blocks show every required meeting and indicate dates for partial-term components. Put asynchronous courses in an untimed row and include their selected credits once. |
| Timetable summary | Current course matches, manual choices, uncovered interests and up to three ranked alternatives | Render directly below the weekly grid. Previewing or canceling a change leaves the summary based on the active timetable. A confirmed change refreshes it with existing roster and solver evidence. |
| Shortfall draft | Verified sections under the minimum, the credit gap and any completion proposal | Show a read-only draft grid, additions with matched topics or a credit-only explanation, and a separate completion preview. Explicit confirmation activates a verified completion. |
| Individual alternatives | Ranked cards, available section packages, evidence coverage and named conflicts relative to the active timetable | Select a card to inspect. Use its separate preview action, or drag it to the timetable, to try an addition or one-for-one replacement. The published meeting times determine placement. Muted conflicting cards remain keyboard- and pointer-selectable. |
| Course detail | Selected course ID resolved against the current session and term | Show course number, name, description, section meetings, credits and instructor if known. Display recommendation reasons with relevant evidence. Mark reviews, teaching, difficulty and estimated hours separately with source, attribution, date if available and missing evidence. |
| Change preview | Server preview ID, base revision, incoming and outgoing packages, verified time and credit changes, blocking reasons | Show before/after totals and all affected meetings. A current valid preview offers Confirm and Cancel. A blocked preview explains the exact reason and offers a way back to the active week. |
| Status and recovery | Catalog source, model mode, search outcome, coverage and errors | Label live, cached or synthetic course data and actual model or mock independently. Explain whether the next action is to clarify a requirement, change a constraint, retry a limited search or recover the data source. |

Conversation precedes the planning workspace. On a laptop the workspace places individual alternatives beside the weekly timetable, with a course-detail panel accessible from either. On a narrow window the same areas can stack. Tab navigation reaches every course and action. Text accompanying color names conflicts and pinned courses. Return focus to the triggering card or block after a preview closes. Present credit and time changes in text as well as on the grid.

## Forms and schedule edits

- The confirmation view groups one term, credit bounds, pins, exclusions and blocked periods separately from ranked preferences. Distinguish outside-class study hours from class meeting time. Highlight contradictions and missing critical inputs beside the affected field. Weights are finite and nonnegative. If all six are zero, offer to restore defaults or enter a positive value. Restoring saved soft preferences opens a draft; saving requires an explicit action.
- Display the full published credit range for a variable-credit package. Prompt for a permitted value before including it in a recommendation or edit. Show the chosen value on the card and preview, including both resulting credit bounds checks. A package with unresolved required meeting times can still be inspected. Label it “Time to be announced; schedule cannot be verified.” Only explicit evidence of asynchronous delivery permits the untimed treatment in Q1.
- Both edit gestures submit the same incoming course, chosen package and credits, optional outgoing course and expected revision. A clearly labeled preview shows a single addition or a single replacement. If a candidate overlaps multiple courses, names a pinned outgoing course, or fails a credit bound, show the blockers and disable confirmation. Offer another available section or a return to the timetable where appropriate.
- After confirmation, render the service's updated schedule and refreshed alternatives. A canceled edit leaves the prior courses, credits and meeting blocks intact. For a stale or consumed preview, show the latest session view and invite a new preview. On a lost confirmation response, refresh the session before offering any retry.
- A soft-preference chat change stages a fresh suggestion and preserves the student's hand-edited active plan pending acceptance. A hard-constraint patch needs explicit confirmation and revalidation. If that invalidates the old plan, label it as the previous plan and explain the new outcome. Only a validated compatible timetable can be shown as active.
- Distinguish a missing prerequisite answer, an unavailable pin, incomplete source data, a search limit and proven infeasibility. A verified plan found within a limited search carries that qualification. For missing reviews, keep official details and identify the missing evidence for each affected criterion.

## Local API operations

All routes use the approved `/api/v1` prefix. Each mutation of an existing session carries its session context and expected revision.

| UI event | Operation |
| --- | --- |
| Open or refresh the session, list published terms | `POST /sessions`, `GET /sessions/{session_id}`, `GET /terms` |
| Send a message and confirm the edited profile | `POST /preferences/parse`, `POST /preferences/confirm` |
| Restore or save personal soft preferences | `POST /preferences/restore`, `POST /preferences/save` |
| Generate or revise a timetable | `POST /schedules/recommend` |
| Inspect from either course surface | `GET /courses/{course_id}` with session context |
| Drag or click to preview an addition or swap | `POST /schedules/edits/preview` |
| Confirm or cancel the current proposal | `POST /schedules/changes/{preview_id}/confirm` or `POST /schedules/changes/{preview_id}/cancel` |

Before hosted inference the interface identifies the provider and what planning information will be sent. Uploaded PDFs and raw extracted text remain within the local import step. An explicit offline mode should identify which roster and model sources were used.

## Classroom acceptance sequence

1. In the synthetic term, request 12–15 credits, pin DEMO 101, and ask for Fridays free. Answer the hard-versus-soft clarification, inspect the profile and confirm.
2. Verify the prefilled 12-credit week contains DEMO 101, 210 and 240, shows every meeting and leaves Friday empty. Select DEMO 101 from the timetable and DEMO 315 from the alternatives to check that each opens its own details.
3. Open the conflicting DEMO 315 preview by click. It should name outgoing DEMO 210 and show Tuesday and Thursday 11:00–11:50 with 12 credits before and after. Cancel and verify that 210 is still active.
4. Drag the same alternative into the timetable. Confirm that the preview matches the click path, then accept. Verify that 315 occupies both former 210 blocks, 101 remains pinned and the cards reflect the new plan.
5. Request less outside-class work. Inspect the proposed change while the edited week remains visible. In separate cases, try a swap that removes the pin and a stale confirmation; both should leave the current schedule intact.
