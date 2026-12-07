# Unit tests

```sh
uv run --locked pytest -q --hypothesis-seed=20261207
uv run --locked ruff check src scripts tests
```

The Hypothesis seed reproduces the verification run. Record the seed in CI failure output and preserve any minimized reproducing example. The direction property verifies that unrelated credits cannot fill a shortfall and that a valid summary survives JSON serialization.
