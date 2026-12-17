.PHONY: ci

# Local integration gate. Run the complete suite, including all Hypothesis properties.
ci:
	uv sync --locked
	uv run --locked ruff check src scripts tests
	uv run --locked pytest -q --hypothesis-seed=20261207
