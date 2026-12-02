import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from coursecompass.api.main import PREFIX, app
from coursecompass.data import catalog, store

PATH = PREFIX + "/subjects"


def test_directory_uses_formal_names_and_caches_per_term(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path))
    calls = []

    async def download(path, params, deadline):
        assert path == "/config/subjects.json"
        calls.append(params)
        subjects = [{"value": "CS", "descr": "Computer Science"}]
        if params["roster"] == "SP27":
            subjects.insert(0, {"value": "INFO", "descr": "Info Sci", "descrformal": "Information Science"})
        return json.dumps({"status": "success", "data": {"subjects": subjects}}).encode()

    monkeypatch.setattr(catalog, "_download", download)
    client = TestClient(app)
    spring = client.get(PATH, params={"term": "SP27"}).json()
    assert spring == {
        "subjects": [
            {"code": "CS", "name": "Computer Science"},
            {"code": "INFO", "name": "Information Science"},
        ],
        "source": "live",
        "stale": False,
    }
    assert client.get(PATH, params={"term": "SP27"}).json() == {**spring, "source": "cached"}
    winter = client.get(PATH, params={"term": "WI24"}).json()
    assert winter["subjects"] == spring["subjects"][:1]
    assert calls == [{"roster": "SP27"}, {"roster": "WI24"}]
    assert client.get(PATH, params={"term": "SEPTEMBER"}).status_code == 422
    assert len(calls) == 2


@pytest.mark.parametrize(
    "bad_payload",
    [
        b"[]",
        b'{"status":"error"}',
        b'{"status":"success","data":{"subjects":[{"value":"CS","descr":"Computer Science"},{}]}}',
    ],
)
def test_directory_preserves_stale_good_copy_after_bad_reply(monkeypatch, bad_payload):
    stamp = (datetime.now(UTC) - timedelta(days=2)).isoformat()
    prior = {"subjects": [{"code": "INFO", "name": "Information Science"}]}
    old_key = "subjects-v1:SP27"
    monkeypatch.setattr(store, "cached", lambda key: (prior, stamp) if key == old_key else None)
    monkeypatch.setattr(store, "put", lambda *args: pytest.fail("malformed directory entered cache"))

    async def broken(*args):
        return bad_payload

    monkeypatch.setattr(catalog, "_download", broken)
    client = TestClient(app)
    assert client.get(PATH, params={"term": "SP27"}).json() == {**prior, "source": "cached", "stale": True}
    assert client.get(PATH, params={"term": "FA26"}).status_code == 503
