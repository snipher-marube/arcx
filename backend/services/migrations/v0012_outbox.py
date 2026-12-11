"""Outbox (PR-24): summaries waiting to leave the hub, written by services/aggregates.py.

One row per summary (`kind`, `ref`); a changed summary replaces its row and is marked
not yet exported. Payloads never hold names, nicknames or learner ids.
"""

import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE outbox (
               id           INTEGER PRIMARY KEY,
               kind         TEXT NOT NULL,     -- e.g. class-week
               ref          TEXT NOT NULL,     -- which one, e.g. 3/2027-01-11
               payload      TEXT NOT NULL,     -- JSON
               created_at   TEXT NOT NULL,
               exported_at  TEXT,              -- NULL until exported (PR-25)
               UNIQUE (kind, ref)
           )"""
    )
