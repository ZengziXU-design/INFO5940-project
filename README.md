# CourseCompass — Conversational Course Planning for Cornell Students

**Course:** INFO 5940, Fall 2026  
**AI-driven development methodology:** AWS AI-DLC **v1.0.1**  
**Coding agent:** OpenAI Codex (using `AGENTS.md` and `.aidlc-rule-details/`)  
**Product LLM:** GPT-4o through the INFO 5940 Cornell AI API Gateway. Students can also use GPT-4.1 mini with their own OpenAI API key.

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

The first installation and first load of a Cornell roster need a network connection. Subsequent requests can use the dated local roster cache. Automated tests use a synthetic four-course fixture. Run `uv run --locked pytest -q` and `uv run --locked ruff check src scripts tests` in the project root to check the build.

### Try a real Cornell swap

1. Open CourseCompass. In **Term and model settings**, choose Spring 2027 (SP27). Under **Your preferences**, select **Information Science (INFO)**. English is the default language. The language menu also offers Simplified Chinese and Spanish. In the timetable, select a course to read its description in the interface language. Expand the English original to compare. If the planner cannot obtain a translation, supported browsers offer on-device translation and may download a language pack on first use. Course names follow the official roster.
2. Tell the assistant “I want 12 to 15 credits. Friday must be free all day.” Check the credit fields and Friday in **Your preferences**. You can also enter these manually. Click **Generate timetable**.
3. In the December 2 roster, this produced a 12-credit week with INFO 1340, 2770, 3200 and 3561. Search for **INFO 6120 (Ubiquitous Computing)** under **Alternative courses**. Click the course to check its section, enrollment requirements and Cornell source. For a student who meets those requirements, use **Back to planning**, enter INFO 6120 under **Academic background and other preferences** → **Courses with confirmed eligibility**, and generate again. For a different student or term, choose an eligible alternative.
4. Click **Preview swap**, or drag the course onto the timetable. The preview shows INFO 3561 leaving, INFO 6120 joining and the credit total. Press Escape or choose **Cancel change** to keep the current week. Open the preview again and select **Confirm change**. INFO 6120 replaces both Monday and Wednesday 10:10–11:25 meetings. The total stays at 12 credits and Friday stays free.

The semester cover uses a Radix Ruby tonal adaptation of [*Morrill Hall and the Library, Cornell University* (1900)](https://www.loc.gov/item/2016794180/), Detroit Publishing Co., Library of Congress, Prints and Photographs Division. The catalog lists no known restrictions on publication. The image ships with the local app.

The team recorded the course data, browser interaction and test results in the [validation record](aidlc-docs/construction/u01/code/code-summary.md).

### Plan with your academic background

A plain local URL opens in English. Language-specific links such as `?lang=zh` reopen the requested language. Tell the assistant your major and degree level, for example “I’m a Computer Science undergraduate,” or enter them in the requirements editor. Review your background on the right and select subjects for this search. Where Cornell offers a matching subject, the panel provides a shortcut. Recommendations favor courses at the declared level using the [Cornell course numbering guide](https://catalog.cornell.edu/general-information/course-numbering/). Prerequisites, time conflicts and explicit course selections still apply.

Ask “What is the semester credit requirement for my program?” or use the credit lookup in the panel. Specify the exact degree and campus when the assistant asks for clarification. The response identifies its official sources, distinguishes term enrollment from credits for the degree, and reports when it cannot verify a rule. Set your personal target separately. Reference lookup and manual planning can operate independently of the AI gateway.

After generating a timetable, use **Back to planning** to revise your inputs or ask a follow-up. Return to the current timetable to continue adjusting it, or confirm the edited requirements to generate a new recommendation.

### Cornell data and hosted inference

CourseCompass uses Cornell’s published Class Roster. Choose a term in settings. Under planning requirements, search by name or code for up to four subjects. You can also tell the assistant which subjects to search, for example “Show me CS and INFO courses.” A major or a broad interest can inform recommendations without narrowing the search to one department. An empty selection keeps the conversation and requirements available. Choose at least one subject and enter a credit target to generate a timetable. Subject changes update the roster and the page URL automatically. Your conversation and planning requirements carry over. Generate a new timetable for the new scope. The roster summary links to the corresponding Cornell page. The page identifies the source and date of cached records. Unresolved prerequisites and meeting times are flagged. The course detail pane identifies missing review, workload or difficulty evidence.

### Connecting a teammate

For a group demo on one Mac, everyone can take turns in the planner on that Mac. The host’s existing course connection handles the model requests. A teammate running a separate copy on their own laptop uses their own credential. The local launch URL only opens the copy running on that computer.

| Where is your key? | How to connect |
| --- | --- |
| You have the key file from INFO 5940 | On your Mac, double-click [Connect-Cornell.command](Connect-Cornell.command) and paste your individual course key into the hidden prompt. You can also run `./Connect-Cornell.command "/path/to/your-key.txt"` with a file containing only the token. Open the planner with the default course-provided GPT-4o. Other systems can set `CORNELL_AI_API_KEY` privately in the launching shell. |
| Your course key is already in your own Codespace | Follow the [private Codespace steps](#use-the-course-key-already-saved-in-github-codespaces) with your own GitHub login and course Codespace. Your key stays there. |
| You want to use a personal OpenAI account | In the AI settings, select the personal OpenAI option, enter your key in the masked field and confirm. Planning messages and requests for course explanations use GPT-4.1 mini and are billed to the account behind that key. |

The personal OpenAI key stays in the running app’s memory for that browser session. You can remove it in the AI settings. A new browser session needs its own key. Adding a key and switching the AI for an existing plan preserves the conversation and timetable. Personal keys are available from the [OpenAI API keys page](https://platform.openai.com/api-keys).

Course staff distribute individual Cornell keys by Cornell Secure File Transfer. If your download expired and you cannot use an existing course connection, request a replacement from course staff. The gateway URL and model identifier come from the [class development environment](https://github.com/AyhamB/INFO-5940-Codespace/blob/main/.devcontainer/devcontainer.json) and [class test notebook](https://github.com/AyhamB/INFO-5940-Codespace/blob/main/test.ipynb).

After connecting, try “我想修 12 到 15 学分，周五必须全天无课。” The conversation heading identifies the selected model. The model receives planning messages and selected course evidence. A translation request contains only the public course description and target language. Successful translations are cached on your Mac and refreshed when Cornell changes the source text. Enter previously completed course IDs in the requirements editor.

The local API binds to the loopback interface. Planning sessions live in memory and end when the service restarts. The published roster cache uses SQLite under `~/.coursecompass/`. Set `COURSECOMPASS_DATA_DIR` to choose another local directory.

### Use the course key already saved in GitHub Codespaces

CourseCompass runs on the Mac. A private GitHub port forward sends a planning message, selected course evidence or a public description for translation to a helper in your authorized course Codespace. The helper calls Cornell with the course key and returns the model’s result. CourseCompass calculates and checks your timetable on your Mac.

**Prepare the Codespace once.** In the browser editor for your course fork, drag [codespace_gateway.py](scripts/codespace_gateway.py) from your Mac into the root folder in VS Code’s **Explorer**, or right-click the folder and choose **Upload**. In the Codespace terminal, run these commands from the course repository root:

```sh
mkdir -p "$HOME/.local/share/coursecompass"
mv codespace_gateway.py "$HOME/.local/share/coursecompass/gateway_request.py"
python3 "$HOME/.local/share/coursecompass/gateway_request.py" --serve
```

When upgrading from 0.9.2 or earlier, replace the helper with the current script and restart it to enable translation. Leave the helper running. If port **18766** appears in VS Code’s **Ports** tab, keep its visibility **Private**.

**Prepare your Mac once.** Install [GitHub CLI](https://cli.github.com/), sign in with `gh auth login --scopes codespace`, and run `gh codespace list`. Store the name of the Codespace you just prepared:

```sh
mkdir -p "$HOME/Library/Application Support/CourseCompass"
printf '%s\n' 'your-exact-codespace-name' > "$HOME/Library/Application Support/CourseCompass/cornell-codespace"
```

**Run a session.** On the Mac, double-click [Forward-Cornell.command](Forward-Cornell.command) and leave its Terminal window open. It forwards local `127.0.0.1:18767` to port `18766` in the selected Codespace. Double-click [Start-CourseCompass.command](Start-CourseCompass.command). The app checks whether the private connection is ready for GPT-4o requests. If only the local forward has stopped, click **Reconnect Cornell AI** to restart it from the app. The chat heading shows `Cornell GPT-4o` for this mode.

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

By **December 16, 2026**, the MVP targets F1–F8 and lets students select any published Cornell term with accessible data, across all accessible subjects. Each recommendation covers a single selected term. Historical offerings can provide context. Students specify credit and timing constraints, preferences and a weekly budget for study outside class. Students enter completed course IDs manually. Subject selections and credit targets start blank and reflect the student's conversation or manual edits. The app opens with the recommended timetable filled in. A side panel shows individually recommended courses that the student can try adding or swapping. Clicking a course in either area opens its details. The app previews affected meetings and credits and asks for confirmation before replacing courses that conflict. Preference weights can be edited for the current plan. Roster data powers scheduling. Review cards use permitted curated or user-supplied evidence and source links, and label missing information. Automated enrollment, comprehensive degree audits, live seat guarantees and GPA prediction are outside the MVP.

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
