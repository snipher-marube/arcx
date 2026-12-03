"""Local SQLite database for learners, problems and answers.

Everything stays in one file on the device (DATABASE_PATH). Nothing is ever sent
anywhere. See the data and privacy rules in docs/CHILD_SAFETY.md.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

SCHEMA_VERSION = 6

SCHEMA = """
CREATE TABLE IF NOT EXISTS learners (
    id          INTEGER PRIMARY KEY,
    nickname    TEXT NOT NULL UNIQUE COLLATE NOCASE,
    avatar      TEXT,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS problems (
    id          TEXT PRIMARY KEY,
    -- learner_id is NULL for practice without a learner
    learner_id  INTEGER REFERENCES learners(id) ON DELETE CASCADE,
    skill_id    TEXT NOT NULL,
    kind        TEXT NOT NULL,
    question    TEXT NOT NULL,
    operands    TEXT NOT NULL,   -- JSON list of integers
    answer      INTEGER NOT NULL,  -- for choice problems: the position of the right choice
    seed        INTEGER NOT NULL,
    solved      INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    choices     TEXT             -- JSON list of words to tap, or NULL (version 6)
);
CREATE INDEX IF NOT EXISTS problems_learner_skill ON problems(learner_id, skill_id);

CREATE TABLE IF NOT EXISTS attempts (
    id             INTEGER PRIMARY KEY,
    problem_id     TEXT NOT NULL REFERENCES problems(id) ON DELETE CASCADE,
    given          INTEGER NOT NULL,
    correct        INTEGER NOT NULL,
    misconception  TEXT,
    created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS attempts_problem ON attempts(problem_id);

-- Placement checks (added in schema version 2). Their problems are kept apart from
-- normal practice, so they don't count towards the mastery rule.
CREATE TABLE IF NOT EXISTS placements (
    id            INTEGER PRIMARY KEY,
    learner_id    INTEGER NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    started_at    TEXT NOT NULL,
    finished_at   TEXT,            -- NULL while the check is still running
    stop_reason   TEXT,
    known_skills  TEXT,            -- JSON list of skill ids, set when finished
    undecided_skills TEXT          -- JSON list: skills the check didn't reach (version 5)
);
CREATE INDEX IF NOT EXISTS placements_learner ON placements(learner_id);

CREATE TABLE IF NOT EXISTS placement_problems (
    problem_id    TEXT PRIMARY KEY REFERENCES problems(id) ON DELETE CASCADE,
    placement_id  INTEGER NOT NULL REFERENCES placements(id) ON DELETE CASCADE,
    position      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS placement_problems_placement ON placement_problems(placement_id);

-- Word problems written ahead of time by the AI model (added in schema version 3).
-- The sum and answer come from the problem generator; the story passed the checks in
-- services/word_problems.py. Written in the background, because the model is too slow
-- for a child to wait for.
CREATE TABLE IF NOT EXISTS stories (
    id          INTEGER PRIMARY KEY,
    skill_id    TEXT NOT NULL,
    kind        TEXT NOT NULL,
    operands    TEXT NOT NULL,   -- JSON list of integers
    answer      INTEGER NOT NULL,
    story       TEXT NOT NULL,
    model       TEXT NOT NULL,   -- which model wrote it
    times_used  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS stories_skill ON stories(skill_id);

-- Short feedback lines written ahead of time by the AI model (added in schema version 4),
-- checked in services/feedback_lines.py. `situation` is first-try, after-trying or not-yet.
CREATE TABLE IF NOT EXISTS feedback_lines (
    id          INTEGER PRIMARY KEY,
    situation   TEXT NOT NULL,
    line        TEXT NOT NULL,
    model       TEXT NOT NULL,
    times_used  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    UNIQUE (situation, line)
);
"""


def now() -> str:
    """Current time in UTC, as an ISO string."""
    return datetime.now(UTC).isoformat(timespec="seconds")


# Columns added to existing tables after their first version: (table, column, type).
# CREATE TABLE IF NOT EXISTS doesn't add them to a database made by an older version.
_ADDED_COLUMNS = [
    ("placements", "undecided_skills", "TEXT"),
    ("problems", "choices", "TEXT"),
]


def _add_missing_columns(conn: sqlite3.Connection) -> None:
    for table, column, kind in _ADDED_COLUMNS:
        columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        if column not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    def init(self) -> None:
        """Create the file and tables if they don't exist yet. Safe to run every startup."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA)
            _add_missing_columns(conn)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """A connection that commits on success and rolls back on error."""
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()
