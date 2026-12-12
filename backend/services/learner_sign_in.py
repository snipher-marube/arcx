"""Learners sign in with their card and 3 secret pictures (no reading or typing).

The teacher sees and prints each child's pictures, and can give new ones, so they are
stored as they are, not hashed: 12 pictures, 3 taps (1,728 sequences) is no password,
only enough to stop one child opening another's card. Wrong guesses lock that
device out of that card for a minute (hub_pin.WrongPinLimiter), and the learners'
data never leaves the hub.

Signing in gives a token, "learner.<public_id>.<expiry>.<sig>", signed like the
grown-ups' (hub_pin.py). Every request that names a learner needs that learner's
token or a grown-up's (dependencies.learner_pk).
"""

from __future__ import annotations

import hmac
import secrets
import time

from services import hub_pin

# Kept in step with PICTURES in frontend/src/lib/api.js.
PICTURES = (
    "sun", "star", "tree", "flower", "fish", "bird",
    "ball", "drum", "cup", "car", "house", "banana",
)  # fmt: skip
COUNT = 3


def random_pictures() -> str:
    return ",".join(secrets.choice(PICTURES) for _ in range(COUNT))


def matches(given: list[str], stored: str) -> bool:
    return hmac.compare_digest(",".join(given), stored)


def issue_token(public_id: str, now: float | None = None) -> str:
    expires = int((time.time() if now is None else now) + hub_pin.TOKEN_SECONDS)
    payload = f"learner.{public_id}.{expires}"
    return f"{payload}.{hub_pin._sign(payload, hub_pin._secret())}"


def token_learner(token: str, now: float | None = None) -> str | None:
    """The public_id a valid, unexpired learner token was issued for; None otherwise."""
    kind, public_id, expires, signature = (token.split(".") + ["", "", "", ""])[:4]
    if kind != "learner" or not expires.isdigit():
        return None
    payload = f"learner.{public_id}.{expires}"
    if not hmac.compare_digest(signature, hub_pin._sign(payload, hub_pin._secret())):
        return None
    return public_id if (time.time() if now is None else now) < int(expires) else None


# shortcut: in memory, like the grown-ups' lockout: a restart clears it.
limiter = hub_pin.WrongPinLimiter()


def forget_tries(public_id: str) -> None:
    """New pictures: the card's wrong tries and wait no longer count, on any device."""
    for counts in (limiter.wrong, limiter.locked_until):
        for key in [k for k in counts if k.endswith(f":{public_id}")]:
            del counts[key]
