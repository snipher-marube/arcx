"""Packs on this hub: import, activate and roll back (docs/PACKS.md).

Each import is verified (services/pack_format.py), checked against this app's version,
and unpacked to its own folder, `packs/<id>/<version>/`. Then one small file,
`packs/state.json`, switches to it: written whole and renamed into place, so a power
cut leaves either the old pack or the new one active, never half of each. The pack it
replaced is kept, so a teacher can roll back. Older versions are deleted.

One pack of each kind is active at a time. Content from the active content pack is
used in place of the bundled files (see `content_dir`), without restarting: skills,
misconception wording, and stories and feedback lines (copied into the database by
their stores, see `tag`). Recordings come from the active audio pack (routers/audio.py).
An app pack is a newer built web app (frontend/dist), served in place of the bundled one
(frontend.py) while it is newer than this app (`frontend_dir`): updates with no internet.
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
from services.feedback_lines import SITUATIONS, check_line
from services.misconceptions import MisconceptionError, load_wording
from services.pack_format import PAYLOAD, Manifest, PackError, verify
from services.problems import Problem
from services.skill_map import SKILLS_DIR, SkillMap, SkillMapError, load_skill_map
from services.word_problems import STORY_KINDS, check_story
from version import VERSION

IMPORTABLE = ("content", "audio", "app")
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


def content_dir(name: str, kind: str = "content") -> Path | None:
    """A folder (such as `skills`) in the active pack of this kind, or None to use the
    bundled one."""
    active = state()[kind]["active"]
    if active is None:
        return None
    folder = packs_dir() / active.id / active.version / name
    return folder if folder.is_dir() else None


def frontend_dir() -> Path | None:
    """The active app pack's web app, or None for the bundled one. A pack no newer than
    this app (the hub was updated past it) is not used."""
    active = state()["app"]["active"]
    if active is None or _version(active.version) <= _version(VERSION):
        return None
    return packs_dir() / active.id / active.version


def tag(kind: str = "content") -> str | None:
    """Marks database rows copied from the active pack (in their `model` column)."""
    active = state()[kind]["active"]
    return f"pack:{active.id}@{active.version}" if active else None


def stories() -> tuple[Problem, ...]:
    """Word problems from the active content pack: `stories/*.json`."""
    folder = content_dir("stories")
    return _load_stories(folder) if folder else ()


def feedback_lines() -> dict[str, list[str]]:
    """Feedback lines from the active content pack: `feedback/lines.json`."""
    folder = content_dir("feedback")
    return _load_feedback(folder) if folder else {}


def skill_map() -> SkillMap:
    """The skills: from the active content pack, or the bundled ones."""
    return _load_skill_map(content_dir("skills") or SKILLS_DIR)


@lru_cache(maxsize=4)
def _load_skill_map(folder: Path) -> SkillMap:
    return load_skill_map(folder)  # cached per folder: a new pack has a new folder


@lru_cache(maxsize=4)
def _load_stories(folder: Path) -> tuple[Problem, ...]:
    """Each file is a list of {skill_id, kind, operands: [a, b], story}. The answer is
    computed here, never taken from the pack."""
    found = []
    for path in sorted(folder.glob("*.json")):
        for i, raw in enumerate(_json(path)):
            where = f"stories/{path.name}, story {i + 1}"
            try:
                skill_id, kind, (a, b), story = (
                    raw["skill_id"], raw["kind"], raw["operands"], raw["story"]
                )  # fmt: skip
            except (KeyError, TypeError, ValueError):
                raise PackError(f"{where}: needs skill_id, kind, two operands and story") from None
            if kind not in STORY_KINDS or not all(type(n) is int for n in (a, b)):
                raise PackError(f"{where}: kind must be add or subtract, with whole numbers")
            answer = a + b if kind == "add" else a - b
            problem = Problem(str(skill_id), kind, str(story), (a, b), answer)
            if answer < 0 or (reasons := check_story(problem.question, problem)):
                raise PackError(f"{where}: {'; '.join(reasons) or 'the answer is below 0'}")
            found.append(problem)
    return tuple(found)


@lru_cache(maxsize=4)
def _load_feedback(folder: Path) -> dict[str, list[str]]:
    """`feedback/lines.json`: {situation: [line, ...]}, each line checked like the AI's."""
    path = folder / "lines.json"
    raw = _json(path) if path.exists() else {}
    if not isinstance(raw, dict) or not set(raw) <= set(SITUATIONS):
        raise PackError(f"feedback/lines.json: situations must be from {', '.join(SITUATIONS)}")
    for situation, lines in raw.items():
        for line in lines if isinstance(lines, list) else [None]:
            if not isinstance(line, str) or (reasons := check_line(line, situation)):
                why = "; ".join(reasons) if isinstance(line, str) else "not a list of lines"
                raise PackError(f"feedback/lines.json, {situation}: {line!r}: {why}")
    return raw


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise PackError(f"{path.parent.name}/{path.name} isn't valid JSON: {e}") from None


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
    if manifest.kind == "app" and _version(manifest.version) <= _version(VERSION):
        raise PackError(f"This hub already has ARCx {VERSION}; the pack is {manifest.version}.")
    target = packs_dir() / manifest.id / manifest.version
    if not target.exists():
        _unpack(pack, manifest, target)
    if manifest.kind == "content":
        check_content(target)
    elif manifest.kind == "audio":
        _check_audio(target)
    elif not (target / "index.html").is_file():
        raise PackError("An app pack is a built web app: index.html at the top.")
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


def check_content(folder: Path) -> None:
    """Everything in a content pack must load before it is used. Its skills must keep
    every bundled skill, so learners' progress always has its skill."""
    from services.answer_checker import MISCONCEPTIONS  # imports this module

    bundled = {s.id for s in load_skill_map(SKILLS_DIR)}
    skills = folder / "skills"
    if skills.is_dir():
        try:
            new = {s.id for s in load_skill_map(skills)}
        except SkillMapError as e:
            raise PackError(f"The pack's skills have problems: {e}") from None
        if missing := bundled - new:
            raise PackError(f"The pack's skills leave out {', '.join(sorted(missing))}.")
        bundled = new
    if (folder / "misconceptions").is_dir():
        try:
            load_wording(MISCONCEPTIONS, folder / "misconceptions")
        except MisconceptionError as e:
            raise PackError(f"The pack's mistake wording has problems: {e}") from None
    if (folder / "stories").is_dir():
        unknown = {p.skill_id for p in _load_stories(folder / "stories")} - bundled
        if unknown:
            raise PackError(
                f"The pack has stories for unknown skills: {', '.join(sorted(unknown))}."
            )
    if (folder / "feedback").is_dir():
        _load_feedback(folder / "feedback")
    if (folder / "knowledge").is_dir():
        from services.knowledge import KnowledgeError, load_params

        try:
            unknown = set(load_params(folder / "knowledge")) - bundled - {""}
        except KnowledgeError as e:
            raise PackError(str(e)) from None
        if unknown:
            raise PackError(
                f"knowledge/params.yaml names unknown skills: {', '.join(sorted(unknown))}"
            )


def _check_audio(folder: Path) -> None:
    """An audio pack is `<language>/manifest.json` and recordings, like
    frontend/public/audio (frontend/src/lib/audio.js). Each manifest must parse."""
    for path in folder.glob("*/manifest.json"):
        raw = _json(path)
        clips = raw.get("clips") if isinstance(raw, dict) else None
        if not isinstance(clips, dict) or not all(isinstance(f, str) for f in clips.values()):
            raise PackError(f"{path.parent.name}/manifest.json needs clips: {{words: file}}")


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
