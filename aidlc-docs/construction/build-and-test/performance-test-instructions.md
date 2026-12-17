# Local response and search limits

Start the [application](build-instructions.md). Run this command in a second terminal in the project root. Change port 8000 to the launcher's API port if necessary. The test uses a separate synthetic session per iteration and no external provider. It discards one warm-up, times five complete HTTP round trips for each endpoint, and verifies the confirmed swap. The slowest measured recommendation must be under eight seconds and the slowest preview under two seconds.

```sh
uv run --locked python - <<'PY'
from time import perf_counter
import httpx

def post(client, route, state=None, **body):
    if state is not None:
        body.update(session_id=state["session_id"], revision=state["revision"])
    result = client.post(route, json=body)
    result.raise_for_status()
    return result.json()

with httpx.Client(base_url="http://127.0.0.1:8000/api/v1/", timeout=10, trust_env=False) as client:
    for i in range(6):
        start = post(client, "sessions")
        assert len(start["snapshot"]["courses"]) == 4
        profile = dict(start["draft"], pins=["DEMO 101"], blocked=[dict(days=[4], start=0, end=1440)])
        ready = post(client, "preferences/confirm", start, profile=profile)
        t0 = perf_counter()
        week = post(client, "schedules/recommend", ready)
        t1 = perf_counter()
        view = post(client, "schedules/edits/preview", week, course_id="DEMO 315")
        t2 = perf_counter()
        assert view["pending"]["outgoing_id"] == "DEMO 210" and not view["pending"]["errors"]
        updated = post(client, "schedules/changes/" + view["pending"]["id"] + "/confirm", view)
        assert {p["course_id"] for p in updated["schedule"]["picks"]} == {"DEMO 101", "DEMO 240", "DEMO 315"}
        if i:
            print(i, "recommend ms", round((t1-t0)*1000, 2), "preview ms", round((t2-t1)*1000, 2))
            assert t1-t0 < 8 and t2-t1 < 2
PY
```

Measure startup separately from launcher invocation until the UI root and API schema respond and `/_stcore/health` returns `ok`. Browser paint time, roster retrieval and hosted inference are outside the four-course timing sample. This is a single-student laptop workload.

For the bounded search regressions, run the following command.

```sh
uv run --locked pytest -q tests/test_engine.py -k 'budget or shortfall'
```

A truncated or timed-out search must report its limit. Only a proven shortfall may display a verified maximum. The diagnostic search retains the upper credit bound.
