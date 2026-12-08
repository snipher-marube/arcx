"""The grown-ups PIN for hub mode (see docs/SETUP.md).

When a PIN is set, a teacher types it once and gets a short-lived signed token.
Pages and actions for teachers and parents (class progress, deleting learners)
need that token, so a child on the hub's Wi-Fi can't open them. Standard library
only: the token is "<expiry>.<HMAC-SHA256 of the expiry>".
"""

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass, field

# A school day: a teacher unlocks once in the morning.
TOKEN_SECONDS = 8 * 60 * 60
# Wrong PINs allowed in a row from one device before it must wait LOCK_SECONDS.
MAX_WRONG = 5
LOCK_SECONDS = 60

# New on every start, so restarting the hub signs everyone out.
_SECRET = secrets.token_bytes(32)


def _sign(expires: int, secret: bytes) -> str:
    return hmac.new(secret, str(expires).encode(), hashlib.sha256).hexdigest()


def issue_token(now: float | None = None, secret: bytes = _SECRET) -> str:
    expires = int((time.time() if now is None else now) + TOKEN_SECONDS)
    return f"{expires}.{_sign(expires, secret)}"


def token_valid(token: str, now: float | None = None, secret: bytes = _SECRET) -> bool:
    expires, _, signature = token.partition(".")
    if not expires.isdigit() or not hmac.compare_digest(signature, _sign(int(expires), secret)):
        return False
    return (time.time() if now is None else now) < int(expires)


def lan_refusal(host: str, pin: str | None) -> str | None:
    """Why the app must not listen on the network, or None when it may."""
    if host == "127.0.0.1" or pin is not None:
        return None
    return (
        f"ARCX_HOST={host} lets other devices connect, so a grown-ups PIN is needed first: "
        "without one, any child on the Wi-Fi could open class progress or delete learners. "
        "Set ARCX_ADMIN_PIN (4 to 8 digits) and start again. See docs/SETUP.md."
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
