# U01 code generation plan

**Review before generation.** Build the single local application on the current shared branch. Refer to the [functional design](../u01/functional-design/business-logic-model.md), [runtime patterns](../u01/nfr-design/nfr-design-patterns.md) and [13-story map](../../inception/application-design/unit-of-work-story-map.md). Generate application code at the repository root. Internal review packages below belong to one workflow and one release.

1. [x] **Runtime and shared contracts.** Create `pyproject.toml`, `uv.lock`, `src/coursecompass/__init__.py` and `src/coursecompass/domain/__init__.py`. Define term/snapshot identity, exact course credits, meeting patterns, profile drafts, sessions, checked schedules and edit results. Use the agreed Python 3.12 stack. Covers all modules.
2. [x] **Catalog, source evidence and local storage.** Create `fixtures/demo-term.json`, `src/coursecompass/data/catalog.py` and `src/coursecompass/data/store.py`. Normalize selected-term Cornell roster data, including complete section packages, explicit asynchronous and unknown times, supported credits and provenance. Provide dated local snapshots, explicit synthetic demo mode and SQLite opt-in soft preferences. Verify with `tests/test_catalog.py`. Covers US-04, US-06, US-09, US-13.
3. [x] **Intake, explanation and completed courses.** Create `src/coursecompass/agent/intake.py` and `tests/test_intake.py`. Implement a labeled deterministic demo and configured hosted model path with validated structured fields, clarification, relevant catalog context and safe grounded explanations. Parse local text PDFs to proposed IDs; confirm them manually before use. Support preference clarification, validation and revision. Covers US-01–03, US-05–06, US-10, US-13.
4. [x] **Scoring, search and independent validation.** Create `src/coursecompass/scoring/ranking.py`, `src/coursecompass/optimizer/engine.py` and `tests/test_engine.py`. Implement evidence-aware weights, bounded CP-SAT search, deterministic independent constraint checks, outcomes and individual add/swap previews. Use tiny exhaustive cases and Hypothesis properties for overlap, credits and representation. Covers US-05, US-07–08, US-11–12.
5. [x] **Local orchestration and sessions.** Create `src/coursecompass/api/main.py` and `tests/test_api.py`. Implement the twelve approved API routes, session isolation, active revision, server-held previews, atomic guarded commits, source/error handling and actual interaction tests. Covers US-01, US-04, US-06–13.
6. [x] **Local web interface.** Create `src/coursecompass/ui/app.py`, `src/coursecompass/ui/board.py` and `tests/test_ui.py`. Implement conversation, reviewable profile, one prefilled weekly grid, individual alternative cards, course details, asynchronous row, explicit credits, click/drag-to-preview and accessible confirm/cancel controls. Use native Streamlit and a scoped offline HTML component. Covers US-01–13 at the interface.
7. [x] **Startup and classroom verification.** Add `Start-CourseCompass.command` and `scripts/run_local.py`. Update `README.md` for install, startup, model configuration/permission, offline versus live coverage, demo steps and tests. Exercise the actual app on loopback with an independent browser or browser harness and time five warm demo previews and recommendations. Note any external credentials or manual actions outstanding.
8. [ ] **Team code review.** The implementation and verification summary are available. Final team review after running the code is pending. Original handoff scope: Write `aidlc-docs/construction/u01/code/code-summary.md`. Update this plan, `aidlc-docs/aidlc-state.md` and `aidlc-docs/audit.md` with what ran. Give the team the local URL and reviewed revision. After the team reads and runs the code, record its second Code Generation approval and proceed to formal Build and Test.

Steps 2–4 and interface rendering can be drafted against Step 1's shared contracts. Integrate through Step 5 and test the complete user path before presenting the code. SQLite holds cached records and explicitly saved soft preferences. Sessions, private documents and keys have no repository persistence. A real paid inference check still needs a key, owner and budget. The first running demonstration uses synthetic data and an explicitly labeled local model fallback.

### Requested revision during code review

Revise the source entry and contrast in `src/coursecompass/ui/app.py`, the weekly view in `src/coursecompass/ui/board.py`, the Streamlit theme in `.streamlit/config.toml` and the alternative classifications in `src/coursecompass/optimizer/engine.py`. Keep click and drag on the same validated preview. Update the engine and UI regression tests. Identify the release in the launcher and API so an open local timetable can survive the upgrade. Verify one complete flow against published Cornell data in a browser and update the README with that example.

### Course gateway connection requested during code review

Add an explicit Cornell model choice alongside local rules and direct OpenAI. Use the course notebook's HTTPS gateway and model. Keep the course credential on the student's computer, scoped to the Cornell client. Test the SDK request and validated result using a synthetic credential, then check a real intake turn when the student's course credential is available.

### Connection and interface language revision during code review

Check the selected Cornell connection on entry, display the active provider, and allow students to reconnect or switch an existing plan to Cornell. Use English by default and add Chinese, Japanese, Korean, Hindi and Spanish catalogs to the planner and interactive timetable. Preserve the active plan when switching languages and keep official course material attributed in its source language. Verify live intake and a timetable adjustment on the prepared Mac.

### Subject selection and conversation readability

Replace comma-delimited subject entry with a searchable, term-specific Cornell directory. Keep the active plan separate from picker changes and remember the applied public scope on refresh. Display the active conversation model once, with exceptional turn-level labels for fallback or a different provider. Verify both controls in the browser.

### Team access and student-facing defaults

Open the student planner on the published Cornell roster with course-provided GPT-4o selected. Explain course access beside the model control, including the student’s own course key or private Codespace. Offer an optional password field for a personal OpenAI key scoped to the running browser session. Keep provider switches separate from term and subject changes. Retain the synthetic term and local parser for developer regression tests. Check first use with and without a course connection, key removal and isolation between sessions.

### Automatic roster selection and requirement entry

Load published semesters in the term picker and apply roster changes to the current session. Preserve the conversation and requirement edits, invalidate timetable results when the new scope loads, and retain the active plan on failure. Keep credit bounds empty until supplied and show them alongside other entered requirements. Retain manual completed-course entry and remove the PDF and saved-preferences controls from the student page.

### Subject requirements and planner layout

- [x] Open a live planning session with empty subjects and credits, support chat and manual subject selection, and retain explicit term and subject bookmarks.
- [x] Review the conversation, requirements and weekly timetable layouts at desktop and mobile widths, then exercise selection and clearing against the running app.

### Academic background, catalog questions and return navigation

- [x] Capture explicit major and degree in chat and the editor; use the degree level in course selection and explain the limits of number-based ranking.
- [x] Answer credit questions using attributable Cornell sources, including ambiguities, historical coverage and unavailable evidence. Keep the student's credit target and subject choices explicit.
- [x] Verify English entry and navigation between intake, an existing timetable and regeneration on the prepared Mac.

### Explain an unavailable timetable

- [x] Reproduce the Spring 2027 ECE request, verify any reported credit ceiling against all other confirmed constraints, and distinguish uncertainty from a proven result.
- [x] Show eligibility evidence and preserve the student's credit target and blocked time while they decide what to change.

## Dec 16 revision during U01 review

The initial eight steps above describe the original build. Later approved changes supersede the original UI scope. The [current rules](../u01/functional-design/business-rules.md) govern this correction to US-07, US-08, US-11 and US-12. Preserve existing interfaces and the recorded approvals.

1. [x] Reproduce the defect on e8de901. A 3-credit ceiling admitted ECE 4740 at 4 credits with a chip design request. Review the corresponding predicate in both the solver and validator.
2. [x] Add regressions in `tests/test_engine.py` and `tests/test_api.py`. Check a maximum alone, exact and fractional bounds, combinations, edits, changed preferences and confirmation of draft completions. Replace the outdated expectation permitting an over-limit topic match. Preserve the Hypothesis round trip.
3. [x] Regenerate affected logic in `src/coursecompass/optimizer/engine.py`. Use both bounds for all active plans. Relax only the minimum in the diagnostic search. Exclude oversized packages from eligibility suggestions. Remove ranking and edit exceptions for exceeding the maximum.
4. [x] Update `src/coursecompass/ui/app.py` and `src/coursecompass/ui/locales/{es,zh}.json` where applicable. Replace the obsolete override message with an actionable no-fit explanation. Keep the existing results, swap and shortfall flows.
5. [x] Run the affected and full suites, verify both the ECE case and normal recommendations, and check the local launch path. Use the seeded command in the test instructions. Bump the service and launcher project version together in `src/coursecompass/api/main.py`, `pyproject.toml` and `uv.lock` to 0.10.2 so the launcher does not reuse a running 0.10.1 instance. Update the U01 code summary, README, design and traceability documents. Reconcile requirements, stories and team inputs with the delivered scope.
6. [ ] Present the reviewed revision for the team's second Code Generation decision (original step 8). Then run formal Build and Test, report real results and request approval to stop at Construction.
