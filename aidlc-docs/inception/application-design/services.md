# CourseCompass Application Services

[Design overview](application-design.md) · [Components](components.md) · [Method contracts](component-methods.md)

The Planning Service exposes these operations through the local API. It reads the current revision, performs provider or solver work against an immutable view, then applies changes through the Session Store only if the view is still current. The UI renders the returned view.

## Intake and confirmation

1. Open one published Cornell term with no preset subjects or credits. Require one to four subjects and at least one credit bound before confirming a live profile. Soft preference save and restore are explicit API operations only.
2. Pass a bounded, minimized message and context to Conversation. Use its typed draft to show the term, credit bounds, pinned and excluded courses, unavailable blocks, interests, workload preferences, and any clarifying questions.
3. Let the student review manually entered course IDs and explicit exclusions separately. No PDF upload is offered. Published Cornell prerequisites remain advisory. Explicit ineligibility, incompatible campus-only restrictions and required course-number bounds still apply.
4. Show sourced program credit guidance separately from the student's credit target. Record the confirmed profile before starting planning. An ambiguous model suggestion cannot modify a confirmed field. In particular, a soft preference cannot unlock a required course or relax a time block.

## Initial recommendation

1. Load and normalize data for the selected term. Build verified section packages from compatible required components. Retain snapshot identity and evidence availability.
2. Search within all supplied inclusive credit bounds, even for direction topics. Check the chosen combination independently. Apply required course-number bounds to every course. Preferred ranges and preferred campus affect ranking. If a bounded search returns a verified incumbent, disclose the search limit.
3. If a verified result is available, commit one starting timetable, calculate its total credits and individual alternative cards, and generate explanations from validated facts. Use evidence only where available. Build a local timetable summary from selected sections and their topic evidence. Identify gaps and relevant alternatives without inventing a match.
4. When topic matches fall below the minimum, show a verified subset as an inactive draft where available. Keep all other constraints, including the maximum. Search for compatible additions in the selected subjects while preserving those sections. Require a current, explicit confirmation and full validation before activating a completion. A draft alone cannot be confirmed.
5. If planning fails, preserve distinctions among confirmed infeasibility within the supported data, a required course needing clarification, incomplete catalog data, and timeout without a verified result. Explain checked constraints or limitations and offer user-controlled changes. The empty result view can still show eligible individual course details when reliable data exists.

## Manual course edit

1. Use the same endpoint for dragging or clicking an individual alternative. Resolve the course and package in the active term snapshot. The student may choose another supported section package if one is available.
2. Evaluate one incoming course and at most one outgoing course. For compatible additions, show the proposed meeting blocks and credit total. For conflicts, show the affected courses and whether a compatible section or valid one-for-one replacement is available. Where several removals are required, mark the edit blocked and explain the conflicts. Block a preview that removes a pinned course or violates either credit bound, even when the incoming course matches a topic.
3. Record the proposal by preview ID, base session revision and snapshot ID. Conflict cards use subdued styling plus text, and remain selectable for inspection. The preview describes the exact change, applicable constraints, affected sections and resulting credits.
4. Canceling only clears the matching preview. Confirming uses the stored payload, rechecks it against the current profile and snapshot, and applies the edit under a revision and preview guard. A stale or invalid preview leaves the active timetable unchanged. After a successful commit, return the new timetable, credits, and refreshed alternatives. A retry of a consumed preview must not reapply the edit.

## Conversational revision

1. Interpret the follow-up against the confirmed profile. Show a draft patch and ask about ambiguous or hard-constraint changes before applying the profile update.
2. For a soft preference change, keep the valid hand-edited timetable active while searching under the revised profile. If a different verified result is found, show the proposed changes and allow the student to accept or dismiss them. Accepting uses the same revision-checked confirmation path as a manual edit.
3. If a confirmed hard-constraint change invalidates the previous timetable, clearly distinguish it as a previous plan and show an updated result or explanation. Display a timetable as active only after validation against the latest constraints.
4. Any active timetable, confirmed profile, or catalog snapshot change advances the planning revision and invalidates prior previews. A successful term or subject change clears schedules and requires a new confirmation. Late results cannot replace a newer plan or proposal. A newer pending proposal for the same revision supersedes an older one through its preview ID.

## Course details and fallback

Both course entry points resolve the same selected-term course ID and details. Show official facts, recommendation reasons, permitted candidate-specific reviews and separate workload or difficulty estimates with source and coverage. Instructor research is context. If evidence cannot support a claim, show the official facts, mark the gap, and explain the basis of any remaining comparison.

Hosted inference interprets preference changes and selects evidence indices for course details. Validate the indices before formatting the explanation locally. A failed provider request reports the problem. Students can retry, switch provider or edit manually. A failed roster request can use a dated cache for the same scope. Synthetic data and mock inference are separate developer tests, never a silent replacement for the student’s live roster or model.

## Construction verification targets

| Flow | Observable target |
| --- | --- |
| Recommendation | One prefilled timetable and individual cards. All displayed meetings reflect verified section packages. |
| Manual edits | Add and swap previews agree across drag and click. Cancel, a stale confirmation and a blocked pin leave the timetable intact. An accepted valid edit refreshes the alternatives. |
| Chat revision | A soft update leaves active choices in place while the new proposal waits. A confirmed hard change cannot leave an invalid timetable active. |
| Source degradation | The system distinguishes unavailable reviews, limited roster coverage, search timeout and proven infeasibility. Demo provenance is visible. |
| Local privacy | Mock provider inputs and captured logs exclude raw transcript content and personal files. Only explicitly saved soft preferences survive the planning session. |
