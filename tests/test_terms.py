import json

import pytest

from coursecompass.data import catalog, store


def test_term_directory_normalizes_sorts_and_uses_previous_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path))
    rows = [{"slug": s} for s in ["FA25", "SU26", "WI27", "FA26", "SP27", "WI27", "TBD", None]]
    reads = []

    async def download(path, params, deadline):
        reads.append(path)
        return json.dumps({"status": "success", "data": {"rosters": rows}}).encode()

    monkeypatch.setattr(catalog, "_download", download)
    expected = ["SP27", "WI27", "FA26", "SU26", "FA25"]
    assert catalog.published_terms() == expected
    assert catalog.published_terms() == expected
    assert reads == ["/config/rosters.json"]
    store.put("terms-v1", {"rosters": rows})
    assert catalog.published_terms() == expected
    assert len(reads) == 1


def test_empty_cornell_term_directory_is_not_cached(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSECOMPASS_DATA_DIR", str(tmp_path))

    async def download(*args):
        return b'{"status":"success","data":{"rosters":[]}}'

    monkeypatch.setattr(catalog, "_download", download)
    with pytest.raises(ValueError):
        catalog.published_terms()
    assert store.cached("terms-v1") is None
