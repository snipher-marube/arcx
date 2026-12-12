# ARCx county service

A small, separate service the county runs: it receives class summaries exported by
school hubs and (from PR-26b) shows them on dashboards. Storage is one SQLite file.
It holds no names, nicknames or learner ids: hubs never export them (see
[CHILD_SAFETY.md](../docs/CHILD_SAFETY.md#data-and-privacy)).

## Set up, once

From `backend/`, on the county's computer, make the county's key pair:

```bash
uv run python -m tools.export keygen --out ../county/data/county.key
```

Put the printed public key in `backend/exports/county_key.txt` for the hubs' next
release. The private key stays on this machine (`COUNTY_KEY_FILE`, default
`county/data/county.key`); back it up offline.

Register each school's hub, with the key its **Send to the county** panel shows:

```bash
cd county
uv run python -m county add-hub <hub key> --school "Kilimani Primary"
uv run python -m county hubs
```

## Import

From USB sticks:

```bash
uv run python -m county import /media/usb/arcx-*.arcxexport
```

Or run the service and set each hub's `COUNTY_URL` to `https://<this server>/api/imports`
for **Upload now**:

```bash
uv run fastapi run county/app.py
```

A file is imported only if a registered hub signed it and it was made for this
county's key. The same file imported twice changes nothing (files are recorded by
their SHA-256), and an older file never replaces a newer summary.

## Settings

| Variable | Default | |
| --- | --- | --- |
| `COUNTY_DATABASE` | `county/data/county.db` | The SQLite file |
| `COUNTY_KEY_FILE` | `county/data/county.key` | The county's private key |
