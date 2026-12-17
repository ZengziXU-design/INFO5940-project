# Technical Environment Document — CourseCompass

**Status:** Original baseline approved at e45ec09. The timetable interaction revision was approved with Workflow Planning at f36a8ed. This document incorporates the U01 implementation. Current approvals are recorded in [AI-DLC state](../aidlc-docs/aidlc-state.md).
**AI-DLC:** AWS AI-DLC v1.0.1, using OpenAI Codex with versioned rules.  
**Deployment:** The web application and scheduler run locally. Hosted model requests require a configured credential.
**Local data:** Session state stays in memory. SQLite stores dated Cornell data and soft preferences explicitly saved via the local API. The web editor accepts completed course IDs manually.

## 1. Language, Version, and Package Manager

| Category | Choice | Rationale |
| --- | --- | --- |
| Required language | Python 3.12 | Single language across API, optimizer, and UI |
| Package manager | `uv` | Locked dependencies in `pyproject.toml` and `uv.lock` |
| Configuration | Pydantic v2 and process environment | Validate records and read deployment settings |
| Formatting/linting | Ruff | Consistent Python style |
| Optional markup | Markdown | Project and AI-DLC input documents |
| Prohibited | JavaScript/TypeScript application framework in MVP | Avoid separate frontend build complexity; use Streamlit |

## 2. Frameworks and Libraries

| Component | Technology | Purpose |
| --- | --- | --- |
| Web UI | Streamlit with an embedded timetable component | Chat, preference review, course details, click and drag previews, confirmation |
| Local API | FastAPI + Uvicorn | Typed endpoints for planning and preference updates |
| Data validation | Pydantic v2 | Validate LLM output and normalized Cornell records |
| Cornell retrieval | `httpx` | HTTP client with timeouts/retries and user-agent |
| Optimization | OR-Tools CP-SAT | Feasible course/section combination search |
| Data processing | Python standard library | Normalize records and preserve decimal credits |
| Storage | SQLite via `sqlite3` | Cache roster records and store explicitly saved soft preferences |
| LLM inside product | Cornell AI API Gateway `openai.gpt-4o` or direct OpenAI `gpt-4.1-mini` | Extract preferences, request clarification and select relevant evidence for course details |
| Application workflow | FastAPI handlers and validated model output | Local code decides when to query the roster, solve and apply a change |
| Test framework | pytest, Hypothesis, FastAPI TestClient | Unit, property and integration checks |

The default web mode uses the individual INFO 5940 course credential. The optional personal OpenAI mode bills the key owner. Both return structured proposals for local validation. Basic academic fields, subject and course-level rules, and the program reference lookup have local handlers.

## 3. Cloud Provider and Deployment Model

**Local launch.** Run `uv sync --locked` and `uv run --locked python scripts/run_local.py` after following the [README](../README.md). Uvicorn and Streamlit bind to loopback, normally on ports 8000 and 8501. The launcher prints the actual URL. The first roster retrieval needs network access. A usable cached response may be served with its original date.

**Allowed external services:** Cornell Class Roster published data (subject to API rate limits and terms), Cornell AI API Gateway and the direct OpenAI API for model inference, and publicly accessible official Cornell program and course pages where use is permitted. **Disallowed:** unapproved web scraping, external telemetry, cloud databases, automatic enrollment APIs, and remote upload of student transcripts.

## 4. Project structure

```text
src/coursecompass/
  api/             # FastAPI endpoints and request schemas
  agent/           # conversation parsing, provider adapters and evidence selection
  data/            # Cornell adapter, normalizer, SQLite cache, fixture loader
  domain/          # course, section, preferences, schedule models
  scoring/         # relevance and user-weight normalization
  optimizer/       # CP-SAT constraints, recommendation, and swap validation
  i18n/            # shared language patterns and program messages
  ui/              # Streamlit, localized copy and interactive timetable
tests/            # unit, integration, and synthetic scheduling tests
fixtures/         # synthetic demo term for tests and API exercises
docs/             # vision and technical environment inputs
aidlc-docs/       # generated and managed ONLY by AI-DLC
AGENTS.md         # official AI-DLC v1.0.1 Codex rule
.aidlc-rule-details/  # official AI-DLC v1.0.1 details
```

The launcher and the private Codespace helper live in `scripts/`. [Dependency declarations](../pyproject.toml) and the [lockfile](../uv.lock) define the reproducible environment.

## 5. Architecture and Boundaries

**Planning path.** A Streamlit session chooses one Cornell term and one to four subjects. FastAPI loads the roster or dated cache. Hosted intake can propose field changes based on the planning message, matching course IDs, term, previous question and current weights. A student can correct the draft or fill it manually. Confirmation precedes the CP-SAT search. Local code validates the result and generates the timetable summary.

The response contains one active week and individual alternatives when a valid result exists. A topic search can also return an inactive shortfall draft. A separate completion preserves its section choices and lists additions. Confirming the completion, or accepting a click or drag preview, requires a current session revision and a fresh validation.

**Records.** [Domain models](../src/coursecompass/domain/__init__.py) include `Course`, `Package`, `Meeting`, `Snapshot`, `Profile`, `Evidence`, `Pick`, `Schedule`, `ScheduleDiagnostics` and `TimetableSummary`. The [API](../src/coursecompass/api/main.py) owns each in-memory `Session`, including its pending change and revision.

**Ranking.** The planner considers topic coverage, campus and course level as applicable. It also scores interest, relevance, convenience, workload, difficulty and teaching using the positive weights with usable evidence. Workload scoring requires a budget and hours for each selected course. The live roster alone does not provide student ratings. Search limits qualify the result.

**Validation.** Apply every supplied credit bound inclusively to each active plan and accepted edit, including those with a direction. Only an inactive shortfall draft may be below the minimum. The maximum always applies. Check pins, exclusions, mandatory number ranges, term, one package per course, allowed credit values and nonoverlapping required meetings outside blocked times. Reject incomplete packages, structured ineligibility and recognized campus exclusions. Published Cornell prerequisite and permission notes are advisory for planning.

## 6. API Conventions

- JSON HTTP endpoints under `/api/v1/`; explicit Pydantic request and response models.
- Confirm the profile through `POST /api/v1/preferences/confirm`, then call `POST /api/v1/schedules/recommend`. An available completion has a separate `POST /api/v1/schedules/shortfall/confirm` action.
- Course detail can ask the model to select indices from up to three supplied pieces of evidence. Local code checks indices and attaches the original sources. The timetable summary does not call a model.
- Preserve source URL, retrieved timestamp, data kind (official vs review), and unknown fields in the evidence layer.
- Avoid sending complete conversation histories or personal schedules to third-party tools unless necessary for requested inference.

## 7. Security Basics

**Local access.** Both services bind to `127.0.0.1` for single-user planning. Keep the optional Codespace forward private.
**Credentials.** Use `CORNELL_AI_API_KEY`, the Mac setup command with an owner-only credential file, or the private course Codespace helper. The personal OpenAI option accepts a session key. Keep keys, local data and credentials outside Git. See [connection instructions](../README.md#connecting-a-teammate).
**Input validation.** Pydantic checks message length, profile bounds, term and subject formats and nonnegative weights. Server-side validation checks proposals against the selected roster.
**External text.** Treat course descriptions and student messages as untrusted input. Restrict model outputs to typed preference updates or supplied evidence indices. Model output cannot execute code or confirm a change.
**Privacy.** The hosted paths use HTTPS. Planning messages and selected evidence may leave the laptop. Enter only completed course IDs in the web editor. Transcript upload was removed. The `pypdf` utility in `agent/intake.py` remains covered by isolated tests. The web application does not invoke it.
**Risk baseline:** Follow relevant OWASP ASVS input-validation and secret-handling guidance and OWASP LLM prompt-injection principles, scoped to a local course project.

## 8. Prohibited Libraries and Patterns

| Prohibited | Reason | Alternative |
| --- | --- | --- |
| `eval`, `exec`, arbitrary LLM-generated Python/shell execution | Code execution/security risk | Explicit allowlisted tool methods and validated structured parameters |
| Selenium / Playwright-based unauthorized site scraping | Terms and fragility | Cornell official APIs and approved/manual source collection |
| Unofficial Rate My Professors scraping packages | Permission/reliability risk | Permissioned or manually curated attributed evidence; no-review fallback |
| Flask / Django for backend | Avoid parallel server frameworks | FastAPI |
| React / Next.js in MVP | Avoid separate frontend stack | Streamlit |
| LangChain / LangGraph in MVP | Unnecessary dependency and abstraction overhead for focused agent | Custom bounded workflow with OpenAI SDK + Pydantic |
| Cloud DB (Firebase, Supabase, DynamoDB) | Not required for local-only MVP | SQLite / checked-in synthetic fixtures |
| `pickle` for untrusted cached data | Unsafe deserialization | JSON / validated Pydantic records |
| Direct LLM scheduling without independent validation | Hallucinated or conflicting results | OR-Tools plus deterministic post-solve verification |
| Hard-coded credentials or committed `.env` | Secret leakage | Environment variables and gitignore |

## 9. Testing and Quality Gates

| Type | Tool | Required checks |
| --- | --- | --- |
| Unit tests | pytest | Credit total, overlap, prerequisite flags, weight normalization, missing reviews |
| Property-based tests | Hypothesis with pytest | Partial AI-DLC PBT coverage for pure functions and serialization round-trips. Use domain generators, shrinking and reproducible seeds. |
| Optimizer verification | pytest + exhaustive enumeration | For small instances, match optimal objective and never violate hard constraints |
| API contract tests | FastAPI TestClient | Valid requests, malformed input, no-solution response, stable JSON schema |
| LLM agent tests | Mock client + labeled user utterances | JSON extraction, clarification, revisions retaining prior hard constraints |
| Data adapter tests | Stored Cornell-style fixtures | Handle field omissions, multiple section components, stale source data |
| Safety tests | pytest | Malformed responses, key handling and rejected sensitive inputs |
| Manual checks | README walkthrough | Inspect a connected request and a valid swap. Check cancellation, revisions and failure outcomes separately. |

The [Build and Test summary](../aidlc-docs/construction/build-and-test/build-and-test-summary.md) records actual verification. Run `make ci` or the equivalent locked commands in the [README](../README.md). The local pipeline runs Ruff and the entire pytest suite with Hypothesis seed 20261207. These checks do not certify live credentials or an independent laptop setup.

## 10. Example endpoint

[The recommendation handler](../src/coursecompass/api/main.py) takes a session ID and revision. Credit bounds belong to the confirmed profile. A stale revision or an unconfirmed draft blocks the request. A different result for an existing week is a proposal until the student accepts it.

Handler excerpt through the first solve call.

```python
@app.post(PREFIX + "/schedules/recommend", response_model=View)
def recommend(req: Mutation):
    s = session_for(req.session_id)
    with s.lock:
        s.guard(req.revision)
        if not s.confirmed or s.question or s.draft != s.profile:
            raise HTTPException(409, "Confirm your current planning profile first.")
        profile, snapshot = s.profile, s.snapshot
    schedule, status, message, diagnostics = engine.recommend_detailed(profile, snapshot)
```

## 11. Example scheduling rule

[`overlaps`](../src/coursecompass/optimizer/engine.py) checks shared weekdays and intersecting date ranges. A meeting ending at 10:00 permits one starting at 10:00. Two classes meeting at 10:00 on different halves of a term may coexist if no occurrence is shared.

```python
def overlaps(a: Meeting, b: Meeting) -> bool:
    if a.start >= b.end or b.start >= a.end:
        return False
    weekdays = set(a.days).intersection(b.days)
    if not weekdays:
        return False
    first = max((d for d in (a.start_date, b.start_date) if d), default=None)
    last = min((d for d in (a.end_date, b.end_date) if d), default=None)
    if first is None or last is None:
        return True
    return any((last - first).days >= (day - first.weekday()) % 7 for day in weekdays)
```

## 12. Example test

[`test_initial_swap_and_unchanged_preview`](../tests/test_engine.py) starts with three four-credit courses and a pinned course. Previewing the replacement of 210 by 315 preserves the original schedule. The test checks both totals, validates the proposed picks and rejects removal of the pin.

```python
def test_initial_swap_and_unchanged_preview():
    catalog = example()
    profile = Profile(min_credits=12, max_credits=15, pins=["101"], blocked=[Meeting(days=[4], start=0, end=1440)])
    original, status, _ = recommend(profile, catalog)
    assert status == "feasible" and ids(original) == ["101", "210", "240"]
    candidates = alternatives(profile, catalog, original)
    assert [(x["course_id"], x["conflicts"]) for x in candidates] == [("315", ["210"])]
    revised, errors, removed = preview_edit(profile, catalog, original, "315")
    assert errors == [] and removed == "210" and ids(revised) == ["101", "240", "315"]
    assert revised.credits == original.credits == 12 and "210" in ids(original)
    assert validate(profile, catalog, revised.picks) == []
    result, errors, _ = preview_edit(profile, catalog, original, "315", outgoing_id="101")
    assert result is None and "Pinned" in errors[0]
```

## 13. Source and Model Configuration Decisions

- [Cornell Class Roster](https://classes.cornell.edu/) provides course descriptions, published offerings, and section details for the selected term.
- [Cornell Programs of Study and Graduate Fields](https://catalog.cornell.edu/programs/) and corresponding official program pages provide published degree and program requirements. Use them as references for requirements the student confirms. The app checks the supported scheduling constraints for the semester.
- One search covers one accessible published term and one to four subjects. Missing associations and search limits can reduce the verified set.
- Class gateway model: `openai.gpt-4o` with an individual course key. Direct OpenAI model: `gpt-4.1-mini` with a separately configured key. Automated tests mock inference.
- Restrict review data to demonstrably permitted sources; label any manually created illustrative cases as synthetic.
- Always record source provenance, and do not represent estimated course difficulty or quality as verified Cornell information.

## 14. AI-DLC Workflow Boundary

The vision and technical environment were the original team inputs. The current revisions carry Construction decisions back to Inception. The workflow uses one unit, U01. The course ends after Build and Test. See [audit](../aidlc-docs/audit.md) for the decisions and approvals.
