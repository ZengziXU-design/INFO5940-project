# AI-DLC State Tracking

## Project Information
- Project: CourseCompass, INFO 5940 Team 15
- Project Type: Greenfield
- Start Date: 2026-11-19T19:02:28Z
- Current Stage: CONSTRUCTION — U01 credit-bound correction in progress during code review.
- AI-DLC version: 1.0.1
- Base commit after requested pull: ba84f141a04f46003ff1725993ce8e9f71b1dcf5
- Milestone: 2026-11-24; complete Units Generation and stop before Construction

## Workspace State
- Existing application code: Yes. The local CourseCompass API and web UI are implemented under `src/coursecompass/`.
- Build system: Python 3.12 and uv; the dependency lock, double-click Mac launcher and tests are present.
- Structure: Product sources, fixtures, tests and launcher at repository root; AI-DLC records under aidlc-docs/.
- Reverse Engineering Needed: No (greenfield).
- Workspace Root: /Users/gangmingzhang/Library/Mobile Documents/com~apple~CloudDocs/Documents/INFO-5940/INFO5940-project
- Existing workflow at start: No aidlc-docs directory or state file.
- Team NetIDs: gz285, jg2582, sc3559, zx377 (from current README).

## Stage Progress
- [x] Workspace Detection — completed; no approval gate required.
- [x] Reverse Engineering — skipped with reason: no existing application code.
- [x] Requirements Analysis — team confirmed the inputs and approved the requirements at 2026-11-20T05:29:59Z.
- [x] User Stories — stories and personas approved at 2026-11-20T06:23:43Z.
- [x] Workflow Planning — revised execution plan and timetable interaction amendment approved at 2026-11-20T06:48:14Z.
- [x] Application Design — design presented and continuation authorized by the team representative at 2026-11-20T06:57:43Z.
- [x] Units Generation — team approval confirmed by the team representative for revision 6676822. Confirmation recorded at 2026-11-24T01:18:04Z.
- [ ] Construction — started for the final project. U01 Functional Design is approved.
- [ ] Operations — not required; not started.

## Requirements Analysis Progress
- [x] Read installed common rules and the Workspace Detection/Requirements Analysis stage rules.
- [x] Read all extension opt-in files, without loading full extension rule files.
- [x] Analyze request: new project; multiple components; complex scope; comprehensive requirements depth.
- [x] Assess current README/input documents against the latest user-reported discussion and course guideline.
- [x] Update input drafts to reflect requested coverage, clickable course sidebar, completed-course input and explicit unresolved choices.
- [x] Create requirement-verification-questions.md with 10 questions.
- [x] Receive and validate Q1–Q10. Record the interpretation of Q6 and its source-access evidence.
- [x] Synchronize README, Vision and Technical Environment with the answers and the selected PBT mode.
- [x] Obtain team review and agreement on the revised input baseline.
- [x] Generate requirements.md for review from the answered questions and current input documents.
- [x] Present requirements.md and the revised input documents for review.
- [x] Record explicit approval of Requirements Analysis after team review.

## User Stories Progress
- [x] Determine that the User Stories stage is required.
- [x] Prepare plans/user-stories-assessment.md and plans/story-generation-plan.md with two focused questions.
- [x] Collect and validate both team answers (Q1=A, Q2=A).
- [x] Obtain explicit approval of the story generation plan.
- [x] Generate stories.md and personas.md.
- [x] Obtain team approval of the generated stories and personas.

## Workflow Planning Progress
- [x] Reload the approved requirements, answers, stories and personas.
- [x] Assess scope, impacts, risks, depth and stage selection.
- [x] Prepare and validate the execution plan and workflow visualization.
- [x] Record the requested shift to one prefilled timetable and individual alternatives, and revise the affected Inception artifacts.
- [x] Obtain explicit approval of the revised execution plan and the affected artifact revisions.

## Application Design Progress
- [x] Reload the approved execution plan, requirements, stories, personas and technical environment.
- [x] Prepare the Application Design plan and three focused questions.
- [x] Collect and validate the team answers.
- [x] Generate and present the Application Design artifacts.
- [x] Record the team representative's instruction to continue from the presented Application Design.

## Units Generation Progress
- [x] Record direct authorization to generate the remaining deliverables and the absence of a separate plan review.
- [x] Decompose the approved design and record the planning decisions in plans/unit-of-work-plan.md.
- [x] Generate unit definitions, dependencies and story mapping.
- [x] Verify coverage of all 13 stories, 10 functional requirements and 6 nonfunctional requirements.
- [x] Record team review and final approval of the generated units.

## U01 Construction progress

- [x] Resume from the approved Units Generation baseline at `d9b19f0`.
- [x] Prepare the [Functional Design plan](construction/plans/u01-functional-design-plan.md) and linked classroom walkthrough.
- [x] Record Q1=A and Q2=A and prepare the four [Functional Design artifacts](construction/u01/functional-design).
- [x] Team approved the four U01 Functional Design artifacts at `bc18187`.
- [x] NFR Requirements and stack approved at `bbda2c8` (budget B).
- [x] NFR Design approved at `7a3b89e`. Separate Infrastructure Design skipped for local-only hosting.
- [x] Code Generation plan approved at `cc41a44`; generated and exercised the local application. See the [code summary](construction/u01/code/code-summary.md).
- [x] Team reviewed the e8de901 baseline, reported teammate runs including a fresh README install, and approved the [revision plan](construction/plans/u01-code-generation-plan.md#dec-16-revision-during-u01-review) at 1b0a31d.
- [ ] Team to read and run the generated application and record its Code Generation decision.
- [ ] Build and Test. Record the integrated results and clean-checkout reproduction.

## Extension Configuration
| Extension | Enabled | Decided At |
| --- | --- | --- |
| Security Baseline | No | Requirements Analysis, Q8 B |
| Resiliency Baseline | No | Requirements Analysis, Q9 B |
| Property-Based Testing | Yes, Partial | Requirements Analysis, Q10 B |

The full PBT extension rule was read for Partial mode. PBT-02, PBT-03, PBT-07, PBT-08 and PBT-09 apply at the relevant stages, with remaining rules advisory. The Security and Resiliency extension rules are skipped. The project retains its documented basic security and error handling.

## Code Location Rules
- Application code belongs at repository root during Construction, never inside aidlc-docs/.
- Generated workflow artifacts belong in aidlc-docs/.
- Team-authored inputs remain in docs/.

## Current Status and Resume

The shortfall follow-up shows verified draft sections and an explicit completion proposal. The build and test record includes both the synthetic credit-gap scenario and a live Cornell GPT-4o History browser check.

The timetable summary follow-up is implemented and verified. The [build and test record](construction/build-and-test/build-and-test-summary.md) includes live Cornell GPT-4o cases in four subject areas, the shortfall case, and browser verification. The [construction plan](construction/plans/timetable-summary-plan.md) records the completed follow-up steps. The team-wide review status above applies to the broader U01 baseline.

The direction-first recommendation update is implemented in the source checkout. Published enrollment conditions from Cornell are advisory during planning and remain visible in course details. The [change plan](construction/plans/direction-first-recommendations-plan.md) records the test and live ECE checks. The existing Windows release predates these updates.

Inception, Functional Design, NFR Requirements, NFR Design and the U01 Code Generation plan have team approval. The revised runnable build opens Cornell’s newest published term in English by default, offers English, Simplified Chinese and Spanish and selects the course-provided GPT-4o on new plans. The planner records self-reported major and degree level, supports official program credit lookup and lets students return to their conversation from the timetable. It collects subjects alongside credit and time requirements. New plans open with empty subject and credit fields. Each teammate can configure their own Cornell connection or enter a personal OpenAI key for their browser session. An end-to-end test on the student's Mac used the course-issued credential via a private Codespace to interpret a Chinese request, generate a 12-credit timetable and confirm a course replacement. The Cornell classroom walkthrough and verification results are documented in the README and code summary. Resume with the team's review of the generated code after running the [classroom scenario](../README.md). Then proceed to formal Build and Test. Record actual approvals and keep Operations outside the course boundary.
