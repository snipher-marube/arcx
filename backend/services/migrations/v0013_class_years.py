"""Every class has a school year (PR-28): learners are deleted when it ends. Classes
without one get the current year, as new classes do."""

import sqlite3

from config import settings
from services.review import today


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute("UPDATE classes SET year = ? WHERE year IS NULL", (today(settings.TIMEZONE).year,))
