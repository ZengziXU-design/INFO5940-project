# Automated verification

Run from the repository root. The [local integration target](../../../Makefile) runs the locked install, Ruff and the complete suite, including the partial property-based tests. It stops on failure and prints the seed in the pytest command.

```sh
make ci
```

Without Make, use the same commands directly.

```sh
uv sync --locked
uv run --locked ruff check src scripts tests
uv run --locked pytest -q --hypothesis-seed=20261207
```

For statement coverage, run `uv run --locked pytest -q --hypothesis-seed=20261207 --cov=coursecompass --cov-report=term`. Output goes to the terminal. The local coverage data file is ignored. The [recorded run](build-and-test-summary.md) gives the test count and coverage for this release.

## What the tests establish

- Catalog and profile tests cover section pairing, unknown data, credit precision, scope and academic preferences. The agent tests use controlled responses to exercise extraction, validation, private credential handling and recovery.
- [Solver properties](../../../tests/test_engine.py) check overlap symmetry and adjacency, compare tiny catalogs with exhaustive enumeration, generate exact half-credit alternatives, and round-trip timetable summaries through JSON. Course factories construct valid packages, meetings and snapshots from bounded inputs.
- Course-number and subject properties vary academic levels and unique selections against available departments. API and UI scenarios test the confirmed state, edits, stale requests and inactive drafts.
- Partial PBT covers rules 02, 03, 07, 08 and 09 with Hypothesis. Shrinking is enabled. If a property fails, save the minimized example and seed, reproduce it with the same command and document the design impact before regenerating affected files. Do not discard a failure that disappears on retry.

The release uses the local integration target. No GitHub Actions run is claimed.
