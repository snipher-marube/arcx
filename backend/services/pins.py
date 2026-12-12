"""Where the grown-ups PINs come from (services/hub_pin.py has the roles and tokens).

A PIN is always needed for the grown-ups' screens, so a child never lands on them:

- **From settings** (`ARCX_ADMIN_PIN`, `ARCX_TEACHER_PIN`): hubs, which need one to start.
- **Chosen in the app** on first start, when settings have none: a home computer or a
  teacher's laptop. Stored hashed (PBKDF2-SHA256, salted) in `grown_up_pins`; only this
  computer itself may choose them (routers/hub.py). Settings, when set, win.

Forgotten PIN? On the computer, from backend/: `uv run python -m services.pins reset`,
then choose a new one in the app. Or set ARCX_ADMIN_PIN, which wins.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

from config import settings
from services import hub_pin
from services.db import Database, now

ITERATIONS = 200_000
_PIN = re.compile(r"^\d{4,8}$")


class PinError(Exception):
    pass


def _hash(pin: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, ITERATIONS).hex()


def _stored(db: Database) -> dict[str, tuple[str, str]]:
    with db.connect() as conn:
        return {
            r["role"]: (r["salt"], r["hash"]) for r in conn.execute("SELECT * FROM grown_up_pins")
        }


def needs_setup(db: Database) -> bool:
    """No PIN yet: the first grown-up to open their screens on this computer chooses one."""
    return settings.ARCX_ADMIN_PIN is None and "hub" not in _stored(db)


def teacher_pin_set(db: Database) -> bool:
    if settings.ARCX_ADMIN_PIN is not None:
        return settings.ARCX_TEACHER_PIN is not None
    return "teacher" in _stored(db)


def role_for(db: Database, given: str) -> hub_pin.Role | None:
    """Which role this PIN unlocks, or None when it is wrong."""
    if settings.ARCX_ADMIN_PIN is not None:
        return hub_pin.pin_role(given, settings.ARCX_ADMIN_PIN, settings.ARCX_TEACHER_PIN)
    for role, (salt, digest) in _stored(db).items():
        if hmac.compare_digest(_hash(given, bytes.fromhex(salt)), digest):
            return role  # type: ignore[return-value]
    return None


def setup(db: Database, hub: str, teacher: str | None = None) -> None:
    """Choose the PINs, once. Raises PinError when they're set already or not allowed."""
    if not needs_setup(db):
        raise PinError("A grown-ups PIN is set already.")
    for pin in (hub, teacher):
        if pin is not None and not _PIN.match(pin):
            raise PinError("A PIN is 4 to 8 digits.")
    if teacher is not None and teacher == hub:
        raise PinError("The teachers' PIN must be different.")
    with db.connect() as conn:
        for role, pin in (("hub", hub), ("teacher", teacher)):
            if pin is not None:
                salt = secrets.token_bytes(16)
                conn.execute(
                    "INSERT INTO grown_up_pins (role, salt, hash, set_at) VALUES (?, ?, ?, ?)",
                    (role, salt.hex(), _hash(pin, salt), now()),
                )


def reset(db: Database) -> int:
    """Forget the PINs chosen in the app (not those in settings). Returns how many."""
    with db.connect() as conn:
        return conn.execute("DELETE FROM grown_up_pins").rowcount


def main() -> int:
    import sys

    from dependencies import get_db

    if sys.argv[1:] != ["reset"]:
        print("Usage: python -m services.pins reset")
        return 2
    print(f"Forgot {reset(get_db())} PINs. Choose a new one under Grown-ups in the app.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
