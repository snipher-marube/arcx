"""Problems taken home in a batch (PR-32) are marked, so a skill doesn't show as
practised until the child answers them."""

import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute("ALTER TABLE problems ADD COLUMN home INTEGER NOT NULL DEFAULT 0")
