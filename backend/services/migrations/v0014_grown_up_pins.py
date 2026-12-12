"""Grown-ups PINs chosen in the app (services/pins.py), stored hashed: a home computer
or a teacher's laptop gets a PIN on first start without editing settings."""

import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE grown_up_pins (
               role    TEXT PRIMARY KEY,   -- hub or teacher (services/hub_pin.py)
               salt    TEXT NOT NULL,      -- hex
               hash    TEXT NOT NULL,      -- PBKDF2-SHA256 of the PIN, hex
               set_at  TEXT NOT NULL
           )"""
    )
