"""The grown-ups PINs for hub mode (see docs/SETUP.md).

Two roles, each with its own PIN, so nobody sees screens they don't need:

- **hub** (`ARCX_ADMIN_PIN`, whoever runs the hub): content packs, hub health, the
  county export, school usage and app updates.
- **teacher** (`ARCX_TEACHER_PIN`): class progress, the plan and report, assessments,
  re-running placement, resetting or deleting learners.

With only `ARCX_ADMIN_PIN` set, it opens everything, as before teacher PINs. A grown-up
types a PIN once and gets a short-lived signed token naming its role, so a child on the
hub's Wi-Fi can't open either. Standard library only: the token is
"<role>.<expiry>.<HMAC-SHA256 of role and expiry>".
"""

import functools
import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

Role = Literal["teacher", "hub"]
ROLES: tuple[Role, ...] = ("teacher", "hub")

# A school day: a teacher unlocks once in the morning.
TOKEN_SECONDS = 8 * 60 * 60
# Wrong PINs allowed in a row from one device before it must wait LOCK_SECONDS.
MAX_WRONG = 5
LOCK_SECONDS = 60


def _secret() -> bytes:
    """The key tokens are signed with, kept next to the database (owner-only), so a
    restart (power cut, update, watchdog) doesn't sign every child out mid-lesson."""
    # Imported here: launcher.py imports this module before it sets DATABASE_PATH, and
    # settings are read when `config` is first imported.
    from config import settings

    return _load_secret(settings.DATABASE_PATH.parent / "token.key")


@functools.cache
def _load_secret(path: Path) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return bytes.fromhex(path.read_text().strip())
    key = secrets.token_bytes(32)
    with os.fdopen(fd, "w") as f:
        f.write(key.hex() + "\n")
    return key


def _sign(payload: str, secret: bytes) -> str:
    return hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()


def issue_token(role: Role = "hub", now: float | None = None, secret: bytes | None = None) -> str:
    expires = int((time.time() if now is None else now) + TOKEN_SECONDS)
    payload = f"{role}.{expires}"
    return f"{payload}.{_sign(payload, secret or _secret())}"


def token_role(token: str, now: float | None = None, secret: bytes | None = None) -> Role | None:
    """The role a valid, unexpired token was issued for; None for any other token."""
    role, _, rest = token.partition(".")
    expires, _, signature = rest.partition(".")
    if role not in ROLES or not expires.isdigit():
        return None
    if not hmac.compare_digest(signature, _sign(f"{role}.{expires}", secret or _secret())):
        return None
    return role if (time.time() if now is None else now) < int(expires) else None  # type: ignore[return-value]


def token_valid(token: str, now: float | None = None, secret: bytes | None = None) -> bool:
    return token_role(token, now, secret) is not None


def opens(role: Role, teacher_pin_set: bool) -> list[Role]:
    """What a role's token opens. Without a teacher PIN, the hub PIN opens everything."""
    return list(ROLES) if role == "hub" and not teacher_pin_set else [role]


def pin_role(given: str, admin_pin: str, teacher_pin: str | None) -> Role | None:
    """Which role this PIN unlocks, or None when it is wrong."""
    if pin_matches(given, admin_pin):
        return "hub"
    if teacher_pin is not None and pin_matches(given, teacher_pin):
        return "teacher"
    return None


def lan_refusal(host: str, has_pin: bool) -> str | None:
    """Why the app must not listen on the network, or None when it may. `has_pin`:
    ARCX_ADMIN_PIN is set, or a hub PIN was chosen in the app."""
    if host == "127.0.0.1" or has_pin:
        return None
    return (
        f"ARCX_HOST={host} lets other devices connect, so a grown-ups PIN is needed first: "
        "without one, any child on the Wi-Fi could open class progress or delete learners. "
        "Choose one in ARCx (For teachers and parents) or set ARCX_ADMIN_PIN (4 to 8 "
        "digits), and start again. See docs/SETUP.md."
    )


def pin_matches(given: str, pin: str) -> bool:
    return hmac.compare_digest(given.encode(), pin.encode())


@dataclass
class WrongPinLimiter:
    """Counts wrong PINs per device (client address) and locks it out for a while."""

    wrong: dict[str, int] = field(default_factory=dict)
    locked_until: dict[str, float] = field(default_factory=dict)

    def wait_seconds(self, client: str, now: float | None = None) -> int:
        """Seconds this device must wait before trying again (0 = it may try now)."""
        left = self.locked_until.get(client, 0) - (time.time() if now is None else now)
        return max(0, int(left + 0.999))

    def record(self, client: str, ok: bool, now: float | None = None) -> None:
        if ok:
            self.wrong.pop(client, None)
            return
        self.wrong[client] = self.wrong.get(client, 0) + 1
        if self.wrong[client] >= MAX_WRONG:
            self.wrong.pop(client)
            self.locked_until[client] = (time.time() if now is None else now) + LOCK_SECONDS


# shortcut: kept in memory, so a restart clears lockouts; fine for one hub process.
limiter = WrongPinLimiter()
