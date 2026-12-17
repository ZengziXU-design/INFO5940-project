# U01 implementation and validation history

[Run the app](../../../../README.md) · [Numbered code plan](../../plans/u01-code-generation-plan.md) · [U01 functional model](../functional-design/business-logic-model.md)

One laptop runs the Streamlit timetable, FastAPI service, independent validation and OR-Tools search. The student confirms the extracted profile, sees one feasible schedule and individual alternatives, opens source information, and previews a one-course edit. A preview records its session revision and snapshot. Confirm revalidates and applies it once. A stale, canceled or invalid change leaves the active schedule intact. A newly confirmed hard exclusion can move an incompatible existing schedule to the previous-plan view.

| Module | Implementation | Review focus |
| --- | --- | --- |
| M1 | [Cornell roster and fixture](../../../../src/coursecompass/data/catalog.py), [local cache and preferences](../../../../src/coursecompass/data/store.py) | Term scope, dated live/cached data, compatible section groups, TBA and explicitly asynchronous delivery. |
| M2 | [Conversation, hosted adapter and isolated PDF helper](../../../../src/coursecompass/agent/intake.py) | English/Chinese classroom flow, validated patches, privacy and labeled fallback. |
| M3 | [Search and independent validation](../../../../src/coursecompass/optimizer/engine.py), [preference scoring](../../../../src/coursecompass/scoring/ranking.py) | Actual meeting dates, exact selected credits, preserved pins, solver limits and attributed evidence. |
| M4 | [Local session service](../../../../src/coursecompass/api/main.py) | Confirmed versus proposed state, per-session guards, duplicate or stale confirmations. |
| M5 | [Web UI](../../../../src/coursecompass/ui/app.py), [timetable and drag/click component](../../../../src/coursecompass/ui/board.py) | Review both input gestures, selectable conflict cards, confirmed edits, course provenance and manual correction. |

### Executed during Code Generation on December 2

- On the driver's Mac, the locked Python 3.12 environment passed **35 tests** and Ruff reported no issues. Tests cover modules, routes, properties and a Streamlit session.
- The Chrome test sent a Chinese request for 12–15 credits, keeping DEMO 101 and leaving Fridays free. It answered the clarification and generated a 12-credit schedule. It opened DEMO 315 details, previewed the edit by click, canceled and verified both original 210 meetings, then dragged 315 onto the week and confirmed. Both 315 meetings appeared, both 210 meetings disappeared, and both pinned 101 meetings remained.
- Actual localhost HTTP timings, one warm-up then five four-course runs, in milliseconds: recommendation 1.08, 1.18, 1.27, 1.13, 1.01; preview 0.78, 0.80, 0.78, 0.73, 0.73. These measure the local API on the synthetic term and exclude browser rendering, Cornell requests and model latency.
- The running API retrieved 51 published semesters from Cornell. The historical FA24 INFO request returned 68 course records; INFO 1300 contained 15 lecture/discussion packages. The source was labeled Cornell and partial subject scope. This check used the mock conversational mode.
- The first browser run exposed a repeated clarification after selecting the hard Friday option. The parser now retains a resolved weekday across clauses, and a regression test covers the exact classroom reply. The real browser walkthrough passed after the fix.

A fresh GitHub checkout of product revision `7fc0539` on the same Mac created its own virtual environment from the lockfile and cached wheels. All 35 tests passed (two dependency deprecation warnings on first import). The clean checkout also started both services on temporary ports, served the healthy UI and opened a planning session containing all four synthetic courses. At this checkpoint, independent laptop verification was pending. See the December 16 report below.

### What the team still needs to verify

The hosted model adapter has structured-output, privacy and fallback tests with test doubles. A live paid request requires team-approved access and budget; it was not run during this build. Have a second teammate reproduce installation on their own laptop, run the live interaction before recording, and review the generated code. Source caps and incomplete records limit live search coverage and are surfaced in the application. Formal Build and Test and its stage approval follow the team's code review.

### Real-roster and readability revision

The student's December 2 browser screenshot showed light text on a light chat surface and inconsistent dark form controls. The revised entry point loads Cornell SP27 INFO, keeps source and term visible on the main page and uses consistent text and control contrast. Individual alternatives expose immediate additions, one-course swaps, a choice of outgoing course, or an inspectable blocker. Search, scrollable results and collapsible secondary section details keep the week visible.

The updated checkout passed all 39 automated tests and Ruff. The local app loaded 72 Cornell INFO offerings for Spring 2027. A real Chrome session entered a Chinese 12–15-credit request, clarified Friday as mandatory and obtained 12 credits. It canceled one proposed swap and then confirmed INFO 3561 → INFO 6120. Both Monday/Wednesday time blocks changed together, with the original credit total and empty Friday preserved. The desktop test used native drag and drop under a dark system appearance. The narrow 390-pixel test used the click equivalent under a light system appearance. Measured foreground-to-background contrast for the student and assistant messages was 12.89:1 and 14.26:1. Cornell data came from the official roster or its dated cache; conversation used the labeled local interpreter.

### Cornell course gateway

The gateway uses the INFO 5940 notebook's GPT-4o model for intake and evidence selection after the student selects the Cornell mode. The local setup imports an individual course key outside the repository. The SDK validates model responses against the same schemas as the direct OpenAI integration. If a provider call fails, the conversation identifies the local fallback.

All 48 automated tests passed, including course mode selection, private credential setup, provider isolation, request shape and response validation on a simulated HTTP transport. Ruff passed. The Mac reached Cornell's model directory, which returned HTTP 401 to an anonymous request. A successful generation with a course-issued credential remains to be demonstrated.

### Private Codespace connection

Version 0.3.1 supports a course-issued key already configured for the student's Codespace. The Mac keeps the Codespace name in local application settings. The GitHub CLI forwards a private loopback port. The remote helper uses the injected credential for Cornell's GPT-4o, and the Mac checks the structured reply and validates each schedule edit locally.

On December 2, 2026, the Mac's running API used 72 Cornell SP27 INFO offerings from the dated roster cache. With Cornell mode selected, a Chinese request for 12–15 credits and a mandatory free Friday produced the correct credit range and an all-day Friday block. The initial timetable included INFO 1340, 2770, 3200 and 3561. The test previewed and confirmed INFO 3561 → INFO 6120. Both schedules had 12 credits and no Friday meetings. GitHub reported the inference port as private. All 60 automated tests and Ruff passed. This test covered the live Cornell intake and local schedule-edit APIs. Team code review and formal Build and Test are pending.

### Multilingual planner and Cornell connection

The Mac's previous start screen selected local rules even while its authenticated private Cornell connection was healthy. Release 0.4.0 chooses Cornell on a fresh session when the local connection check succeeds. Students can see the active provider, retry a private forward and switch an existing plan to Cornell. The health check does not send a planning message. Assistant turns display the provider used. The default interface is English, with Chinese, Japanese, Korean, Hindi and Spanish available throughout the preference editor, timetable, course pane and swap controls. Course descriptions, user-authored chat and cited evidence retain their source text.

In a new browser session on the prepared Mac, English appeared by default and an English request received a response labeled Cornell AI Gateway · openai.gpt-4o. The app generated a 12-credit SP27 INFO timetable with no Friday classes. The browser previewed and confirmed INFO 3561 → INFO 6120, then switched to Chinese and retained both INFO 6120 meetings. In a separate live Spanish intake, the resulting schedule and confirmed swap also preserved the credit range and the free Friday. Automated tests cover connection recovery, all six locales, stable placeholders and session preservation. The team code-review approval remains pending.

### Subject selection and chat provenance

Version 0.4.1 uses Cornell's subject directory for the selected term, with a per-term cache for outages. Source settings support searching by name or code and selecting up to four removable tags. Draft changes leave the active conversation and timetable intact. Applying the scope writes only the public term and subject codes to the URL. The chat heading displays the selected provider and model once. Replies identify a local fallback or a different provider when applicable.

A browser check on the prepared Mac found CS by searching for Computer Science, selected it alongside INFO, and applied the new SP27 scope. The app loaded 170 offerings and restored the two subject codes after refreshing the bookmarked URL. A live Cornell chat response displayed the reply text separately from the model label. Automated checks cover stale and unavailable directories, term switching, label localization, and historical or fallback messages.

### Team access and student-facing defaults

The student planner opens on Cornell’s published roster with course-provided GPT-4o selected. Course lookup and local schedule validation work independently of the AI connection. A teammate running the planner on another laptop can use their own course-issued key or the key in their own private Codespace. For a shared-laptop demo the host’s connection serves the planner on that laptop.

The optional OpenAI mode accepts the student’s own key for GPT-4.1 mini in a masked field. Its lifetime is the current browser session, with an explicit removal control. Model selection applies to the current plan. A new term or subject scope starts a new plan. The synthetic roster and deterministic parser remain available to the automated regression suite.

For 0.5.0, all 110 regression tests passed on the prepared Mac, including isolated personal-key requests for chat and course details, error handling and manual course replacement. An interactive browser check loaded 170 SP27 INFO and CS offerings, showed the default Cornell model, and exposed the masked OpenAI field only when selected. After the course Codespace woke, the team’s existing helper and private port forward were restarted. In a separate browser session, the course-provided GPT-4o interpreted a Chinese request for 9–12 credits and the draft displayed that range. Personal OpenAI requests used a test transport for this release check.

### Published term selection and credit entry

Version 0.6.0 reads the Cornell term directory when the planner opens and displays published terms newest first. Term and department changes update the current session automatically. The conversation and editable requirements survive the change. A successful roster change clears the previous timetable so the student can confirm the new one. A failed change leaves the current roster and timetable available. Live planning starts with empty credit fields and accepts a minimum, a maximum, or both. Completed courses can still be entered in the editor. Transcript uploads and saved preference files have been removed from the student interface.

On the prepared Mac, a new Chinese-language browser session opened on Spring 2027 with 72 INFO offerings and empty credit fields. After entering a minimum of 9 credits, switching to Spring 2024 loaded 73 INFO offerings and updated the official roster link. Adding CS showed 161 offerings. Both changes preserved the minimum of 9 without an apply action. All 138 automated tests passed.

### Student-selected subjects and planner layout

Version 0.7.0 opens with a published term, an empty subject selection and empty credit bounds. A student can talk to the assistant before choosing a subject. Explicit subject requests and the searchable control in the requirements panel update the same search scope. Existing links with subject codes retain those selections. Clearing the final subject removes the roster and timetable, keeps the conversation and credit and time requirements, and releases the subject filter from the URL. Generating a new timetable requires a selected subject and a credit bound.

On the prepared Mac, a Chinese-language browser session opened with empty subjects. A live request through course-provided GPT-4o for INFO courses, 12–15 credits and Friday free loaded 72 Spring 2027 INFO offerings and filled the requirements panel. Generating a schedule and confirming a swap replaced INFO 3561 with INFO 6120 at its published Monday/Wednesday meetings. Removing INFO from the requirements panel cleared the timetable and kept the Friday block and credit range. In a 390-pixel viewport, the conversation preceded the requirements and the page fit the viewport without horizontal scrolling. The weekly view highlights the active course in both the grid and course legend.

The suite passed all 166 tests. The integration tests include empty and bookmarked plans, scope and credit changes in the same turn, deliberately clearing subjects, conflicts after concurrent edits, and preserving manually entered requirements on failure. A regression from the live check prevents a model from treating a department filter as a new ranking interest while retaining interests the student expressed separately.

### Academic background and program requirements

Version 0.8.0 records a student's stated major, degree level, program, college and campus in the review panel. Students can correct these fields and choose which roster subjects to search. The planner uses degree level to rank otherwise eligible courses. Program credit questions can use the public Cornell directory and catalog independently of model access. Responses identify the program, source and evidence available, distinguish semester requirements from degree totals, and request clarification when a college, campus or degree would change the answer.

On the prepared Mac, the English entry point opened with empty requirements. With 12 credits, Friday free and the same Spring 2027 CS and INFO roster, an undergraduate profile produced a timetable including CS 2770 and INFO 3200. After returning to the conversation and changing the degree to the Ithaca Computer Science M.Eng., the replacement preview included CS 6806 and INFO 5730. Confirming the preview updated the timetable. Asking for the program's credit requirements left the personal 12-credit target intact. All 248 automated tests and Ruff checks passed.

### Credit shortfalls and enrollment restrictions

Version 0.8.1 explains a proven credit shortfall in the selected roster. It calculates the largest verified total below the student's minimum while keeping their other requirements. A search that hits its time or package limit cannot establish a maximum. The review panel shows published enrollment conditions for relevant courses or individual section combinations. An explicit confirmation applies to the selected course or combination. The solver checks documented campus conflicts again when recommending or swapping courses. A new term requires fresh section confirmations.

For the reported Spring 2027 ECE plan, Monday unavailable and a 17–20 credit target, the corrected catalog yields a maximum of 9 credits with currently verified eligibility. One such week includes ECE 1410, ECE 4590 and ECE 6960. The importer now captures the Cornell Tech restriction on ECE 5765. The review list recognizes a chip design interest stated in Chinese and prioritizes VLSI and ASIC offerings with individually compatible meeting times. In a separate trial with SYSEN added, the planner returned a validated 19-credit Monday-free schedule. The stored student scope and credit target change only through the student's own choices.

### Student-facing planner and timetable

Version 0.9.0 places the subject selector and editable credit bounds together, uses one model label per conversation and moves swap approval into a dialog. The planner and timetable share Radix light colors, 12, 16 and 24 px type, and 0.5 px borders. The browser checks covered desktop and 390 px layouts. Source links, eligibility checks and keyboard-accessible alternatives to dragging remain available.

In the English Spring 2027 INFO planner, course-provided GPT-4o interpreted a 12–15 credit target and Friday off. The app generated four courses totaling 12 credits. INFO 6120 initially showed a prerequisite or repeat-eligibility condition. After entering an eligibility confirmation in the test profile, the dialog proposed replacing INFO 3561. Escape kept both original meetings. Confirming the next preview placed INFO 6120 on Monday and Wednesday at 10:10–11:25, with Friday still free and the total still 12 credits.

### Semester cover and timetable hierarchy

Version 0.9.1 uses a Cornell archival campus image on the planning screen. The timetable has a compact term strip, a wider time grid and room-dependent course titles. The desktop and 390 px views were checked with the Spring 2027 INFO roster. Course-provided GPT-4o parsed a 12–15 credit request with Friday free. The four-course result totaled 12 credits. After confirming eligibility in the test profile, a manual swap placed INFO 6120 on Monday and Wednesday in place of INFO 3561. The source and image credit are in the README.

### Course-number preferences

Version 0.10.0 lets students set inclusive course-number bounds in chat or in the preferences panel. Either bound can be left open. A preferred range influences recommendations. A required range also applies during manual swaps.

In a Chinese-language browser session using the Spring 2027 ECE roster and Cornell GPT-4o, a request for 3–4 credits and only courses numbered 5000 or higher produced ECE 5880 and ECE 6960 for a total of 4 credits. After returning to preferences and entering 1000–4998 manually, the planner generated ECE 1410 for 3 credits. Returning to the preferences panel retained the custom upper bound. All 332 automated tests and Ruff checks passed.

### English defaults and language resources

Version 0.10.1 uses English source strings for the interface, planning diagnostics, and Cornell key setup. The language selector loads translations for Simplified Chinese and Spanish. Language-specific input patterns remain available for interpreting student messages. Cornell roster text keeps its published wording. The classroom walkthrough uses English captions on all ten pages.

### December 7 — topic coverage and completion

Revisions `961836f` and `e8de901` added a local summary, a minimum-credit check, inactive shortfall drafts and a separate completion preview. The [prior test record](../../build-and-test/build-and-test-summary.md) covers hosted Cornell GPT-4o requests and the Windows browser walkthrough. Cornell enrollment notes remain advisory. A student can enter completed IDs manually. The web app no longer imports PDFs or saves preferences.

### December 16 — CourseCompass 0.10.2

- **Defect.** A strong topic match could exceed the maximum. Three of the first four focused checks failed on the earlier engine. One API request for exactly five credits activated two three-credit courses.
- **Search and edits.** [engine.py](../../../../src/coursecompass/optimizer/engine.py) enforces an inclusive upper bound before ranking and during the diagnostic solve. A separate check recomputes the sum from the submitted picks. Edits use the same limits. Lowering a limit moves an incompatible active plan into history. Only the minimum may be relaxed for an inactive draft.
- **Interface.** [app.py](../../../../src/coursecompass/ui/app.py) and the Spanish and Chinese catalogs replace the obsolete topic override with a no-fit message. The API, project metadata and lock report 0.10.2 so the launcher can distinguish an older session. Dependency versions did not change.
- **Regressions.** [Engine tests](../../../../tests/test_engine.py) cover exact and one-sided limits, half-credit combinations, swaps, pins and the search budget. [API tests](../../../../tests/test_api.py) exercise a 3-credit draft, a confirmed 5-credit completion and a new 2-credit ceiling. The existing stale-confirmation, minimum and summary round-trip cases remain in the suite.
- **Observed.** The local launch succeeded and all 352 tests passed with seed 20261207. Ruff passed. Using dated SP27 data and manual profiles, the ECE chip-design case at exactly 3 credits produced a 2-credit draft (ECE 6550). With 3–4 credits it selected ECE 4740 at 4. Revalidation rejected that selection at 3. INFO 6120 and ECE 3140 both passed preview, cancellation and confirmation on separate 12-credit plans. These checks did not invoke a hosted model.
- **Reproduction.** The team representative reported that all three teammates ran the prior build and at least one installed it from the README on a fresh laptop. The revised code and integrated results have their own review entries in the [audit](../../../audit.md).
