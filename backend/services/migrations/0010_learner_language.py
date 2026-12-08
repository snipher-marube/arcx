"""Each learner's language (PR-10): the words they read and hear. Everyone so far
learned in English, so existing learners get "en"."""

import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute("ALTER TABLE learners ADD COLUMN language TEXT NOT NULL DEFAULT 'en'")
