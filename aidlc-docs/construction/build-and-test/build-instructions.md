# Build and run CourseCompass 0.10.2

The single unit runs from source. Git, [uv](https://docs.astral.sh/uv/getting-started/installation/) and a browser are sufficient on a new laptop. The verified Mac used Python 3.12.16 and uv 0.13.17. All direct dependencies and development tools are declared in [pyproject.toml](../../../pyproject.toml). The [lockfile](../../../uv.lock) pins the resolved environment.

## Fresh checkout

```sh
git clone https://github.com/ZengziXU-design/INFO5940-project.git
cd INFO5940-project
uv python install 3.12
uv sync --locked
uv run --locked python scripts/run_local.py
```

The sync creates a local `.venv`. Installation on an uncached machine and the first Cornell term request require network access. The launcher starts FastAPI and Streamlit on loopback. Use the printed URL. A normal first launch uses API port 8000 and UI port 8501. The browser should show CourseCompass, and the API's `/openapi.json` should report version 0.10.2.

## Settings and recovery

- Follow the [credential instructions](../../../README.md#connecting-a-teammate) for the class gateway or a personal OpenAI key. Use the existing private helper only when your course key is in your own Codespace. The model-free tests require neither an account nor a key.
- If an older version is running, use the address from the new launcher. To choose unused ports explicitly, append `--api-port 19146 --ui-port 19147 --no-browser` and open the printed URL.
- If dependency sync fails, verify Python 3.12, connectivity, and the checkout containing both project files. Retry `uv sync --locked` without updating the lock.
- If Cornell is unavailable, verify the term and cache date. Missing roster data limits the recommendations. The synthetic tests can still run once dependencies are installed.
- Press Control-C in the launch terminal to stop both services. Sessions are in memory. Public roster snapshots are stored under `~/.coursecompass/` or `COURSECOMPASS_DATA_DIR`.

Continue with the [automated suite](unit-test-instructions.md), [integration cases](integration-test-instructions.md) and [performance checks](performance-test-instructions.md).
