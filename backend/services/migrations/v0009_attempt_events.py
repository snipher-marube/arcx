"""Attempts ready for sync (PR-06): which device, session and step each answer came
from, and attempts become append-only. `attempts.misconception` already holds the
checker's misconception id, so it is kept as is."""

import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    for column, kind in [
        ("device_id", "TEXT"),  # random id the browser keeps (lib/device.js)
        ("session_id", "TEXT"),  # random id per page load
        ("seq", "INTEGER"),  # the device's own counter: one answer, one number
        ("pack_version", "TEXT"),  # content pack the problem came from (PR-22)
    ]:
        conn.execute(f"ALTER TABLE attempts ADD COLUMN {column} {kind}")
    # The same answer sent twice (a replay after a dropped connection) is saved once.
    conn.execute("CREATE UNIQUE INDEX attempts_device_seq ON attempts(device_id, seq)")
    conn.execute(
        """CREATE TRIGGER attempts_append_only BEFORE UPDATE ON attempts
           BEGIN SELECT RAISE(ABORT, 'attempts are append-only'); END"""
    )
