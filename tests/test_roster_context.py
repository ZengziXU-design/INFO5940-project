from contextlib import nullcontext
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
from hypothesis import given
from hypothesis import strategies as st
from streamlit.testing.v1 import AppTest

from coursecompass.ui import app
from coursecompass.ui.board import display_credits


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("12.0", "12"),
        ("15.50", "15.5"),
        (4, "4"),
        ("1–4", "1–4"),
        ("0.0", "0"),
    ],
)
def test_credit_labels_drop_redundant_decimal_places(value, expected):
    assert display_credits(value) == expected


@pytest.mark.parametrize(
    ("term", "subjects", "expected"),
    [
        ("FA26", ["CS", "INFO"], ("FA26", ["CS", "INFO"])),
        ("sp27", ["info", "cs", "INFO"], ("SP27", ["INFO", "CS"])),
        ("anything", ["CS"], ("SP27", [])),
        ("FA26", ["NOT A CODE"], ("SP27", [])),
        ("FA26", ["CS", "INFO", "ECE", "CHEM", "PHYS"], ("SP27", [])),
    ],
)
def test_bookmark_validates_public_roster_scope(term, subjects, expected):
    assert app.bookmarked_scope(term, subjects) == expected


def test_fresh_session_uses_applied_term_and_subjects_from_bookmark(monkeypatch):
    starts = []

    def respond(method, url, **kwargs):
        req = httpx.Request(method, url)
        if url.endswith("/sessions"):
            starts.append(kwargs["json"])
        return httpx.Response(503, request=req)

    mock = MagicMock()
    mock.request.side_effect = respond
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(mock))
    screen = AppTest.from_file(str(Path(app.__file__)))
    screen.query_params.update({"lang": "es", "term": "FA26", "subject": ["CS", "INFO"]})
    screen.run()
    assert not screen.exception
    assert starts == [
        {"model_mode": "cornell", "source_mode": "live", "term": "FA26", "subjects": ["CS", "INFO"]}
    ]


@pytest.mark.parametrize("bookmark", [None, "SP99"])
def test_fresh_session_uses_latest_term_with_no_subject_presets(monkeypatch, bookmark):
    starts = []

    def respond(method, url, **kwargs):
        req = httpx.Request(method, url)
        if url.endswith("/capabilities"):
            data = {"cornell": {"ready": False, "configured": False, "reason": "not_configured"}}
        elif url.endswith("/terms"):
            data = {"terms": ["SU27", "SP27", "FA24"]}
        elif url.endswith("/subjects?term=SU27"):
            data = {"subjects": [{"code": "CHEM", "name": "Chemistry"}]}
        elif url.endswith("/sessions"):
            starts.append(kwargs["json"])
            return httpx.Response(503, request=req)
        else:
            raise AssertionError(url)
        return httpx.Response(200, json=data, request=req)

    mock = MagicMock()
    mock.request.side_effect = respond
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: nullcontext(mock))
    screen = AppTest.from_file(str(Path(app.__file__)))
    if bookmark:
        screen.query_params["term"] = bookmark
    screen.run()
    assert not screen.exception
    assert starts == [{"model_mode": "cornell", "source_mode": "live", "term": "SU27", "subjects": []}]
    assert screen.selectbox(key="term_choice").options[0] == "Summer 2027 (SU27)"
    assert all("SP99" not in label for label in screen.selectbox(key="term_choice").options)



@given(
    selected=st.lists(st.sampled_from(["CS", "INFO", "CHEM", "MATH"]), unique=True),
    offered=st.sets(st.sampled_from(["CS", "INFO", "CHEM", "MATH"])),
)
def test_term_changes_retain_only_explicitly_selected_available_subjects(selected, offered):
    directory = {"subjects": [{"code": code} for code in offered]}
    assert app.offered_subjects(selected, directory) == [code for code in selected if code in offered]
    assert app.offered_subjects(selected, None) == selected
