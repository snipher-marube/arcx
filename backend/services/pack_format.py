"""The .arcxpack format (docs/PACKS.md): build, sign and verify a pack.

A pack is a zip:
    manifest.json   what is in it: id, kind, version, min_app_version, languages,
                    and every payload file's size and SHA-256
    manifest.sig    Ed25519 signature of manifest.json's exact bytes (base64)
    payload/...     the files

Verifying checks the signature against the trusted public keys first, then that the
zip holds exactly the files the manifest lists, each with its size and SHA-256. So a
changed file, an added or removed file, or a changed manifest all fail.

Private keys never go in the repository. The public keys the app trusts are in
backend/packs/trusted_keys.txt, bundled with the app.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey, VerifyKey

FORMAT = 1
KINDS = ("content", "audio", "app")
MANIFEST, SIGNATURE, PAYLOAD = "manifest.json", "manifest.sig", "payload/"
TRUSTED_KEYS = Path(__file__).resolve().parent.parent / "packs" / "trusted_keys.txt"
MAX_FILE = 200 * 1024 * 1024  # no single file in a pack is bigger (a zip bomb guard)
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")
_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


class PackError(Exception):
    pass


@dataclass(frozen=True)
class Manifest:
    id: str
    kind: str
    version: str
    min_app_version: str
    languages: tuple[str, ...]
    files: dict[str, dict]  # payload path -> {"sha256": ..., "size": ...}


# --- Keys -----------------------------------------------------------------------------


def new_key() -> tuple[str, str]:
    """A new key pair, base64: (private, public). Keep the private one offline."""
    key = SigningKey.generate()
    return _b64(bytes(key)), _b64(bytes(key.verify_key))


def public_key(private: str) -> str:
    return _b64(bytes(SigningKey(_unb64(private, 32)).verify_key))


def trusted_keys(path: Path = TRUSTED_KEYS) -> list[str]:
    """The public keys the app trusts: one per line; # starts a comment."""
    lines = (line.split("#")[0].strip() for line in path.read_text().splitlines())
    return [line for line in lines if line]


# --- Build and sign ---------------------------------------------------------------------


def build(
    source: Path,
    out: Path,
    *,
    pack_id: str,
    kind: str,
    version: str,
    min_app_version: str,
    languages: list[str],
) -> Manifest:
    """Pack every file under `source` into an unsigned .arcxpack at `out`."""
    if not source.is_dir():
        raise PackError(f"{source} is not a folder")
    files = {}
    for path in sorted(p for p in source.rglob("*") if p.is_file()):
        name = path.relative_to(source).as_posix()
        data = path.read_bytes()
        files[name] = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    manifest = _manifest(
        {
            "format": FORMAT,
            "id": pack_id,
            "kind": kind,
            "version": version,
            "min_app_version": min_app_version,
            "languages": languages,
            "files": files,
        }
    )
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(MANIFEST, _manifest_bytes(manifest))
        for name in files:
            z.write(source / name, PAYLOAD + name)
    return manifest


def sign(pack: Path, private: str) -> None:
    """Add (or replace) the pack's signature of its manifest."""
    with zipfile.ZipFile(pack) as z:
        entries = {i.filename: z.read(i) for i in z.infolist()}
    if MANIFEST not in entries:
        raise PackError("No manifest.json in the pack")
    signature = SigningKey(_unb64(private, 32)).sign(entries[MANIFEST]).signature
    entries[SIGNATURE] = _b64(signature).encode()
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)


# --- Verify -----------------------------------------------------------------------------


def verify(pack: Path, keys: list[str] | None = None) -> Manifest:
    """Check the signature and every file. Returns the manifest, or raises PackError."""
    keys = trusted_keys() if keys is None else keys
    if not keys:
        raise PackError("This app trusts no pack keys yet (backend/packs/trusted_keys.txt).")
    try:
        z = zipfile.ZipFile(pack)
    except (OSError, zipfile.BadZipFile) as e:
        raise PackError(f"Not a pack: {e}") from None
    with z:
        names = [i.filename for i in z.infolist()]
        if len(names) != len(set(names)):
            raise PackError("The pack has the same file twice")
        if MANIFEST not in names or SIGNATURE not in names:
            raise PackError("The pack isn't signed")
        raw = z.read(MANIFEST)
        signature = _unb64(z.read(SIGNATURE).decode(errors="replace").strip(), 64)
        if not any(_signed_by(raw, signature, key) for key in keys):
            raise PackError("The signature doesn't match: the pack was changed or isn't ours")
        try:
            manifest = _manifest(json.loads(raw))
        except (ValueError, TypeError) as e:
            raise PackError(f"Bad manifest: {e}") from None
        payload = {n.removeprefix(PAYLOAD) for n in names if n not in (MANIFEST, SIGNATURE)}
        if any(not n.startswith(PAYLOAD) for n in names if n not in (MANIFEST, SIGNATURE)):
            raise PackError("The pack has files outside payload/")
        if payload != set(manifest.files):
            raise PackError("The pack's files don't match its manifest")
        for name, expected in manifest.files.items():
            with z.open(PAYLOAD + name) as f:
                data = f.read(expected["size"] + 1)
            if len(data) != expected["size"]:
                raise PackError(f"{name} has the wrong size")
            if hashlib.sha256(data).hexdigest() != expected["sha256"]:
                raise PackError(f"{name} was changed")
    return manifest


def _signed_by(raw: bytes, signature: bytes, key: str) -> bool:
    try:
        VerifyKey(_unb64(key, 32)).verify(raw, signature)
    except BadSignatureError:
        return False
    return True


# --- Helpers ----------------------------------------------------------------------------


def _manifest(data: dict) -> Manifest:
    """Check a manifest's fields, so only well-formed packs are built or accepted."""
    if data.get("format") != FORMAT:
        raise PackError(f"Unknown pack format {data.get('format')!r}")
    if not _ID.match(str(data.get("id"))):
        raise PackError("id: lowercase letters, digits and -")
    if data.get("kind") not in KINDS:
        raise PackError(f"kind: one of {KINDS}")
    for field in ("version", "min_app_version"):
        if not _VERSION.match(str(data.get(field))):
            raise PackError(f"{field}: like 1.2.0")
    languages = data.get("languages")
    if not isinstance(languages, list) or not all(isinstance(x, str) and x for x in languages):
        raise PackError("languages: a list such as ['en', 'sw']")
    files = data.get("files")
    if not isinstance(files, dict) or not files:
        raise PackError("files: the pack has no files")
    for name, entry in files.items():
        _check_path(name)
        if not (
            isinstance(entry, dict)
            and re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256")))
            and isinstance(entry.get("size"), int)
            and 0 <= entry["size"] <= MAX_FILE
        ):
            raise PackError(f"files: {name} needs sha256 and a size up to {MAX_FILE} bytes")
    return Manifest(
        data["id"], data["kind"], data["version"], data["min_app_version"], tuple(languages), files
    )


def _check_path(name: str) -> None:
    """Payload paths stay inside the pack's folder when unpacked (PR-22)."""
    path = PurePosixPath(name)
    if not name or "\\" in name or path.is_absolute() or ".." in path.parts or ":" in name:
        raise PackError(f"files: {name!r} isn't a safe path")


def _manifest_bytes(m: Manifest) -> bytes:
    data = {"format": FORMAT, **m.__dict__}
    data["languages"] = list(m.languages)
    return json.dumps(data, indent=2, sort_keys=True).encode() + b"\n"


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _unb64(text: str, length: int) -> bytes:
    try:
        data = base64.b64decode(text, validate=True)
    except ValueError:
        data = b""
    if len(data) != length:
        raise PackError(f"Expected {length} bytes of base64")
    return data
