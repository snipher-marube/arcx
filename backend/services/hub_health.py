"""How the hub is doing (PR-31), for the grown-ups' Hub health screen: version, active
packs, storage, how long it has run, battery, and the last county export."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from services.db import Database

STARTED_AT = datetime.now(UTC)
POWER = Path("/sys/class/power_supply")


@dataclass(frozen=True)
class Storage:
    free_bytes: int
    total_bytes: int
    database_bytes: int  # the learner database, with its write-ahead log


@dataclass(frozen=True)
class Battery:
    percent: int
    charging: bool


def storage(database: Path) -> Storage:
    usage = shutil.disk_usage(database.parent)
    files = [database, database.with_name(database.name + "-wal")]
    return Storage(usage.free, usage.total, sum(f.stat().st_size for f in files if f.exists()))


def battery(root: Path = POWER) -> Battery | None:
    """The first battery Linux reports, or None (mains only, or not Linux).
    shortcut: Linux sysfs only; add Windows (GetSystemPowerStatus) if laptops on Windows
    serve as hubs on battery."""
    for supply in sorted(root.glob("*")):
        try:
            if (supply / "type").read_text().strip() != "Battery":
                continue
            percent = int((supply / "capacity").read_text())
            status = (supply / "status").read_text().strip()
        except (OSError, ValueError):
            continue
        return Battery(max(0, min(percent, 100)), status in ("Charging", "Full"))
    return None


def last_export(db: Database) -> str | None:
    with db.connect() as conn:
        return conn.execute("SELECT MAX(exported_at) FROM outbox").fetchone()[0]
