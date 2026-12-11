"""Build, sign and verify .arcxpack packs. See docs/PACKS.md.

    uv run python -m tools.pack keygen --out ~/arcx-pack.key
    uv run python -m tools.pack build content-folder/ --id kenya-g1 --kind content \\
        --version 1.0.0 --min-app-version 0.19.0 --languages en,sw -o kenya-g1.arcxpack
    uv run python -m tools.pack sign kenya-g1.arcxpack --key ~/arcx-pack.key
    uv run python -m tools.pack verify kenya-g1.arcxpack
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from services import pack_format
from services.pack_format import PackError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m tools.pack", description=__doc__.split("\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)

    keygen = commands.add_parser("keygen", help="make a signing key (keep it offline)")
    keygen.add_argument("--out", type=Path, required=True, help="where to save the private key")

    build = commands.add_parser("build", help="pack a folder (unsigned)")
    build.add_argument("source", type=Path)
    build.add_argument("--id", required=True)
    build.add_argument("--kind", required=True, choices=pack_format.KINDS)
    build.add_argument("--version", required=True)
    build.add_argument("--min-app-version", required=True)
    build.add_argument("--languages", required=True, help="comma-separated, e.g. en,sw")
    build.add_argument("-o", "--out", type=Path, required=True)

    sign = commands.add_parser("sign", help="sign a pack with the private key")
    sign.add_argument("pack", type=Path)
    sign.add_argument("--key", type=Path, required=True)

    verify = commands.add_parser("verify", help="check a pack's signature and files")
    verify.add_argument("pack", type=Path)
    verify.add_argument(
        "--public-key", help="trust this key instead of backend/packs/trusted_keys.txt"
    )

    args = parser.parse_args(argv)
    try:
        if args.command == "keygen":
            if args.out.exists():
                raise PackError(f"{args.out} exists: not overwriting a key")
            private, public = pack_format.new_key()
            # Readable by this user only, from the moment it exists.
            fd = os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(private + "\n")
            print(f"Private key saved to {args.out}. Keep it offline, with a backup.")
            print(f"Public key (add to backend/packs/trusted_keys.txt):\n{public}")
        elif args.command == "build":
            m = pack_format.build(
                args.source,
                args.out,
                pack_id=args.id,
                kind=args.kind,
                version=args.version,
                min_app_version=args.min_app_version,
                languages=[x.strip() for x in args.languages.split(",") if x.strip()],
            )
            print(f"Built {args.out}: {m.id} {m.version}, {len(m.files)} files. Sign it next.")
        elif args.command == "sign":
            pack_format.sign(args.pack, args.key.read_text().strip())
            print(f"Signed {args.pack}.")
        else:
            keys = [args.public_key] if args.public_key else None
            m = pack_format.verify(args.pack, keys)
            print(f"OK: {m.id} {m.version} ({m.kind}), {len(m.files)} files, signature good.")
    except (PackError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
