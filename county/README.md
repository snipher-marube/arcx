# ARCx county service

A small, separate service the county runs: it receives class summaries exported by
school hubs and shows them on dashboards. Storage is one SQLite file.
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

## Dashboards

Set a password, then run the service and open `https://<this server>/` (any user name):

```bash
COUNTY_DASHBOARD_PASSWORD='<a long password>' uv run fastapi run county/app.py
```

The first page lists the **low-use** classes (in their latest week, fewer than half
their learners practised) and every school with its last import. Each school's page
shows its classes week by week, as the hub summarised them. "under 5" is a number the
hub left out to protect children's privacy. Without a password the dashboards stay
closed. Put the service behind HTTPS: the password travels with every request.

## Settings

| Variable | Default | |
| --- | --- | --- |
| `COUNTY_DATABASE` | `county/data/county.db` | The SQLite file |
| `COUNTY_KEY_FILE` | `county/data/county.key` | The county's private key |
| `COUNTY_DASHBOARD_PASSWORD` | empty (dashboards closed) | The dashboards' password, at least 16 characters (the service won't start with a shorter one): it is on the internet |
| `COUNTY_LOW_USE_SHARE` | `0.5` | Below this share of learners practising, a week is low use |
