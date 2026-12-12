"""Export the outbox for the county (PR-25): one signed, encrypted file.

Off unless ARCX_EXPORT is set and the county's public key is in
backend/exports/county_key.txt. The file is JSON:

    {"format": 1, "hub": <hub public key>, "signature": ..., "data": ...}

`data` is the summaries (services/aggregates.py) encrypted to the county's key
(a libsodium sealed box: only the county can read it). `signature` is the hub's
Ed25519 signature of `data`, so the county knows which hub sent it and that nothing
changed. Each summary keeps its (kind, ref), so the county stores (hub, kind, ref)
once however many times a file is imported.

The hub's signing key is made on first export, next to the database, readable by
this user only.
"""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from nacl.exceptions import BadSignatureError, CryptoError
from nacl.public import PrivateKey, PublicKey, SealedBox
from nacl.signing import SigningKey, VerifyKey

from config import settings
from services import aggregates, packs
from services.db import Database, now

COUNTY_KEY = Path(__file__).resolve().parent.parent / "exports" / "county_key.txt"
FORMAT = 1
SUFFIX = ".arcxexport"


class ExportError(Exception):
    pass


@dataclass(frozen=True)
class Export:
    data: bytes  # the file
    rows: list[tuple[int, str]]  # (outbox id, payload) in it, to mark once delivered


def county_key(path: Path = COUNTY_KEY) -> str | None:
    lines = (line.split("#")[0].strip() for line in path.read_text().splitlines())
    return next((line for line in lines if line), None)


def why_off() -> str | None:
    """None when exports can be made; else "off" or "no-county-key"."""
    if not settings.ARCX_EXPORT:
        return "off"
    return None if county_key() else "no-county-key"


def hub_key() -> SigningKey:
    path = settings.DATABASE_PATH.parent / "hub-export.key"
    if path.exists():
        return SigningKey(base64.b64decode(path.read_text().strip()))
    key = SigningKey.generate()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(base64.b64encode(bytes(key)).decode() + "\n")
    return key


def hub_public_key() -> str:
    return base64.b64encode(bytes(hub_key().verify_key)).decode()


def waiting(db: Database, skill_ids: list[str]) -> int:
    """Bring the outbox up to date; how many summaries are not yet exported."""
    aggregates.refresh(db, skill_ids, settings.TIMEZONE)
    with db.connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM outbox WHERE exported_at IS NULL").fetchone()[0]


def make(db: Database, skill_ids: list[str]) -> Export | None:
    """The file of every summary not yet exported, or None when there are none."""
    if reason := why_off():
        raise ExportError(reason)
    aggregates.refresh(db, skill_ids, settings.TIMEZONE)
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, kind, ref, payload FROM outbox WHERE exported_at IS NULL ORDER BY id"
        ).fetchall()
    if not rows:
        return None
    key = hub_key()
    hub = hub_public_key()
    body = {
        "hub": hub,
        "created_at": now(),
        "items": [
            {"kind": r["kind"], "ref": r["ref"], "payload": json.loads(r["payload"])} for r in rows
        ],
    }
    sealed = SealedBox(PublicKey(base64.b64decode(county_key()))).encrypt(json.dumps(body).encode())
    data = {
        "format": FORMAT,
        "hub": hub,
        "signature": base64.b64encode(key.sign(sealed).signature).decode(),
        "data": base64.b64encode(sealed).decode(),
    }
    return Export(json.dumps(data).encode(), [(r["id"], r["payload"]) for r in rows])


def mark(db: Database, export: Export) -> None:
    """Delivered. A summary that changed since stays waiting, to go in the next file."""
    with db.connect() as conn:
        conn.executemany(
            "UPDATE outbox SET exported_at = ? WHERE id = ? AND payload = ?",
            [(now(), i, payload) for i, payload in export.rows],
        )


def usb_folders(roots: tuple[Path, ...] | None = None) -> list[Path]:
    """Plugged-in USB sticks: mount points up to two folders below a mount root."""
    found = []
    for root in packs.USB_ROOTS if roots is None else roots:
        for pattern in ("*", "*/*"):
            try:
                found += [p for p in root.glob(pattern) if p.is_dir() and os.path.ismount(p)]
            except OSError:
                continue
    return sorted(set(found))


def to_usb(export: Export, folder: Path) -> Path:
    """Write the file to the stick, all the way to the disk, before it counts as done."""
    path = folder / f"arcx-{now().replace(':', '')}{SUFFIX}"
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        f.write(export.data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return path


def upload(export: Export, url: str) -> None:
    request = urllib.request.Request(
        url, data=export.data, method="POST", headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as res:
            if not 200 <= res.status < 300:
                raise ExportError(f"The county service answered {res.status}.")
    except (urllib.error.URLError, OSError) as e:
        raise ExportError(f"Couldn't reach the county service: {e}") from None


def read(data: bytes, county_private_key: str) -> tuple[str, list[dict]]:
    """The county's side: check the signature, decrypt. Returns (hub, items)."""
    try:
        file = json.loads(data)
        sealed = base64.b64decode(file["data"])
        VerifyKey(base64.b64decode(file["hub"])).verify(sealed, base64.b64decode(file["signature"]))
        body = json.loads(
            SealedBox(PrivateKey(base64.b64decode(county_private_key))).decrypt(sealed)
        )
    except (ValueError, KeyError, TypeError, BadSignatureError, CryptoError) as e:
        raise ExportError(f"Not a good export file: {e}") from None
    if file.get("format") != FORMAT or body.get("hub") != file["hub"]:
        raise ExportError("Not a good export file: wrong format or hub")
    return file["hub"], body["items"]
