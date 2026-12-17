# CourseCompass 0.10.2 — Build and Test

**Team decision.** The team approved this report at `804acdf` and stopped after Construction. See the [approval record](../../audit.md#final-construction-decision).

**Result on December 16, 2026.** The approved application built and all 352 tests passed. The only unit is U01. The [application revision](https://github.com/ZengziXU-design/INFO5940-project/commit/b70da79) and the fresh public checkout at `05b0422` have identical application code, scripts, fixtures, tests and locked dependencies. The latter also contains the team's code approval. The [workflow state](../../aidlc-state.md) records the separate decision on this report.

## Reproduction and checks

| Check | Observed result |
| --- | --- |
| [Build](build-instructions.md) | Cloned public main with no Git credentials. A new virtual environment on Apple Silicon macOS 26.7.3 installed 61 packages from the local uv cache using the lock. Python 3.12.16, uv 0.13.17, Ruff 0.17.6. |
| Startup | New processes on loopback 19146 and 19147. API schema reported 0.10.2, UI returned HTTP 200 and Streamlit health returned `ok` after 3.08 seconds. Both test services then shut down normally. |
| [Full suite](unit-test-instructions.md) | Ruff passed. 352 passed in 5.14 s with Hypothesis seed 20261207. The separate coverage run also passed all 352 tests. Statement coverage was 90% (3,924 statements, 376 missed), including 93% in the optimizer. Two import-time warnings concerned deprecated bitwise inversion of a Boolean. No test failed. |
| [Integration subset](integration-test-instructions.md) | 52 tests passed across the session API, Streamlit, provider selection, personal key and Codespace helper. These are included in the 352 tests. External responses in automated tests are controlled. |
| [Search bounds](performance-test-instructions.md) | 5 budget and shortfall tests passed. The verified maximum is withheld for truncated or inconclusive searches. |
| Local integration pipeline | `make ci` ran the locked sync, Ruff and all 352 tests with the same seed. A hosted Actions workflow could not be installed with the repository permissions available. The results reported here are local. |

## Defect and resolution

The earlier solver and validator accepted a 4-credit topic match with a ceiling of 3. Three of the first four focused checks failed before the repair. The [revised rules](../u01/functional-design/business-rules.md#credit-shortfalls-and-topic-matches) make both limits mandatory. Tests now also cover maximum-only requests, fractional sums, oversized candidates, pins, stale approvals and a reduced maximum after a confirmed completion. No known failing test remains.

## Published roster checks on the clean checkout

The test client used Cornell's cached Spring 2027 roster retrieved on December 16 Eastern time, with manual preferences and mock inference. These runs incurred no new model calls. Search is bounded and covers the selected subjects only.

| Scenario | Observation |
| --- | --- |
| ECE, 62 courses, chip design | An exact 3-credit request left ECE 6550 as an inactive 2-credit draft. A 3–4 range admitted ECE 4740 at 4 credits. The independent validator rejected those 4 credits under the original 3-credit limit. |
| INFO, 72 courses, 12–15 credits, Friday blocked | A 12-credit week included INFO 3561. Canceling preserved the week. Confirming the next preview replaced INFO 3561 with INFO 6120 at 12 total credits. |
| ECE, undergraduate, 12–15 credits, Friday blocked | A 12-credit week included ECE 2400. Canceling preserved the week. Confirming the next preview replaced ECE 2400 with ECE 3140 at 12 total credits. |

## Local performance

After one warm-up on the four-course fixture, the five loopback HTTP measurements below included request and response handling. Each preview replaced DEMO 210 with DEMO 315 and preserved the pinned DEMO 101. The last column gives the [team targets](../u01/nfr-requirements/nfr-requirements.md).

| Operation | Five measurements (ms) | Slowest (ms) | Target (ms) |
| --- | --- | --- | --- |
| Recommendation | 1.86, 1.76, 1.58, 1.96, 1.49 | 1.96 | 8,000 |
| Edit preview | 1.24, 1.01, 1.24, 1.25, 1.03 | 1.25 | 2,000 |

The larger INFO and ECE cached-roster recommendations took 3.007 s and 3.008 s through the in-process API client, respectively. These timings exclude browser rendering and external service latency. Neither timing series establishes a guarantee for the hosted model.

## Scope and evidence

The team representative confirmed the other three members had run the product, with at least one fresh laptop setup from the README. The team subsequently approved the revised code after review and execution. This is separate from the clean-checkout reproduction above. Cornell retains registration authority. The verification covers planning feasibility within the available data.

The following earlier evidence documents live model use. The December 16 regression run exercised local changes without reusing anyone's API key.

## Earlier hosted-model verification, December 7

Verified on December 7, 2026 using the Spring 2027 Cornell roster, Cornell GPT-4o and the local app. The course key was supplied only to the temporary verification process.

| Scenario | Observed result | Evidence and limits |
| --- | --- | --- |
| ECE and CS | 15 credits from CS 5420, ECE 4070, ECE 4740 and ECE 4745 | Computer architecture, semiconductor physics, VLSI and ASIC design. RTL remained uncovered. Introductory AI was optional and appeared among the alternatives. |
| History | 8 credits from HIST 1740 and HIST 1920 | Both imperial and modern China had direct title evidence. No extra courses were highlighted in that case. |
| Management | 8.5 credits from MGMT 5080, NBA 5010, NBA 5070 and NBA 6515 | Operations, strategic operations and tax strategy had direct or descriptive evidence. Entrepreneurship had secondary strategy evidence. The strategy elective NBA 5790 was highlighted with an unverified meeting time. |
| Finance | 8.5 credits from AEM 3060, AEM 3520, AEM 4570 and NBA 5360 | Direct corporate finance, securities markets and investment banking. Financial statement analysis had supporting business-valuation evidence. Valuation of Capital Investment and Investments appeared as alternatives. |
| History shortfall | No active timetable for a 30-credit minimum. The verified matching maximum was 4 credits. | HIST 4076 and HIST 6076 had unverified required meeting times in the data available to the planner. |
| Windows Edge | Live Cornell chat, timetable and positioned summary rendered. | An edit preview preserved the original summary. A confirmed edit refreshed its course choices and marked the manual addition. |

All 347 tests passed with Hypothesis seed 20261207. Ruff and the Git whitespace check passed. Property coverage exercised the hard minimum and the summary JSON round trip. The results cover the recorded scenarios and published evidence in their rosters. CourseCompass leaves official enrollment checks with the student.

## Shortfall draft follow-up

The 9-credit regression produced a 12-credit proposal that kept all three draft sections and excluded an overlapping alternative. The draft stayed inactive before confirmation. Stale and repeated confirmations were rejected. Removing the only compatible addition preserved the draft and left the confirmation unavailable.

Using the live Spring 2027 History roster and Cornell GPT-4o, the request for 8–10 credits in modern China and US-China relations produced a 4-credit draft with HIST 1920. Adding HIST 1740 reached 8 credits and preserved HIST 1920. Windows Edge rendered both preview grids, then displayed the active timetable and its summary after confirmation. The fixed-seed test suite passed all 348 tests. Ruff and the Git whitespace check passed.
