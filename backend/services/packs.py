"""Packs on this hub: import, activate and roll back (docs/PACKS.md).

Each import is verified (services/pack_format.py), checked against this app's version,
and unpacked to its own folder, `packs/<id>/<version>/`. Then one small file,
`packs/state.json`, switches to it: written whole and renamed into place, so a power
cut leaves either the old pack or the new one active, never half of each. The pack it
replaced is kept, so a teacher can roll back. Older versions are deleted.

One pack of each kind is active at a time. Content from the active content pack is
used in place of the bundled files (see `content_dir`), without restarting.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import threading
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from config import settings
from services.pack_format import PAYLOAD, Manifest, PackError, verify
from services.skill_map import SKILLS_DIR, SkillMap, SkillMapError, load_skill_map
from version import VERSION

IMPORTABLE = ("content", "audio")  # app packs come with hub updates (PR-29)
USB_ROOTS = (Path("/media"), Path("/run/media"), Path("/mnt"))

_lock = threading.Lock()  # one import or rollback at a time
_state: dict | None = None  # state.json as last read; reset on every switch


@dataclass(frozen=True)
class Installed:
    id: str
    version: str
    languages: list[str]
    imported_at: str


def packs_dir() -> Path:
    """Next to the database, so packs stay with the hub's data across app updates."""
    return settings.DATABASE_PATH.parent / "packs"


def state() -> dict[str, dict[str, Installed | None]]:
    """Each kind's active and previous pack."""
    global _state
    if _state is None or _state["dir"] != packs_dir():
        path = packs_dir() / "state.json"
        _state = {"dir": packs_dir(), "raw": json.loads(path.read_text()) if path.exists() else {}}
    raw = _state["raw"]
    return {
        kind: {
            slot: Installed(**raw[kind][slot]) if raw.get(kind, {}).get(slot) else None
            for slot in ("active", "previous")
        }
        for kind in IMPORTABLE
    }


def content_dir(name: str) -> Path | None:
    """A folder (such as `skills`) in the active content pack, or None to use the
    bundled one."""
    active = state()["content"]["active"]
    if active is None:
        return None
    folder = packs_dir() / active.id / active.version / name
    return folder if folder.is_dir() else None


def skill_map() -> SkillMap:
    """The skills: from the active content pack, or the bundled ones."""
    return _load_skill_map(content_dir("skills") or SKILLS_DIR)


@lru_cache(maxsize=4)
def _load_skill_map(folder: Path) -> SkillMap:
    return load_skill_map(folder)  # cached per folder: a new pack has a new folder


def import_pack(pack: Path, keys: list[str] | None = None) -> tuple[str, Installed]:
    """Verify, unpack and activate a pack. Returns (kind, the pack). Raises PackError."""
    with _lock:
        return _import(pack, keys)


def _import(pack: Path, keys: list[str] | None) -> tuple[str, Installed]:
    manifest = verify(pack, keys)
    if manifest.kind not in IMPORTABLE:
        raise PackError(f"{manifest.kind} packs can't be imported here.")
    if _version(manifest.min_app_version) > _version(VERSION):
        raise PackError(
            f"This pack needs ARCx {manifest.min_app_version} or newer (this is {VERSION})."
        )
    target = packs_dir() / manifest.id / manifest.version
    if not target.exists():
        _unpack(pack, manifest, target)
    if manifest.kind == "content":
        _check_content(target)
    installed = Installed(
        manifest.id, manifest.version, list(manifest.languages), datetime.now(UTC).isoformat()
    )
    current = state()[manifest.kind]
    active = current["active"]
    same = active and (active.id, active.version) == (manifest.id, manifest.version)
    _switch(manifest.kind, installed, current["previous"] if same else active)
    return manifest.kind, installed


def rollback(kind: str) -> Installed | None:
    """Go back to the previous pack of this kind (None: back to the bundled content)."""
    with _lock:
        current = state().get(kind)
        if current is None or current["active"] is None:
            raise PackError(f"No {kind} pack to roll back.")
        _switch(kind, current["previous"], None)
        return current["previous"]


def found_on_usb(roots: tuple[Path, ...] | None = None) -> list[Path]:
    """Packs on plugged-in USB sticks: *.arcxpack up to two folders below a mount."""
    found: set[Path] = set()
    for root in USB_ROOTS if roots is None else roots:
        for pattern in ("*/*.arcxpack", "*/*/*.arcxpack", "*/*/*/*.arcxpack"):
            try:
                found.update(p for p in root.glob(pattern) if p.is_file())
            except OSError:  # a stick pulled out mid-search, or a folder we can't read
                continue
    return sorted(found)


# --- Helpers ----------------------------------------------------------------------------


def _unpack(pack: Path, manifest: Manifest, target: Path) -> None:
    """Unpack to a temporary folder, checking each file again, then rename into place."""
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".incoming-", dir=target.parent))
    try:
        with zipfile.ZipFile(pack) as z:
            for name, expected in manifest.files.items():
                with z.open(PAYLOAD + name) as f:
                    data = f.read(expected["size"] + 1)
                if hashlib.sha256(data).hexdigest() != expected["sha256"]:
                    raise PackError(f"{name} changed while importing")
                out = staging / name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
        os.replace(staging, target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def _check_content(folder: Path) -> None:
    """A content pack's skills must load, and keep every bundled skill, so learners'
    progress always has its skill."""
    skills = folder / "skills"
    if not skills.is_dir():
        return
    try:
        new = {s.id for s in load_skill_map(skills)}
    except SkillMapError as e:
        raise PackError(f"The pack's skills have problems: {e}") from None
    missing = {s.id for s in load_skill_map(SKILLS_DIR)} - new
    if missing:
        raise PackError(f"The pack's skills leave out {', '.join(sorted(missing))}.")


def _switch(kind: str, active: Installed | None, previous: Installed | None) -> None:
    """Write the new state whole and rename it into place, then delete what isn't kept."""
    root = packs_dir()
    root.mkdir(parents=True, exist_ok=True)
    current = {
        k: {s: v.__dict__ if v else None for s, v in slots.items()} for k, slots in state().items()
    }
    current[kind] = {
        "active": active.__dict__ if active else None,
        "previous": previous.__dict__ if previous else None,
    }
    tmp = root / "state.json.tmp"
    with open(tmp, "w") as f:
        json.dump(current, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, root / "state.json")
    global _state
    _state = None  # the next request reads the new state, and so the new pack's content
    _clean(current)


def _clean(current: dict) -> None:
    keep = {(p["id"], p["version"]) for slots in current.values() for p in slots.values() if p}
    for version_dir in packs_dir().glob("*/*"):
        if version_dir.is_dir() and (version_dir.parent.name, version_dir.name) not in keep:
            shutil.rmtree(version_dir, ignore_errors=True)


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in text.split("."))
