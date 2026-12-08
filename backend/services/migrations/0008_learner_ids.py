"""Stable learner ids (PR-05): a UUID and a short code per learner, and nicknames
unique per class instead of per hub. Rebuilds the learners table, because SQLite
can't drop the old UNIQUE(nickname) in place."""

import secrets
import sqlite3
import uuid

# As services/learners.py, copied so this migration never changes.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_learner_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE learners_new (
               id            INTEGER PRIMARY KEY,
               nickname      TEXT NOT NULL COLLATE NOCASE,
               avatar        TEXT,
               created_at    TEXT NOT NULL,
               class_id      INTEGER REFERENCES classes(id),
               public_id     TEXT NOT NULL UNIQUE,   -- UUID4, safe to share between devices
               learner_code  TEXT NOT NULL UNIQUE,   -- 6 characters, for signing in at home
               UNIQUE (class_id, nickname)
           )"""
    )
    codes: set[str] = set()
    for row in conn.execute("SELECT * FROM learners").fetchall():
        code = new_learner_code()
        while code in codes:
            code = new_learner_code()
        codes.add(code)
        conn.execute(
            "INSERT INTO learners_new VALUES (?, ?, ?, ?, ?, ?, ?)",
            (*row[:5], str(uuid.uuid4()), code),
        )
    conn.execute("DROP TABLE learners")
    conn.execute("ALTER TABLE learners_new RENAME TO learners")
    conn.execute("CREATE INDEX learners_class ON learners(class_id)")
