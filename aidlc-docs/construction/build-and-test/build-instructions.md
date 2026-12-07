# Build and run

Run these commands at the repository root with uv and network access to package indexes and Cornell Class Roster.

```sh
uv python install 3.12
uv sync --locked
uv run --locked python scripts/run_local.py
```

Open the local URL printed by the launcher. For live Cornell GPT-4o integration, provide the course credential to the launching process as `CORNELL_AI_API_KEY`. The local roster and timetable can be tested without the model.
