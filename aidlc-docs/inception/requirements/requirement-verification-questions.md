# CourseCompass — Requirements Verification Questions

**Status: All 10 responses are recorded. The team confirmed the input documents and approved Requirements Analysis.**

These questions are the formal AI-DLC requirements clarification. The discussion relayed by the team representative already established F1–F8, adjustable weights for six preferences, a minimum credit load, conflict-free scheduling, clarification for uncertain prerequisites, explanations when no schedule is feasible, and a clickable timetable with details in a side panel.

The input drafts replaced the earlier limit of one term and three departments with the team's proposed coverage. The questions clarify what that target means for the first version. The recommendations were presented without preselected answers.

Enter a letter after each `[Answer]:` and explain any X choice. Answers may also be sent in chat as `Q1=A`. The agent records them as given and updates this file. Approvals for later stages are separate.

## Question 1: Meaning of weekly study time

What does “how many hours are you willing to spend each week” mean? When reliable workload evidence is unavailable, report the workload as unknown or label it as an estimate. Report exact hours only when supported by evidence.

A) Study time outside class.

B) Total time spent in class and studying outside class.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: A makes it easier to track class meetings and out-of-class workload separately.

[Answer]: A

## Question 2: Planning across published terms

The coverage goal includes all available published Cornell terms and subjects. How many terms should one recommendation cover?

A) Plan one selected term with available data. Use earlier terms for reference.

B) Support multi-term plans and prerequisites across terms in the first release.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: A limits scheduling complexity and lets the student choose any available term. B would substantially increase the effort for the first release.

[Answer]: A

## Question 3: Transcript input in the first release

The product needs to accept a list of completed courses. What should the first release support for transcript files?

A) Manual entry and optional local import of text-based PDF transcripts, followed by user confirmation of the extracted courses. Defer OCR for scanned pages.

B) Manual entry or pasting a list of completed courses. Defer transcript file import.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: Both options work without a Cornell login and keep original transcripts out of Git, audit logs and model requests. A addresses the request for a file upload. B takes less implementation work.

[Answer]: A

The purpose is to identify completed courses. Extract course identifiers locally and ask the user to confirm them.

## Question 4: Meaning of historical user data

Which historical data should the first release use to adjust default preferences?

A) Use only the student's own preferences or selections when they explicitly save them locally. New students receive editable default weights.

B) Collect and use behavior from multiple students. Design the associated data handling and privacy controls for the first release.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: A. A verified dataset of behavior across users is unavailable.

[Answer]: A

## Question 5: Proposed stack and model

The proposal uses Python 3.12, Streamlit for the interface, FastAPI for the service, OR-Tools for scheduling, SQLite for local storage, and the OpenAI API's `gpt-4.1-mini` for requirements extraction and explanations. Should this be the baseline?

A) Adopt the proposal. Confirm the API budget and responsible team member during Construction before the first paid request. Connecting the model can wait.

B) Ask the agent to propose a simpler alternative and explain its tradeoffs before the team decides.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: A retains the existing technical documents. This decision covers the plan. API availability and paid use require separate checks. Keep API keys out of responses.

[Answer]: A

## Question 6: Review sources in the first release

How should the product use Rate My Professors and Reddit reviews? Cite the source for each item and label missing reviews as unavailable. Present faculty research separately from teaching reviews.

A) Support sourced, curated or user-provided excerpts and links. Automated collection is optional.

B) Require automatic review lookup or retrieval in the first release. Verify a usable method and provide a clear fallback or missing-data label when access fails.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: A keeps the proposed sources and reduces the demo's dependence on external integrations.

[Answer]: A

Use permitted curated or user-supplied material and source links. Users may open public source links in their browser. Automated collection is outside the committed MVP scope.

## Question 7: Team meeting frequency

The team shares operation and review, and meets in person during, before and after class. What schedule should the collaboration plan in the README record?

A) Two meetings a week, about 60 minutes each, plus short conversations before and after class.

B) One meeting a week, about 60 minutes, plus short conversations before and after class.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: A matches the original draft and was still awaiting confirmation. The team can choose X for a different schedule. One person operates the agent at a time within a shared workflow. The operator may rotate.

[Answer]: A

## Question 8: Security Baseline extension

Should the team enable the additional AI-DLC Security Baseline extension? The key handling, input validation and local privacy requirements in the technical environment apply either way.

A) Enable all applicable SECURITY rules as blocking checks.

B) Use the local prototype's baseline security requirements and leave the extra extension disabled.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: B keeps the course prototype focused on its existing security requirements.

[Answer]: B

## Question 9: Resiliency Baseline extension

Should the team enable the extra resiliency design extension? It provides guidance on failure isolation, recovery, observability and high availability. The extension provides no certification.

A) Enable the baseline as design guidance and assess which items apply.

B) Leave the extra baseline disabled. Retain timeouts, error handling and a local demo fallback.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: B. The course accepts a local product without production high availability.

[Answer]: B

## Question 10: Property-Based Testing extension

Should the team use the Property-Based Testing extension? One example is generating small timetables to check that meetings never overlap and credit totals meet the stated bounds. This choice will shape the later test design. Application testing follows during Construction.

A) Enable all applicable property-based testing rules.

B) Enable the extension partially for pure functions and serialization round trips.

C) Leave the extra extension disabled. Retain scenario tests and exhaustive checks on small cases.

X) Other. Explain after `[Answer]:`.

Recommendation at the time: B suits deterministic logic such as conflict checks and weighting. Schedule feasibility still requires independent validation.

[Answer]: B

## Next review stage

The team submitted all 10 choices in chat. The team confirmed the Vision and Technical Environment and approved the [requirements](requirements.md). The audit log records the approval. The next stage is User Stories.
