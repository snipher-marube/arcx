"""Import a hub export (the hub's backend/services/exports.py makes them).

The file is JSON: {"format": 1, "hub", "signature", "data"}. `data` is the hub's
summaries sealed to the county's public key; `signature` is the hub's Ed25519
signature of `data`. A file is imported only if the hub is registered, the
signature is good and this county's key opens it. Importing the same file again,
or an older file after a newer one, changes nothing.
"""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass

from nacl.exceptions import BadSignatureError, CryptoError
from nacl.public import PrivateKey, SealedBox
from nacl.signing import VerifyKey

from county.store import Store, now

FORMAT = 1


class BadExport(Exception):
    """The file can't be imported; the message says why."""


@dataclass(frozen=True)
class Imported:
    school: str
    summaries: int  # in the file
    new: bool  # False: this file was imported before


def open_export(data: bytes, private_key: str) -> tuple[str, dict]:
    """Check and decrypt a file. Returns (hub key, body)."""
    try:
        file = json.loads(data)
        sealed = base64.b64decode(file["data"], validate=True)
        VerifyKey(base64.b64decode(file["hub"])).verify(sealed, base64.b64decode(file["signature"]))
        body = json.loads(SealedBox(PrivateKey(base64.b64decode(private_key))).decrypt(sealed))
    except BadSignatureError:
        raise BadExport("The file was changed after the hub made it.") from None
    except CryptoError:
        raise BadExport("This file wasn't made for this county's key.") from None
    except (ValueError, KeyError, TypeError) as e:
        raise BadExport(f"Not an ARCx export file ({e}).") from None
    if file.get("format") != FORMAT or body.get("hub") != file["hub"]:
        raise BadExport("Not an ARCx export file (wrong format or hub).")
    return file["hub"], body


def import_export(store: Store, data: bytes, private_key: str) -> Imported:
    hub, body = open_export(data, private_key)
    school = store.hubs().get(hub)
    if school is None:
        raise BadExport(f"This hub isn't registered with the county. Its key: {hub}")
    export_id = hashlib.sha256(data).hexdigest()
    items = body["items"]
    with store.connect() as conn:
        if conn.execute("SELECT 1 FROM imports WHERE id = ?", (export_id,)).fetchone():
            return Imported(school, len(items), new=False)
        conn.execute(
            "INSERT INTO imports (id, hub, created_at, imported_at, summaries) VALUES (?,?,?,?,?)",
            (export_id, hub, body["created_at"], now(), len(items)),
        )
        conn.executemany(
            """INSERT INTO summaries (hub, kind, ref, payload, created_at) VALUES (?,?,?,?,?)
               ON CONFLICT (hub, kind, ref) DO UPDATE
               SET payload = excluded.payload, created_at = excluded.created_at
               WHERE excluded.created_at >= summaries.created_at""",
            [
                (
                    hub,
                    i["kind"],
                    i["ref"],
                    json.dumps(i["payload"], sort_keys=True),
                    body["created_at"],
                )
                for i in items
            ],
        )
    return Imported(school, len(items), new=True)
