# CourseCompass — Conversational Course Planning for Cornell Students

**Course:** INFO 5940, Fall 2026  
**AI-driven development methodology:** AWS AI-DLC **v1.0.1**  
**Coding agent:** OpenAI Codex (using `AGENTS.md` and `.aidlc-rule-details/`)  
**Product LLM:** GPT-4o through the INFO 5940 Cornell AI API Gateway. Students can also use GPT-4.1 mini with their own OpenAI API key.

## What CourseCompass does

A Cornell student may need 12–15 credits, want to study chip design and have a firm commitment every Friday. The Class Roster lists sections individually. CourseCompass helps students see which combinations fit the whole week and what they would give up by changing a course.

**Where the LLM helps.** A student can describe a goal, clarify a preference and change it in a follow-up without learning a query language. The model proposes structured changes to a visible draft and can explain a selected course using supplied evidence. A student reviews the fields before generation. A local Python solver (OR-Tools CP-SAT) chooses section packages. A separate validator checks the schedule before it becomes active. The timetable summary uses local topic matches and section data.

**Scope.** Plan one published term across one to four subjects. Compare one recommended week with individual alternatives, inspect course details, and preview a swap before confirming it. Students can pin or exclude courses, enter completed course IDs and choose preferred or required course-number ranges. Missing workload or teaching evidence is labeled. The web app has no transcript upload or preference archive. Cornell determines official enrollment and degree eligibility.

## Run CourseCompass on a laptop

On the prepared Mac, double-click [Start-CourseCompass.command](Start-CourseCompass.command). Open the local URL printed in Terminal; the default is [127.0.0.1:8501](http://127.0.0.1:8501). If older CourseCompass releases are running, the launcher selects the next available pair of local ports and prints the new address. Leave that Terminal window open while planning. Control-C stops the two services it launched.

For a fresh setup, install Git and [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```sh
git clone https://github.com/ZengziXU-design/INFO5940-project.git
cd INFO5940-project
uv python install 3.12
uv sync --locked
uv run --locked python scripts/run_local.py
```

The first installation and first load of a Cornell roster need a network connection. Subsequent requests can use the dated local roster cache. Automated tests use a synthetic four-course fixture. In a second terminal in the repository root, run the checks without a model key.

```sh
uv run --locked ruff check src scripts tests
uv run --locked pytest -q --hypothesis-seed=20261207
```

With Make installed, `make ci` runs the locked install, lint and full seeded test suite in one command.

After the app opens, [connect your own model credential](#connecting-a-teammate) before trying the chat walkthrough.

### Try a real Cornell swap

1. Open CourseCompass. In **Term and model settings**, choose Spring 2027 (SP27). Under **Your preferences**, select **Information Science (INFO)**. English is the default language. The language menu also offers Simplified Chinese and Spanish.
2. Tell the assistant “I want 12 to 15 credits. Friday must be free all day.” Check the credit fields and Friday in **Your preferences**. You can also enter these manually. Click **Generate timetable**.
3. Read **Timetable summary** below the week to see why courses fit and which individual alternatives are worth considering. Search for **INFO 6120 (Ubiquitous Computing)** under **Alternative courses**. Click its card to check its section, published enrollment requirements and Cornell source. CourseCompass treats prerequisites and permission notes as planning information. Verify those conditions before registering.
4. Click **Preview swap**, or drag an available course onto the timetable. The preview shows the incoming and outgoing courses and the resulting credit total. Press Escape or choose **Cancel change** to keep the current week. Open the preview again and select **Confirm change** to apply it. The timetable summary refreshes with the confirmed edit.

The semester cover uses a Radix Ruby tonal adaptation of [*Morrill Hall and the Library, Cornell University* (1900)](https://www.loc.gov/item/2016794180/), Detroit Publishing Co., Library of Congress, Prints and Photographs Division. The catalog lists no known restrictions on publication. The image ships with the local app.

The team recorded the course data, browser interaction and test results in the [validation record](aidlc-docs/construction/u01/code/code-summary.md).

### Plan with your academic background

A plain local URL opens in English. Language-specific links such as `?lang=zh` reopen the requested language. Tell the assistant your major and degree level, for example “I’m a Computer Science undergraduate,” or enter them in the requirements editor. Review your background on the right and select subjects for this search. Where Cornell offers a matching subject, the panel provides a shortcut. Recommendations favor courses at the declared level using the [Cornell course numbering guide](https://catalog.cornell.edu/general-information/course-numbering/). The planner checks time conflicts and explicit selections. Review published prerequisites with Cornell.

Set an optional course-number range in **Your preferences**, or say “Prefer 5000-level courses and above” or “Only include courses numbered 1000–4999.” The bounds are inclusive. Leave either end open. A preference favors matching courses when planning, and a required range also applies to manual swaps.

Ask “What is the semester credit requirement for my program?” or use the credit lookup in the panel. Specify the exact degree and campus when the assistant asks for clarification. The response identifies its official sources, distinguishes term enrollment from credits for the degree, and reports when it cannot verify a rule. Set your personal target separately. Reference lookup and manual planning can operate independently of the AI gateway.

After generating a timetable, use **Back to planning** to revise your inputs or ask a follow-up. Return to the current timetable to continue adjusting it, or confirm the edited requirements to generate a new recommendation.

Every active timetable must respect your minimum and maximum, including when you specify a course topic. Either limit can be left open. If verified matching sections fall short, CourseCompass shows a draft timetable and the credit gap it can establish. A completion proposal keeps the draft sections and identifies which added courses match your topics. Preview the completed timetable and confirm it to make it active. If no verified completion keeps the draft, return to planning to review your time constraints or add subjects.

### Cornell data and hosted inference

CourseCompass uses Cornell’s published Class Roster. Choose a term in settings. Under planning requirements, search by name or code for up to four subjects. You can also tell the assistant which subjects to search, for example “Show me CS and INFO courses.” A major or a broad interest can inform recommendations without narrowing the search to one department. An empty selection keeps the conversation and requirements available. Choose at least one subject and enter a credit target to generate a timetable. Subject changes update the roster and the page URL automatically. Your conversation and planning requirements carry over. Generate a new timetable for the new scope. The roster summary links to the corresponding Cornell page. The page identifies the source and date of cached records. Unresolved prerequisites and meeting times are flagged. The course detail pane identifies missing review, workload or difficulty evidence.

### Connecting a teammate

Use your own credential when running CourseCompass on your laptop. For a group demo on one Mac, the host can use their existing connection. A local launch URL opens CourseCompass only on the computer running it.

| Your credential | How to connect |
| --- | --- |
| INFO 5940 course key | On a Mac set up with the commands above, run `uv run --locked sh ./Connect-Cornell.command` from the repository root. Paste your individual key into the hidden prompt. A prepared Mac can also open [Connect-Cornell.command](Connect-Cornell.command) directly. In CourseCompass, choose **Course-provided GPT-4o** under **Term and model settings**. If the page was already open, click **Reconnect Cornell AI**. On other systems, set `CORNELL_AI_API_KEY` privately in the shell that launches the app. |
| Course key available only in your own Codespace | Follow the [private Codespace setup](#use-the-course-key-already-saved-in-github-codespaces) with your own GitHub account and course Codespace. The credential stays there. |
| Personal OpenAI API key | Open **Term and model settings**, select **Use my OpenAI key**, enter the key in **Your OpenAI API key**, and click **Use this key for this session**. The first AI request verifies the key. |

For the Mac course-key setup, you can pass a file containing only the key through `uv run --locked sh ./Connect-Cornell.command "/path/to/your-key.txt"`. Both a locally installed course key and a personal OpenAI API key work directly from your laptop.

The personal option uses GPT-4.1 mini. Requests are billed to the OpenAI API account associated with the key. You can [create an API key](https://platform.openai.com/api-keys) and [check how API and ChatGPT billing work](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform). CourseCompass keeps the personal key in memory for the current browser session. Use **Remove key and switch to course AI** to remove it. Switching models preserves your conversation and timetable.

Course staff distribute individual Cornell keys by Cornell Secure File Transfer. If your download expired and you cannot use an existing course connection, request a replacement from course staff. The gateway URL and model identifier come from the [class development environment](https://github.com/AyhamB/INFO-5940-Codespace/blob/main/.devcontainer/devcontainer.json) and [class test notebook](https://github.com/AyhamB/INFO-5940-Codespace/blob/main/test.ipynb).

To verify the connection, send “I want 12 to 15 credits. Friday must be free all day.” Check that the model responds and the preferences panel shows your credits and Friday constraint. The conversation heading identifies the selected model. The model receives planning messages and selected course evidence. Enter previously completed course IDs in the requirements editor.

The local API binds to the loopback interface. Planning sessions live in memory and end when the service restarts. The published roster cache uses SQLite under `~/.coursecompass/`. Set `COURSECOMPASS_DATA_DIR` to choose another local directory.

### Use the course key already saved in GitHub Codespaces

CourseCompass runs on the Mac. A private GitHub port forward sends a planning message or selected course evidence to a helper in your authorized course Codespace. The helper calls Cornell with the course key and returns the model’s result. CourseCompass calculates and checks your timetable on your Mac.

**Prepare the Codespace once.** Your course Codespace must already provide the course credential as `OPENAI_API_KEY`. Keep its value private. In the browser editor for your course fork, drag [codespace_gateway.py](scripts/codespace_gateway.py) from your Mac into the root folder in VS Code’s **Explorer**, or right-click the folder and choose **Upload**. In the Codespace terminal, run these commands from the course repository root:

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

**Run a session.** On the Mac, double-click [Forward-Cornell.command](Forward-Cornell.command) and leave its Terminal window open. It forwards local `127.0.0.1:18767` to port `18766` in the selected Codespace. Double-click [Start-CourseCompass.command](Start-CourseCompass.command). The app checks whether the private connection is ready for GPT-4o requests. If only the local forward has stopped, click **Reconnect Cornell AI** to restart it from the app. The chat heading shows `Cornell GPT-4o` for this mode.

If GitHub stopped the Codespace, reopen it, run the remote `python3 "$HOME/.local/share/coursecompass/gateway_request.py" --serve` command if the helper stopped, then click **Reconnect Cornell AI** on your Mac. If GitHub deletes the Codespace, repeat the preparation for a new one. A saved Codespace takes precedence over a Mac-installed course key. Set `COURSECOMPASS_CORNELL_CODESPACE` to an empty string in the launching shell to select that local key.

## Team 15

| Full name | Cornell NetID |
| --- | --- |
| Gangming Zhang | gz285 |
| Junxiang Gong | jg2582 |
| Shiyun Cheng | sc3559 |
| Zengzi Xu | zx377 |

We worked in one shared AI-DLC workflow, with one driver at a time. Gangming Zhang built the initial application and coordinated integration. Zengzi Xu refined the timetable summary and credit shortfall flow. Junxiang Gong prepared the product presentation and AI-DLC reflection. Shiyun Cheng recorded the product walkthrough. We used class meetings and group chat to review the student scenarios and resolve design questions.

## How the project fits together

One unit of work (U01) connects the Streamlit interface, FastAPI session service, model integration, Cornell data and local optimizer. Keeping them in one unit let us test the same student's journey from the first request through a confirmed swap.

| To review | Start here |
| --- | --- |
| Product scope and technical choices | [Vision](docs/vision.md) and [technical environment](docs/technical-environment.md) |
| Requirements and stories | [Requirements](aidlc-docs/inception/requirements/requirements.md), [stories](aidlc-docs/inception/user-stories/stories.md) and [story map](aidlc-docs/inception/application-design/unit-of-work-story-map.md) |
| Construction | [Code generation plan](aidlc-docs/construction/plans/u01-code-generation-plan.md), [design rules](aidlc-docs/construction/u01/functional-design/business-rules.md) and [implementation](aidlc-docs/construction/u01/code/code-summary.md) |
| Reproduction | [Build instructions](aidlc-docs/construction/build-and-test/build-instructions.md) and [test results](aidlc-docs/construction/build-and-test/build-and-test-summary.md) |
| Decisions and approvals | [Workflow state](aidlc-docs/aidlc-state.md) and [audit trail](aidlc-docs/audit.md) |
