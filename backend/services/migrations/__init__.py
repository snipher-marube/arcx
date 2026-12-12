"""Ordered database migrations. `upgrade()` runs at every start (Database.init).

- `baseline.py` brings a new or older database to schema version 6 (v0.18.0).
- Each later change is a file named `vNNNN_what_it_does.py` (from `v0007_...`),
  imported and listed in `STEPS` below, with
  `def migrate(conn: sqlite3.Connection) -> None`. The number is the schema version
  the database has after it. Use `conn.execute` only: `executescript` commits, which
  would break the all-or-nothing rule below. Foreign keys are off while migrating, so
  a table can be rebuilt (create new, copy, drop old, rename).

All pending migrations run in one transaction: if any fails, the database is left
exactly as it was. Before migrating a database that has data, a copy is saved next to
it as `<name>.bak-<old version>`.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable
from pathlib import Path

from services.migrations import (
    baseline,
    v0007_schools_classes,
    v0008_learner_ids,
    v0009_attempt_events,
    v0010_learner_language,
    v0011_assessments,
    v0012_outbox,
    v0013_class_years,
    v0014_grown_up_pins,
    v0015_learner_pictures,
    v0016_home_problems,
)

Migration = Callable[[sqlite3.Connection], None]


# Imported by name, not found by searching the folder: the installed app (PyInstaller)
# has no folder to search, and leaves out modules it doesn't see imported. A test
# checks every file is here.
STEPS = (
    v0007_schools_classes,
    v0008_learner_ids,
    v0009_attempt_events,
    v0010_learner_language,
    v0011_assessments,
    v0012_outbox,
    v0013_class_years,
    v0014_grown_up_pins,
    v0015_learner_pictures,
    v0016_home_problems,
)


def _discover() -> list[tuple[int, Migration]]:
    found = []
    for step in STEPS:
        match = re.fullmatch(r"v(\d{4})_\w+", step.__name__.rsplit(".", 1)[1])
        found.append((int(match[1]), step.migrate))
    found.sort()
    numbers = [n for n, _ in found]
    expected = list(range(baseline.VERSION + 1, baseline.VERSION + 1 + len(found)))
    if numbers != expected:
        raise RuntimeError(f"Migrations must be numbered {expected}, found {numbers}")
    return found


MIGRATIONS = _discover()


def latest(migrations: list[tuple[int, Migration]] = MIGRATIONS) -> int:
    return migrations[-1][0] if migrations else baseline.VERSION


def upgrade(path: Path, migrations: list[tuple[int, Migration]] = MIGRATIONS) -> int:
    """Bring the database file up to the latest version. Returns that version."""
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)  # we BEGIN ourselves
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version >= latest(migrations):
            return version
        has_data = conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0] > 0
        if has_data:
            backup = sqlite3.connect(path.with_name(f"{path.name}.bak-{version}"))
            try:
                conn.backup(backup)
            finally:
                backup.close()
        if version < baseline.VERSION:
            baseline.apply(conn)
            version = baseline.VERSION
        pending = [(n, m) for n, m in migrations if n > version]
        if not pending:
            return version
        conn.execute("BEGIN IMMEDIATE")
        try:
            for _, migrate in pending:
                migrate(conn)
            conn.execute(f"PRAGMA user_version = {pending[-1][0]}")
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        return pending[-1][0]
    finally:
        conn.close()
