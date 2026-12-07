"""Small, local cache for roster responses and explicitly saved preference weights."""

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

DIMENSIONS = {"interest", "relevance", "teaching", "workload", "difficulty", "convenience"}


@contextmanager
def _db():
    root = Path(os.getenv("COURSECOMPASS_DATA_DIR", str(Path.home() / ".coursecompass")))
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    conn = sqlite3.connect(root / "local.sqlite3", timeout=3)
    try:
        with conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS cache (name TEXT PRIMARY KEY, value TEXT NOT NULL, updated TEXT NOT NULL)"
            )
            yield conn
    finally:
        conn.close()


def cached(name):
    with _db() as conn:
        row = conn.execute("SELECT value, updated FROM cache WHERE name = ?", (name,)).fetchone()
    return (json.loads(row[0]), row[1]) if row else None


def put(name, value):
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with _db() as conn:
        conn.execute(
            "INSERT INTO cache VALUES (?, ?, ?) ON CONFLICT(name) DO UPDATE SET value=excluded.value, updated=excluded.updated",
            (name, json.dumps(value, ensure_ascii=False), now),
        )
    return now


SOFT_FIELDS = {"weights", "interests", "goals", "optional_topics", "preferred_campus", "weekly_hours", "preferred_free_days"}
LEVEL_BOUNDS = {"course_level_min", "course_level_max"}


def soft_preference_fields(profile):
    return SOFT_FIELDS | LEVEL_BOUNDS if profile.course_level_mode == "prefer" else SOFT_FIELDS


def save_preferences(preferences: dict):
    from coursecompass.domain import Profile

    if set(preferences) == DIMENSIONS:
        preferences = {"weights": preferences}
    allowed = SOFT_FIELDS | LEVEL_BOUNDS
    if not preferences or set(preferences) - allowed:
        raise ValueError("Only soft preferences may be saved.")
    validated = Profile.model_validate(preferences)
    put("saved_preferences", validated.model_dump(mode="json", include=set(preferences)))


def load_preferences() -> dict | None:
    row = cached("saved_preferences")
    return row[0] if row else None
