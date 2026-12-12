"""Letting tablets and phones connect (hub mode) from the app, with no settings to edit:
the hub admin's "Let tablets and phones connect" switch under This computer.

The switch saves `hub.env` next to the database. The desktop app (launcher.py) reads it
at start, before settings, so hub mode begins the next time ARCx opens. An ARCX_HOST the
user set themselves still wins. Hub mode needs a grown-ups PIN: ARCX_ADMIN_PIN, or one
chosen in the app.

No `config` import here: launcher.py imports this before it sets DATABASE_PATH, and
settings are read when `config` is first imported.
"""

import os
import socket
import sqlite3
from contextlib import closing
from pathlib import Path

NETWORK_HOST = "0.0.0.0"
_LINE = f"ARCX_HOST={NETWORK_HOST}"


def _file(database: Path) -> Path:
    return Path(database).parent / "hub.env"


def saved(database: Path) -> bool:
    """True when the switch is on: hub mode from the next start."""
    f = _file(database)
    return f.is_file() and f.read_text().strip() == _LINE


def save(database: Path, on: bool) -> None:
    f = _file(database)
    if on:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(_LINE + "\n")
    else:
        f.unlink(missing_ok=True)


def load(database: Path) -> None:
    """At start, before settings are read (launcher.py)."""
    if saved(database):
        os.environ.setdefault("ARCX_HOST", NETWORK_HOST)


def pin_chosen(database: Path) -> bool:
    """A hub PIN chosen in the app (services/pins.py). Safe before migrations."""
    try:
        with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as conn:
            return bool(conn.execute("SELECT 1 FROM grown_up_pins WHERE role = 'hub'").fetchone())
    except sqlite3.Error:
        return False


def lan_addresses() -> list[str]:
    """This computer's addresses on the local network, for other devices to type in."""
    found = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:  # picks the address of the default route; a UDP connect sends nothing
            s.connect(("10.255.255.255", 1))
            found.add(s.getsockname()[0])
        except OSError:
            pass
    try:
        found.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return sorted(a for a in found if not a.startswith("127."))
