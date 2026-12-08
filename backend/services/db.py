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

from services import migrations


def now() -> str:
    """Current time in UTC, as an ISO string."""
    return datetime.now(UTC).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    def init(self) -> None:
        """Create the file and tables, or bring an older database up to date.

        Safe to run every startup. See services/migrations/.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        migrations.upgrade(self.path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """A connection that commits on success and rolls back on error."""
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        # FULL: a commit is on disk before the answer is acknowledged, so a power cut
        # never loses it. NORMAL (with WAL) survives a crash but not a power cut.
        conn.execute("PRAGMA synchronous = FULL")
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()
