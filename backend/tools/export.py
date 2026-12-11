"""The county's side of hub exports (services/exports.py).

    uv run python -m tools.export keygen --out /media/usb/county.key
    uv run python -m tools.export read arcx-....arcxexport --key /media/usb/county.key

`keygen` makes the county's key pair, once: the private key stays on the county's
computer; the public key goes in backend/exports/county_key.txt. `read` checks a
file's signature, decrypts it and prints one summary per line as JSON, each with
the hub, kind and ref that identify it, so storing them by those three never
stores one twice.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path

from nacl.public import PrivateKey

from services.exports import ExportError, read


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m tools.export", description=__doc__.split("\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    keygen = commands.add_parser("keygen", help="make the county's key pair (once)")
    keygen.add_argument("--out", type=Path, required=True, help="where to save the private key")
    reader = commands.add_parser("read", help="check and decrypt an export file")
    reader.add_argument("file", type=Path)
    reader.add_argument("--key", type=Path, required=True, help="the county's private key")
    args = parser.parse_args(argv)

    if args.command == "keygen":
        if args.out.exists():
            print(f"{args.out} exists: not overwriting a key", file=sys.stderr)
            return 1
        key = PrivateKey.generate()
        fd = os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(base64.b64encode(bytes(key)).decode() + "\n")
        print(f"Private key saved to {args.out}. Keep it on the county's computer only.")
        print("Public key (for backend/exports/county_key.txt):")
        print(base64.b64encode(bytes(key.public_key)).decode())
        return 0

    try:
        hub, items = read(args.file.read_bytes(), args.key.read_text().strip())
    except ExportError as e:
        print(e, file=sys.stderr)
        return 1
    for item in items:
        print(json.dumps({"hub": hub, **item}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
