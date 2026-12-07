# Bounded search verification

The existing solver time and package bounds remain in use. Run the search-limit and credit-shortfall regressions before release.

```sh
uv run --locked pytest -q tests/test_engine.py -k 'budget or shortfall'
```

Check that bounded or truncated searches report their limit instead of asserting an unproven credit maximum. An exhaustive load or latency benchmark is outside this local follow-up.
