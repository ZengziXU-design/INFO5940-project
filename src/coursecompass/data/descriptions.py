"""Cache translations of public roster text independently of any student's plan."""

from collections.abc import Callable
from concurrent.futures import Future
from hashlib import sha256
from sqlite3 import Error as SQLiteError
from threading import Lock

from coursecompass.data import store

_guard = Lock()
_inflight: dict[str, Future[str | None]] = {}


def resolve(source: str, language: str, translate: Callable[[], str | None] | None) -> str | None:
    if not source or source.strip() in {"", "Official description unavailable."}:
        return None
    if language == "en":
        return source
    key = f"description-v1:{language}:{sha256(source.encode()).hexdigest()}"
    with _guard:
        pending = _inflight.get(key)
        if pending is None and translate is not None:
            _inflight[key] = Future()

    if pending is not None and translate is not None:
        try:
            return pending.result(timeout=30)
        except TimeoutError:
            return None

    result = None
    try:
        try:
            row = store.cached(key)
        except (SQLiteError, OSError, ValueError):
            row = None
        if row and isinstance(row[0], str) and row[0].strip():
            result = row[0]
        elif translate is not None:
            draft = translate()
            if isinstance(draft, str) and draft.strip() and draft.strip() != source.strip():
                result = draft.strip()
                try:
                    store.put(key, result)
                except (SQLiteError, OSError):
                    pass  # The translation can still be displayed for this request.
        return result
    finally:
        if translate is not None:
            with _guard:
                _inflight.pop(key).set_result(result)
