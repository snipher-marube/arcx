# Packs

A **pack** (`.arcxpack`) carries new content, audio or an app update to a hub without the internet: by USB stick or upload. Every pack is signed, and a hub only accepts packs signed with a key it trusts, so a changed or fake pack is refused. Importing packs on a hub comes in PR-22; this page is the format and the tool that makes packs.

## Format (version 1)

A pack is a zip file:

| Entry | What it is |
| --- | --- |
| `manifest.json` | What the pack is and holds (below) |
| `manifest.sig` | Ed25519 signature of `manifest.json`'s exact bytes, base64 |
| `payload/...` | The files, under `payload/` |

`manifest.json`:

```json
{
  "format": 1,
  "id": "kenya-g1",
  "kind": "content",
  "version": "1.0.0",
  "min_app_version": "0.19.0",
  "languages": ["en", "sw"],
  "files": {
    "skills/grade1.yaml": { "sha256": "9f2c…", "size": 1834 },
    "stories.json": { "sha256": "41ab…", "size": 920 }
  }
}
```

- `id`: lowercase letters, digits and `-`. The same id across versions of one pack.
- `kind`: `content` (skills, misconceptions, stories, feedback lines), `audio` (recordings) or `app` (an app update).
- `version`, `min_app_version`: `MAJOR.MINOR.PATCH`. A hub older than `min_app_version` won't import the pack (PR-22).
- `languages`: the catalogues the pack has words or recordings for.
- `files`: every payload file, with its size in bytes and SHA-256. Paths use `/`, and can't be absolute or contain `..`, `\` or `:`, so unpacking never writes outside the pack's folder. No file is over 200 MB.

**Verifying** a pack (`services/pack_format.py`, `verify`) checks, in order:

1. `manifest.json` and `manifest.sig` are there, and the signature is good for one of the trusted public keys.
2. The manifest is well formed (fields above).
3. The zip holds exactly the manifest's files under `payload/`, nothing else, each with its size and SHA-256.

So changing any file, adding or removing one, or changing the manifest makes the pack fail. Re-signing needs the private key.

## The tool

From `backend/`:

```bash
uv run python -m tools.pack build content-folder/ --id kenya-g1 --kind content \
    --version 1.0.0 --min-app-version 0.19.0 --languages en,sw -o kenya-g1.arcxpack
uv run python -m tools.pack sign kenya-g1.arcxpack --key /media/usb/arcx-pack.key
uv run python -m tools.pack verify kenya-g1.arcxpack
```

`build` packs every file under the folder (unsigned). `sign` adds the signature. `verify` checks a pack against the app's trusted keys, or `--public-key` to try another.

## Keys

**Custody (decided for PR-21):** one Ed25519 signing key, held **offline by the project maintainer**: on an encrypted USB stick, with a paper or second-USB backup kept apart. It is only plugged in to sign a release. The app trusts that one public key.

- Private keys are **never** committed, emailed or put on a hub. `.key` files are git-ignored.
- The public keys the app trusts are in `backend/packs/trusted_keys.txt`, one per line, and ship with the app. The file starts empty: until the maintainer adds the real public key, hubs accept no packs.
- To make the key, once, on the offline machine:

  ```bash
  uv run python -m tools.pack keygen --out /media/usb/arcx-pack.key
  ```

  It saves the private key (readable only by you) and prints the public key. Add the public key to `trusted_keys.txt` in a pull request.
- **Changing the key** (lost or leaked): make a new one, add its public key in an app release, and remove the old one in the release after, once hubs have updated. A leaked key means anyone can sign packs until hubs drop it, so remove it as soon as possible.
