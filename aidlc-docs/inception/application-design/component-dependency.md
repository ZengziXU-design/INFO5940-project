# CourseCompass Component Dependencies

[Design overview](application-design.md) · [Components](components.md) · [Method contracts](component-methods.md) · [Services](services.md)

## Dependency matrix

An arrow in the matrix or diagrams denotes a caller's dependency on a callee. A returned value travels back through the same contract.

| Caller | Callee | Contract and boundary |
| --- | --- | --- |
| Timetable UI | Local API | Local JSON requests and typed replies. Drag and click request the same operation. |
| Timetable UI | Profile editor | Students enter completed-course IDs and review exclusions separately. The local PDF helper is outside this path. |
| Local API | Planning Service | In-process application command or query with validated session context. |
| Planning Service | Session Store | In-memory, local-session state with revision-checked transitions. |
| Planning Service | Conversation | Validated profile proposals and explanations built from minimized context and grounded data. |
| Planning Service | Catalog and Evidence | Term-scoped snapshots, course details and provenance. |
| Planning Service | Schedule Engine | Pure scheduling inputs and structured validation, ranking, search or edit outcomes. |
| Planning Service | Preference Store | Explicit API-only save and restore of the local soft preference set. |
| Conversation | Model adapter | Configured hosted provider or local mock. Hosted input excludes original transcripts and raw extracted text. |
| Catalog and Evidence | Cornell adapter and local source | Bounded Cornell retrieval or a labeled snapshot, fixture or permitted evidence file. Approved catalog cache remains local. |
| Preference Store | Local SQLite | Stored soft preferences separated from the local catalog cache's records. |

## Data flow for recommendation and editing

```mermaid
flowchart LR
    UI["Streamlit timetable and chat"]
    API["FastAPI loopback routes"]
    Plan["Planning Service"]
    Session["In-memory Session Store"]
    Talk["Conversation"]
    Catalog["Catalog and Evidence"]
    Engine["Schedule Engine"]
    Prefs["Preference Store"]
    Model["Hosted model or local mock"]
    Roster["Cornell adapter or labeled local source"]
    DB["Local SQLite preferences"]
    UI --> API
    API --> Plan
    Plan --> Session
    Plan --> Talk
    Plan --> Catalog
    Plan --> Engine
    Plan --> Prefs
    Talk --> Model
    Catalog --> Roster
    Prefs --> DB
```

The UI sends a draft or confirmed request to the API, which calls Planning Service. It reads the session and the term snapshot, passes validated input to the local engine and computes a timetable summary. A separate course-detail request can ask the model to select evidence. The result returns through the API with the current revision and provenance. The same path previews and confirms edits. The student interface sends course identifiers rather than transcript files. Model and roster requests use separate adapters.

## State flow for an individual course edit

```mermaid
flowchart TD
    Active["Active validated timetable"]
    Preview["Preview referenced revision"]
    Check["Validate proposed course edit"]
    Blocked["Explain conflict or invalid change"]
    Pending["Show sections and credit change"]
    Commit["Revalidate and compare revision"]
    Edited["Commit and refresh alternatives"]
    Active --> Preview
    Preview --> Check
    Check -->|Blocked| Blocked
    Check -->|Feasible| Pending
    Blocked --> Active
    Pending -->|Cancel| Active
    Pending -->|Confirm| Commit
    Commit -->|Stale or invalid| Blocked
    Commit -->|Still valid| Edited
```

A preview reads the active plan without changing it. A blocked edit or a canceled preview leaves the plan intact. Confirming rechecks the exact server-side proposal and matching revision. A successful commit atomically replaces the active plan and refreshes cards. A stale request returns a conflict. Clients can reload the session and preview again. Shortfall completions use a separate revision-checked endpoint that verifies both credit bounds and preserves the draft sections.

## Coupling constraints

- Schedule Engine uses domain types and depends on neither UI state nor hosted inference. A pure validator checks every proposed timetable independently of optimizer selection.
- Provider and persistence adapters are behind internal interfaces so test fixtures and stubs exercise the same application paths. Published external content is treated as data.
- Planning Service coordinates tool access through validated, limited operations. Conversation does not call Session Store mutation methods. No confirmed state is changed by a generated tool response.
- Local API returns structured outcomes for empty data, pending clarification, blocked edits, and stale changes. The UI uses these outcomes for messaging and keeps display decisions out of scheduling rules.
