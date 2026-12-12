"""The county's database: which hubs it trusts, and their class summaries.

- `hubs`: a hub's public key (from its export screen) and the school it serves. Only
  files signed by a registered hub are imported.
- `imports`: each file imported, by its SHA-256 (the export id), so a file imported
  again changes nothing.
- `summaries`: one row per (hub, kind, ref). A hub re-exports a summary when it
  changes (a learner deleted, say); the newer file's version replaces the old one.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS hubs (
    key       TEXT PRIMARY KEY,   -- base64 Ed25519 public key
    school    TEXT NOT NULL,
    added_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS imports (
    id           TEXT PRIMARY KEY,   -- SHA-256 of the file
    hub          TEXT NOT NULL REFERENCES hubs(key),
    created_at   TEXT NOT NULL,      -- when the hub made it
    imported_at  TEXT NOT NULL,
    summaries    INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS summaries (
    hub         TEXT NOT NULL REFERENCES hubs(key),
    kind        TEXT NOT NULL,
    ref         TEXT NOT NULL,
    payload     TEXT NOT NULL,       -- JSON, as the hub made it
    created_at  TEXT NOT NULL,       -- when the hub made the file it came in
    PRIMARY KEY (hub, kind, ref)
);
"""


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Commits on success, rolls back on error: an import is all or nothing."""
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

    def add_hub(self, key: str, school: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO hubs (key, school, added_at) VALUES (?, ?, ?)
                   ON CONFLICT (key) DO UPDATE SET school = excluded.school""",
                (key, school, now()),
            )

    def hubs(self) -> dict[str, str]:
        with self.connect() as conn:
            return {r["key"]: r["school"] for r in conn.execute("SELECT key, school FROM hubs")}
