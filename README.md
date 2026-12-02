# CourseCompass — Conversational Course Planning for Cornell Students

**Course:** INFO 5940, Fall 2026  
**AI-driven development methodology:** AWS AI-DLC **v1.0.1**  
**Coding agent:** OpenAI Codex (using `AGENTS.md` and `.aidlc-rule-details/`)  
**Product LLM:** GPT-4o through the INFO 5940 Cornell AI API Gateway. Direct OpenAI `gpt-4.1-mini` is also available for a team with an approved account and budget.

## Run CourseCompass on a laptop

On the prepared Mac, double-click [Start-CourseCompass.command](Start-CourseCompass.command). Open the local URL printed in Terminal; the default is [127.0.0.1:8501](http://127.0.0.1:8501). If older CourseCompass releases are running, the launcher selects the next available pair of local ports and prints the new address. Leave that Terminal window open while planning. Control-C stops the two services it launched.

On another teammate's laptop, install Git and [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```sh
git clone --branch codex/u01-functional-design https://github.com/ZengziXU-design/INFO5940-project.git
cd INFO5940-project
uv python install 3.12
uv sync --locked
uv run --locked python scripts/run_local.py
```

The first installation and the first request for a Cornell roster need a network connection. Subsequent requests can use the labeled local roster cache. The four-course synthetic exercise is available offline. Run `uv run --locked pytest -q` and `uv run --locked ruff check src scripts tests` in the project root to check the build.

### Try a real Cornell swap

1. New tabs open in English with the Cornell Class Roster for Spring 2027 (SP27), INFO. The language menu offers English, 简体中文 (Simplified Chinese) and Español (Spanish). Changing language keeps your current plan and conversation. Cornell course titles, catalog descriptions and attributed source material keep their published wording. A ready Cornell connection is selected on a fresh start. If it is unavailable, the page identifies the local rules and provides connection status. Loading the roster does not call a model.
2. Enter “I want 12 to 15 credits. Friday must be free all day.” Check the credit range and Friday block, then click **Confirm and generate timetable**.
3. In the December 2 snapshot, the initial 12-credit week contains INFO 1340, 2770, 3200 and 3561. Find **INFO 6120 · Ubiquitous Computing** in the alternative-course search. Open the course detail to inspect its published section and Cornell source.
4. Click **Preview swap**. Read the proposed removal of **INFO 3561 · Computing Cultures** and the before/after credits. Click **Cancel change** to keep 3561. Try again by dragging 6120 onto the timetable or by clicking the preview action, then **Confirm change**. Both Monday and Wednesday 10:10–11:25 meetings switch, the total stays at 12 and Friday stays empty. If the published roster changes, select a card marked as eligible for a swap and use its actual preview.
5. Sources are independent. To run the earlier fictional classroom scenario, use **Term, course source and AI**, select **Offline classroom demo** and explicitly start the new plan. Its four courses and DEMO 210/315 swap remain available. [Design walkthrough](aidlc-docs/construction/plans/coursecompass-classroom-walkthrough.pdf) · [Validation record](aidlc-docs/construction/u01/code/code-summary.md)

### Cornell data and hosted inference

The source controls on the main page let the student choose the term, subjects, dataset and conversational mode independently before starting a new session. Open the source settings, search by an official subject name or code (for example, Computer Science or CS), and pick up to four tags. Remove a tag to change the draft. Starting the new plan applies the selected subjects and term and adds those public filters to the page URL for a later visit. Each roster request covers one term. The UI labels the scope and cache provenance. Unsupported section pairings, TBA times and unclear prerequisites stay unresolved; the student can confirm eligibility. The app does not automatically fetch community ratings. Where no permitted review, workload or difficulty evidence is available, the detail pane says so.

If your course key is already in GitHub, use the [private Codespaces connection](#use-the-course-key-already-saved-in-github-codespaces).

**Use a course-issued key on your Mac**

1. Double-click [Connect-Cornell.command](Connect-Cornell.command) and paste the key at its hidden Terminal prompt. If you downloaded a file containing only the token, run `./Connect-Cornell.command "/path/to/your-key.txt"` instead. Other systems can set the private `CORNELL_AI_API_KEY` environment variable in the launching shell.
2. Open CourseCompass. A fresh plan uses the configured Cornell provider. An existing plan can switch with **Use Cornell AI in this plan**. The conversation heading identifies the selected model. The connection check itself sends no planning message.
3. Send “我想修 12 到 15 学分，周五必须全天无课。” The conversation heading shows the model once. Successful turns return a draft or clarification, and any switch to local processing is marked on that specific reply. A local fallback is labeled. The gateway accepts planning messages and selected course evidence. Uploaded transcript PDFs are processed locally.
4. Staff distribute individual keys by Cornell Secure File Transfer. If a download has expired and you have no copy, request a replacement from course staff. The gateway address and model come from the [class development environment](https://github.com/AyhamB/INFO-5940-Codespace/blob/main/.devcontainer/devcontainer.json) and [class test notebook](https://github.com/AyhamB/INFO-5940-Codespace/blob/main/test.ipynb).

For direct OpenAI, the team must agree on the account owner and paid-call budget. Obtain a key on the [OpenAI API keys page](https://platform.openai.com/api-keys), set `OPENAI_API_KEY` privately in the launching shell, set `COURSECOMPASS_ENABLE_LIVE_MODEL=1`, and launch from that shell. Select **OpenAI 模型** in the main source controls and start a new session. The product requests structured interpretation and grounded explanations from `gpt-4.1-mini`. If the provider fails, the response identifies the local fallback. Do not put secrets or transcripts in Git.

The local API binds to 127.0.0.1:8000. Sessions live in memory and end on restart. Dated Cornell records and explicitly saved soft preferences use SQLite under `~/.coursecompass/`. Set `COURSECOMPASS_DATA_DIR` to choose another local directory.

### Use the course key already saved in GitHub Codespaces

CourseCompass runs on the Mac. A private GitHub port forward sends a planning message or selected course evidence to a helper in your authorized course Codespace. The helper calls Cornell with the course key and returns the model’s result. The timetable and transcript processing stay on your Mac.

**Prepare the Codespace once.** In the browser editor for your course fork, drag [codespace_gateway.py](scripts/codespace_gateway.py) from your Mac into the root folder in VS Code’s **Explorer**, or right-click the folder and choose **Upload**. In the Codespace terminal, run these commands from the course repository root:

```sh
mkdir -p "$HOME/.local/share/coursecompass"
mv codespace_gateway.py "$HOME/.local/share/coursecompass/gateway_request.py"
python3 "$HOME/.local/share/coursecompass/gateway_request.py" --serve
```

Leave the helper running. If port **18766** appears in VS Code’s **Ports** tab, keep its visibility **Private**.

**Prepare your Mac once.** Install [GitHub CLI](https://cli.github.com/), sign in with `gh auth login --scopes codespace`, and run `gh codespace list`. Store the name of the Codespace you just prepared:

```sh
mkdir -p "$HOME/Library/Application Support/CourseCompass"
printf '%s\n' 'your-exact-codespace-name' > "$HOME/Library/Application Support/CourseCompass/cornell-codespace"
```

**Run a session.** On the Mac, double-click [Forward-Cornell.command](Forward-Cornell.command) and leave its Terminal window open. It forwards local `127.0.0.1:18767` to port `18766` in the selected Codespace. Double-click [Start-CourseCompass.command](Start-CourseCompass.command). The app checks the selected private connection and uses Cornell for a new plan when the helper responds. If only the local forward has stopped, click **Reconnect Cornell AI** to restart it from the app. The chat heading shows `Cornell AI · GPT-4o` for this mode.

If GitHub stopped the Codespace, reopen it, run the remote `python3 "$HOME/.local/share/coursecompass/gateway_request.py" --serve` command if the helper stopped, then click **Reconnect Cornell AI** on your Mac. If GitHub deletes the Codespace, repeat the preparation for a new one. A saved Codespace takes precedence over a Mac-installed course key. Set `COURSECOMPASS_CORNELL_CODESPACE` to an empty string in the launching shell to select that local key.

## Team

**Team 15** — member names and NetIDs are listed below; Zengzi Xu’s NetID was supplied in teammate commit `ba84f14`.

| Full name | Cornell NetID |
| --- | --- |
| Gangming Zhang | gz285 |
| Junxiang Gong | jg2582 |
| Shiyu Cheng | sc3559 |
| Zengzi Xu | zx377 |

## Project Overview, Problem, and Why an LLM

**Input review status:** The team approved the original input documents and Requirements Analysis at revision e45ec09. The recommendation and timetable revision was approved with Workflow Planning at f36a8ed.

Choosing a Cornell semester schedule requires more than finding interesting classes. Students must satisfy credit and degree constraints, avoid overlapping meeting times, assess prerequisite eligibility, and consider workload, instructor experience, subject interests, and future goals. Cornell's official program pages and catalog list published degree requirements. The Class Roster provides course descriptions and term-specific offerings. Syllabi, instructor pages, and student discussions can provide additional context. Students currently need to reconcile those sources manually while making trade-offs across an *entire combination* of courses. CourseCompass is a local web application that helps Cornell students across majors and degree programs explore course options, express their preferences conversationally, and customize a feasible semester schedule. Students can consult their official program requirements and confirm which courses or constraints to include in their plan.

An LLM is useful for translating nuanced, incomplete student requests into structured constraints and preferences. For instance, “I need 12–15 credits, prefer theoretical classes, don't want more than two heavy courses, and would rather keep Fridays free” includes hard and soft requirements that cannot all be handled through keyword search. The LLM asks targeted clarifying questions, extracts preferences in a validated schema, summarizes retrieved course evidence with citations, and explains trade-offs among proposed schedules. Deterministic software—not the LLM—checks credit bounds, meeting-time conflicts, and other supported feasibility constraints and computes schedule combinations.

## Planned LLM Integration

The student talks to a preference-extraction agent, reviews the interpreted profile, and adjusts a small set of weighted criteria: topical/career relevance, personal interest, perceived teaching quality, workload fit, difficulty fit, and timetable convenience. A course-research tool queries Cornell's published course offerings for one selected semester; optional curated evidence links and extracts may be included when permitted. A deterministic schedule optimizer ranks feasible combinations and provides one recommended timetable for the student's confirmed profile. The agent explains why that timetable and additional individual courses fit the student's needs, labels uncertain review-derived claims, and supports conversational refinements such as “keep my first two classes but make Thursday lighter.” The application must not assert that it has checked enrollment seats or verified degree completion unless those capabilities are explicitly implemented and validated.

## MVP Scope and Feasibility

By **December 16, 2026**, the MVP targets F1–F8 and lets students select any published Cornell term with accessible data, across all accessible subjects. Each recommendation covers a single selected term. Historical offerings can provide context. Students specify credit and timing constraints, preferences and a weekly budget for study outside class. They can enter completed courses manually or import a text-based PDF locally and verify the extracted course identifiers. The app opens with the recommended timetable filled in. A side panel shows individually recommended courses that the student can try adding or swapping. Clicking a course in either area opens its details. The app previews affected meetings and credits and asks for confirmation before replacing courses that conflict. It uses editable default preference weights for new users and can restore preferences they choose to save locally. Roster data powers scheduling. Review cards use permitted curated or user-supplied evidence and source links, and label missing information. Automated enrollment, comprehensive degree audits, live seat guarantees and GPA prediction are outside the MVP.

The project is structured into independent, testable work packages: Cornell data ingestion, structured preference capture, evidence-backed scoring, constraint-based schedule optimization, and the web conversation/calendar UI. We will test scheduling feasibility exhaustively on small synthetic datasets and with representative Cornell schedule cases; we will also assess preference extraction and conversational revisions using labeled scenarios. A recommendation will distinguish official course facts from community opinions and assumptions. The final demo will show an initial student request, one recommended timetable, a confirmed course swap, and a conversational refinement that preserves the student's hard constraints.

## Collaboration Plan

All four members participate in operating Codex and reviewing artifacts. The team reports in-person meetings during class and before or after class, and a shared group chat between meetings. Each working session has one active operator while the others discuss and review; operators may rotate, and everyone continues the same AI-DLC state rather than creating independent Inception workflows. The team plans to meet twice a week for about 60 minutes, with short exchanges before and after class. The final Canvas submission owner will be assigned before submission. GitHub Issues and pull requests remain proposed ways to coordinate Construction. Before each gate approval, the team reviews the documents and checks `aidlc-docs/audit.md` and `aidlc-docs/aidlc-state.md`. Stage approvals are recorded in the AI-DLC audit. The Canvas submission follows final milestone review.

## Repository and Workflow

- `docs/vision.md`: product goals, scope, users, and risks.
- `docs/technical-environment.md`: planned technical stack, architecture, security, tests, and example code for team review.
- `AGENTS.md` and `.aidlc-rule-details/`: **official AI-DLC v1.0.1 rules** installed for Codex. `AGENTS.md` is the unmodified official `core-workflow.md`; `.aidlc-rule-details/VERSION` records the source release. [Upstream release](https://github.com/awslabs/aidlc-workflows/releases/tag/v1.0.1).
- `aidlc-docs/`: **created and maintained by AI-DLC**, including Inception artifacts, audit, and state.
- Application code (during Construction): at repository root in `src/` and `tests/`, **not** under `aidlc-docs/`.

**Milestone (Nov 24):** Complete Inception through Units Generation, then stop before Construction.  
**Final (Dec 16):** Complete Construction, test the MVP, and submit the required demonstrations and presentation.

## Mid-semester Deliverables

- [Requirements](aidlc-docs/inception/requirements/requirements.md) and [answered questions](aidlc-docs/inception/requirements/requirement-verification-questions.md)
- [User stories](aidlc-docs/inception/user-stories/stories.md) and [personas](aidlc-docs/inception/user-stories/personas.md)
- [Workflow execution plan](aidlc-docs/inception/plans/execution-plan.md)
- [Application Design overview](aidlc-docs/inception/application-design/application-design.md)
- [Unit of work](aidlc-docs/inception/application-design/unit-of-work.md), [dependencies](aidlc-docs/inception/application-design/unit-of-work-dependency.md), and [story map](aidlc-docs/inception/application-design/unit-of-work-story-map.md)
- [Audit](aidlc-docs/audit.md) and [current state](aidlc-docs/aidlc-state.md)

## Mid-semester Workflow Boundary (archived Inception instructions)

The course's mid-semester milestone requirements take precedence when choosing AI-DLC stages. The required Inception stages are Requirements Analysis, User Stories, Workflow Planning, Application Design, and Units Generation. Do not omit their required artifacts because the general workflow labels a stage conditional. After the team approves Units Generation, stop before Construction; Operations is not required for this course project.

The files in `docs/` are team-authored inputs. Team members must review and agree to them before starting the shared workflow. Rule installation alone does not establish that the agent loaded the rules or that Inception has begun. Workflow progress and approvals must come from actual shared sessions and be recorded by AI-DLC.

Once the team is ready, start a fresh Codex session in the repository root and use a prompt such as:

```text
Using AI-DLC v1.0.1, start CourseCompass from docs/vision.md and
docs/technical-environment.md. Follow the INFO 5940 mid-semester milestone:
complete Requirements Analysis, User Stories, Workflow Planning,
Application Design, and Units Generation. Ask the team the necessary
questions, wait for actual approvals at the required gates, and keep
aidlc-docs/audit.md and aidlc-docs/aidlc-state.md accurate. After we approve
Units Generation, stop before Construction. Do not generate application code.
```

At each approval gate, review the artifacts together and check the audit and state files. Reset context at gates as the course instructs, then resume in the same repository using the state file and relevant artifacts. Do not prefill team decisions or backfill approvals that did not occur. Submit the repository URL on Canvas after committing and pushing all milestone work, and verify the URL opens without signing in.

## Authoritative References

- [Cornell Class Roster](https://classes.cornell.edu/)
- [Cornell Programs of Study and Graduate Fields](https://catalog.cornell.edu/programs/)
- [AWS AI-DLC v1.0.1 release](https://github.com/awslabs/aidlc-workflows/releases/tag/v1.0.1)
- [AI-DLC v1.0.1 input quickstart](https://github.com/awslabs/aidlc-workflows/blob/v1.0.1/docs/writing-inputs/inputs-quickstart.md)
