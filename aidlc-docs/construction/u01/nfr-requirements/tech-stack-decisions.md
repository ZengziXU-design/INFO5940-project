# U01 technology choices

[Inception technical baseline](../../../../docs/technical-environment.md) · [Quality targets](nfr-requirements.md)

| Boundary | Choice and consequence |
| --- | --- |
| Local execution | Python 3.12, uv, a committed lockfile when code is generated. One Streamlit UI and one FastAPI/Uvicorn process on loopback. No cloud deployment stages are needed for this topology. |
| Planning and correctness | Pydantic v2 for boundary objects, OR-Tools CP-SAT for bounded search, independent deterministic checks for feasibility and exact-credit validation. Set an internal solver budget below the end-to-end API target. |
| Data and storage | httpx retrieves Cornell data for one term at a time. SQLite caches dated course snapshots and explicitly saved local preferences. pypdf extracts text locally. Keep raw transcripts and keys outside persisted data. |
| Inference | OpenAI Python SDK with the planned gpt-4.1-mini model and validated structured outputs. The key is supplied locally. The team confirms the budget and owner before its first paid call. The deterministic mock and grounded templated explanation support an offline classroom exercise. |
| Verification | pytest, FastAPI TestClient, Hypothesis and Ruff. PBT-09 selects Hypothesis. Test pure overlap, credit, scoring and serialization properties using domain inputs and shrinking. For the local HTTP startup test, launch the actual processes and check the responses on the configured ports. |

On December 2 the driver's Mac ran Python 3.12.16, with uv 0.13.12 and a project-specific external virtual environment. The environment check exercised FastAPI and Streamlit's own framework endpoints, SQLite and a small OR-Tools solve. This establishes tool availability. Product acceptance uses the generated app and its own routes. The hosted model still requires confirmed access and a live check.
