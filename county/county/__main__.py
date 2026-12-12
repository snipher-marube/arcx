"""The county service from the command line.

uv run python -m county add-hub <hub key> --school "Kilimani Primary"
uv run python -m county hubs
uv run python -m county import arcx-....arcxexport [more files]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from county.config import settings
from county.imports import BadExport, import_export
from county.store import Store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m county", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add-hub", help="trust a hub's exports (key from its export screen)")
    add.add_argument("key")
    add.add_argument("--school", required=True)
    commands.add_parser("hubs", help="list registered hubs")
    imp = commands.add_parser("import", help="import export files (from USB sticks)")
    imp.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)

    store = Store(settings.DATABASE)
    if args.command == "add-hub":
        store.add_hub(args.key, args.school)
        print(f"Registered {args.school}.")
    elif args.command == "hubs":
        for key, school in sorted(store.hubs().items(), key=lambda kv: kv[1]):
            print(f"{school}\t{key}")
    else:
        key = settings.KEY_FILE.read_text().strip()
        failed = 0
        for path in args.files:
            try:
                done = import_export(store, path.read_bytes(), key)
            except (BadExport, OSError) as e:
                print(f"{path.name}: not imported: {e}", file=sys.stderr)
                failed += 1
                continue
            what = f"{done.summaries} summaries" if done.new else "already imported, nothing new"
            print(f"{path.name}: {done.school}, {what}")
        return 1 if failed else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
