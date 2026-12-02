# U01 logical components

| Owner | Inputs and outputs | State and isolation |
| --- | --- | --- |
| M1 Catalog/evidence | A published term or labeled fixture produces immutable course and section packages with meetings, source dates and coverage flags. | Local SQLite catalog cache, keyed by source and term. A partial subject or missing section association is labeled incomplete. |
| M2 Profile/inference | Student text and minimal context produce a typed patch, a clarification or an attributed explanation. Local PDF extraction yields editable course IDs. | Raw PDF bytes and grades stay out of the API, provider requests and storage. A failed or invalid patch leaves confirmed fields intact. |
| M3 Feasibility/ranking | A confirmed profile and snapshot produce independently checked plans, individual alternatives and one-course edit previews. | Pure computations for timing, credits, validation and scoring. Small-instance enumeration checks the optimizer. Per-request search budget is bounded. |
| M4 FastAPI planning service | Session actions produce a revisioned view and a stable outcome. Issue and confirm previews against that view. | One in-memory session per client. Compute slow operations outside the mutation guard, then check revision and snapshot before publication. Restart requires a fresh session. |
| M5 Streamlit interface | Conversation, confirmation, weekly grid, individual cards and detail pane. Drag and click share a preview operation; user confirmation is separate. | Local selection and draft controls. State is refreshed from the service after a commit. Text accompanies colors and controls have keyboard equivalents. |

Call flow: M5 sends the student's input to M4; M4 obtains the interpretation from M2, the snapshot from M1 and a plan from M3. M4 validates the current session before publishing. Subsequent inspection is read-only. A manual swap returns to M3 for validation and M4 for an explicit commit. Service startup and API/GUI binding are confined to loopback. A separate Infrastructure Design stage is unnecessary for the approved single-laptop topology.
