# U01 technology choices

[Inception technical baseline](../../../../docs/technical-environment.md) · [Quality targets](nfr-requirements.md)

| Boundary | Choice and consequence |
| --- | --- |
| Local execution | Python 3.12, uv, a committed lockfile. One Streamlit UI and one FastAPI/Uvicorn process on loopback. No cloud deployment stages are needed for this topology. |
| Planning and correctness | Pydantic v2 for boundary objects, OR-Tools CP-SAT for bounded search, independent deterministic checks for feasibility and exact-credit validation. Set an internal solver budget below the end-to-end API target. |
| Data and storage | httpx retrieves one Cornell term with up to four subjects and separate official program references. SQLite holds public data caches and explicitly saved soft fields. The editor accepts manual IDs. The pypdf helper has no upload control. Keep transcript contents and model keys out of application data. |
| Inference | Cornell's course GPT-4o gateway is the default, directly or through a private Codespace helper. Personal OpenAI GPT-4.1 mini is optional. Validate preference patches and evidence indices locally. Scheduling, credit checks and summaries run locally. The deterministic parser supports offline tests. The team confirms the budget and owner before paid calls. |
| Verification | pytest, FastAPI TestClient, Hypothesis and Ruff. PBT-09 selects Hypothesis. Test pure overlap, credit, scoring and serialization properties using domain inputs and shrinking. For the local HTTP startup test, launch the actual processes and check the responses on the configured ports. |

On December 2 the driver's Mac ran Python 3.12.16, with uv 0.13.12 and a project-specific external virtual environment. The environment check exercised FastAPI and Streamlit's own framework endpoints, SQLite and a small OR-Tools solve. This establishes tool availability. Product acceptance uses the generated app and its own routes. At preflight, live access was still pending. Later Cornell GPT-4o runs are recorded in the [verification summary](../../build-and-test/build-and-test-summary.md).
