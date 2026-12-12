"""Packs on the hub: import, activate without restarting, roll back, and refuse bad packs."""

import json
import shutil

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import settings
from frontend import serve_frontend
from main import app
from services import hub_pin, pack_format, packs
from services.answer_checker import MISCONCEPTIONS
from services.feedback_store import FeedbackStore
from services.misconceptions import MISCONCEPTIONS_DIR
from services.pack_format import build, new_key, sign
from services.skill_map import SKILLS_DIR
from services.story_store import StoryStore
from version import VERSION

client = TestClient(app)
PRIVATE, PUBLIC = new_key()


@pytest.fixture(autouse=True)
def hub(tmp_path, monkeypatch):
    """Packs live under tmp_path; the app trusts PUBLIC."""
    monkeypatch.setattr(settings, "DATABASE_PATH", tmp_path / "data" / "arcx.db")
    monkeypatch.setattr(pack_format, "trusted_keys", lambda *a: [PUBLIC])
    monkeypatch.setattr(packs, "_state", None)
    yield
    packs._state = None


def _content_pack(
    tmp_path, version, name="Add within 10", min_app="0.1.0", drop=None, kind="content", extra=None
):
    """A signed content pack: the bundled skills, with add-within-10 renamed to `name`,
    plus `extra` files ({path: text})."""
    source = tmp_path / f"src-{version}-{kind}"
    shutil.copytree(SKILLS_DIR, source / "skills")
    addition = source / "skills" / "addition.yaml"
    addition.write_text(addition.read_text().replace("name: Add within 10", f"name: {name}", 1))
    if drop:
        (source / "skills" / drop).unlink()
    for path, text in (extra or {}).items():
        (source / path).parent.mkdir(parents=True, exist_ok=True)
        (source / path).write_text(text)
    out = tmp_path / f"kenya-{version}-{kind}.arcxpack"
    build(source, out, pack_id="kenya-g1", kind=kind, version=version,
          min_app_version=min_app, languages=["en"])  # fmt: skip
    sign(out, PRIVATE)
    return out


def _upload(path):
    with open(path, "rb") as f:
        return client.post("/api/packs", files={"file": ("pack.arcxpack", f)})


def _skill_name():
    skills = client.get("/api/lesson/skills").json()
    return next(s["name"] for s in skills if s["id"] == "add-within-10")


def test_a_new_pack_changes_skills_without_restarting_and_rolls_back(tmp_path):
    assert _skill_name() == "Add within 10"
    res = _upload(_content_pack(tmp_path, "1.0.0", "Adding to 10"))
    assert res.status_code == 201
    assert (res.json()["kind"], res.json()["pack"]["version"]) == ("content", "1.0.0")
    assert _skill_name() == "Adding to 10"

    _upload(_content_pack(tmp_path, "1.1.0", "Add up to 10"))
    assert _skill_name() == "Add up to 10"
    content = client.get("/api/packs").json()["kinds"][0]
    assert (content["active"]["version"], content["previous"]["version"]) == ("1.1.0", "1.0.0")

    rolled = client.post("/api/packs/content/rollback").json()
    assert (rolled["active"]["version"], rolled["previous"]) == ("1.0.0", None)
    assert _skill_name() == "Adding to 10"

    client.post("/api/packs/content/rollback")  # back to what came with the app
    assert _skill_name() == "Add within 10"
    assert client.post("/api/packs/content/rollback").status_code == 409


def test_only_the_active_and_previous_versions_are_kept(tmp_path):
    for version in ("1.0.0", "1.1.0", "1.2.0"):
        _upload(_content_pack(tmp_path, version))
    kept = sorted(p.name for p in (packs.packs_dir() / "kenya-g1").iterdir())
    assert kept == ["1.1.0", "1.2.0"]


@pytest.mark.parametrize(
    ("make", "problem"),
    [
        (lambda t: _content_pack(t, "1.0.0", min_app="99.0.0"), "needs ARCx 99.0.0"),
        (lambda t: _content_pack(t, "1.0.0", kind="app"), "index.html at the top"),
        (lambda t: _app_pack(t, VERSION, "this app"), "already has ARCx"),
        (lambda t: _content_pack(t, "1.0.0", drop="money.yaml"), "leave out"),
        (lambda t: _content_pack(t, "1.0.0", name="[broken"), "skills have problems"),
        (lambda t: _with(t, "stories/a.json", [{**STORY, "operands": [3, 5]}]), "not exactly"),
        (lambda t: _with(t, "stories/a.json", [{**STORY, "skill_id": "flying"}]), "unknown skills"),
        (lambda t: _with(t, "stories/a.json", [{**STORY, "kind": "multiply"}]), "add or subtract"),
        (lambda t: _with(t, "stories/a.json", "{not json"), "isn't valid JSON"),
        (lambda t: _with(t, "feedback/lines.json", {"cheer": ["Yes!"]}), "situations must be"),
        (lambda t: _with(t, "feedback/lines.json", {"first-try": [""]}), "empty"),
        (lambda t: _with(t, "misconceptions/a.yaml", {}), "mistake wording"),
        (lambda t: _with(t, "knowledge/params.yaml", {"default": {"slip": 2}}), "between 0"),
        (lambda t: _with(t, "knowledge/params.yaml", {"skills": {"flying": {}}}), "unknown skills"),
        (lambda t: _audio_pack(t, {"en/manifest.json": "[]"}), "needs clips"),
    ],
)
def test_a_pack_that_cannot_be_used_is_refused_and_nothing_changes(tmp_path, make, problem):
    _upload(_content_pack(tmp_path, "0.9.0", "Adding to 10"))
    res = _upload(make(tmp_path))
    assert res.status_code == 422
    assert problem in res.json()["detail"]
    assert _skill_name() == "Adding to 10"
    assert client.get("/api/packs").json()["kinds"][0]["active"]["version"] == "0.9.0"


def test_a_tampered_or_unsigned_pack_is_refused(tmp_path, monkeypatch):
    pack = _content_pack(tmp_path, "1.0.0")
    monkeypatch.setattr(pack_format, "trusted_keys", lambda *a: [new_key()[1]])
    res = _upload(pack)
    assert res.status_code == 422 and "signature" in res.json()["detail"]
    junk = tmp_path / "junk.arcxpack"
    junk.write_bytes(b"not a zip")
    assert _upload(junk).status_code == 422
    assert client.get("/api/packs").json()["kinds"][0]["active"] is None


def test_a_failed_unpack_leaves_nothing_behind(tmp_path, monkeypatch):
    def power_cut(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(packs.os, "replace", power_cut)
    with pytest.raises(OSError):
        packs.import_pack(_content_pack(tmp_path, "1.0.0"))
    assert list((packs.packs_dir() / "kenya-g1").iterdir()) == []
    assert not (packs.packs_dir() / "state.json").exists()


def test_packs_on_a_usb_stick_are_found_and_imported(tmp_path, monkeypatch):
    stick = tmp_path / "media" / "teacher" / "USB"
    stick.mkdir(parents=True)
    shutil.copy(_content_pack(tmp_path, "1.0.0", "Adding to 10"), stick / "kenya.arcxpack")
    monkeypatch.setattr(packs, "USB_ROOTS", (tmp_path / "media",))
    found = client.get("/api/packs/usb").json()
    assert found == [str(stick / "kenya.arcxpack")]
    assert client.post("/api/packs/usb", json={"path": found[0]}).status_code == 201
    assert _skill_name() == "Adding to 10"


def test_only_paths_found_on_usb_can_be_imported(tmp_path, monkeypatch):
    monkeypatch.setattr(packs, "USB_ROOTS", (tmp_path / "media",))
    pack = _content_pack(tmp_path, "1.0.0")
    assert client.post("/api/packs/usb", json={"path": str(pack)}).status_code == 404


@pytest.mark.real_pins
def test_packs_are_for_grown_ups(monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    assert client.get("/api/packs").status_code == 401
    assert client.post("/api/packs/content/rollback").status_code == 401
    auth = {"Authorization": f"Bearer {hub_pin.issue_token()}"}
    assert client.get("/api/packs", headers=auth).status_code == 200


STORY = {
    "skill_id": "add-within-10",
    "kind": "add",
    "operands": [3, 4],
    "story": "Amina has 3 mangoes. She gets 4 more. How many mangoes does she have now?",
}
LINE = "You got it, great counting!"


def _with(tmp_path, path, data, version="1.0.0"):
    """A content pack with one more file: `data` as JSON or YAML, or text as it is."""
    if not isinstance(data, str):
        data = yaml.safe_dump(data) if path.endswith(".yaml") else json.dumps(data)
    return _content_pack(tmp_path, version, extra={path: data})


def _audio_pack(tmp_path, files):
    source = tmp_path / "audio-src"
    for path, text in files.items():
        (source / path).parent.mkdir(parents=True, exist_ok=True)
        (source / path).write_text(text)
    out = tmp_path / "voices.arcxpack"
    build(source, out, pack_id="voices", kind="audio", version="1.0.0",
          min_app_version="0.1.0", languages=["en"])  # fmt: skip
    sign(out, PRIVATE)
    return out


def test_pack_stories_feedback_lines_and_wording_are_used_then_rolled_back(tmp_path, db):
    wording = {}
    for path in MISCONCEPTIONS_DIR.glob("*.yaml"):
        wording |= yaml.safe_load(path.read_text())
    wording["joined-digits"]["feedback"] = "Add the numbers, don't join them."
    before = MISCONCEPTIONS["joined-digits"].feedback
    stories, lines = StoryStore(db), FeedbackStore(db)
    lines.add("first-try", LINE, "llama")  # the AI's own line: kept when the pack goes
    extra = {
        "stories/g1.json": json.dumps([STORY]),
        "feedback/lines.json": json.dumps({"first-try": [LINE, "You kept trying and got it!"]}),
        "misconceptions/all.yaml": yaml.safe_dump(wording),
    }
    assert _upload(_content_pack(tmp_path, "1.0.0", extra=extra)).status_code == 201

    story = stories.take("add-within-10")
    assert (story.problem.question, story.problem.answer) == (STORY["story"], 7)
    assert story.model == "pack:kenya-g1@1.0.0"
    assert stories.counts() == {"add-within-10": 1}
    assert lines.counts() == {"first-try": 2}  # the AI's line isn't copied twice
    assert MISCONCEPTIONS["joined-digits"].feedback == "Add the numbers, don't join them."

    _upload(_content_pack(tmp_path, "1.1.0", extra=extra))  # a new version replaces its rows
    assert stories.counts() == {"add-within-10": 1}

    client.post("/api/packs/content/rollback")
    client.post("/api/packs/content/rollback")  # back to what came with the app
    assert stories.take("add-within-10") is None
    assert lines.counts() == {"first-try": 1}
    assert lines.take("first-try") == LINE
    assert MISCONCEPTIONS["joined-digits"].feedback == before


def test_recordings_come_from_the_audio_pack_then_the_app(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "audio" / "en").mkdir(parents=True)
    (dist / "audio" / "en" / "7.opus").write_text("app seven")
    (dist / "audio" / "en" / "manifest.json").write_text('{"clips": {"7": "7.opus"}}')
    monkeypatch.setattr(settings, "FRONTEND_DIST", dist)
    assert client.get("/audio/en/manifest.json").text == '{"clips": {"7": "7.opus"}}'

    manifest = '{"clips": {"7": "7.opus", "Well done!": "well-done.opus"}}'
    files = {"en/manifest.json": manifest, "en/well-done.opus": "pack voice"}
    assert _upload(_audio_pack(tmp_path, files)).status_code == 201
    assert client.get("/audio/en/manifest.json").text == manifest
    assert client.get("/audio/en/well-done.opus").text == "pack voice"
    assert client.get("/audio/en/7.opus").text == "app seven"  # not in the pack
    assert client.get("/audio/en/8.opus").status_code == 404
    assert client.get("/audio/en/.hidden").status_code == 422
    assert client.get("/audio/en/%2E%2E%2Fstate.json").status_code in (404, 422)

    client.post("/api/packs/audio/rollback")
    assert client.get("/audio/en/well-done.opus").status_code == 404


# --- App packs (PR-29) ------------------------------------------------------------------

NEWER = ".".join([*VERSION.split(".")[:2], str(int(VERSION.split(".")[2]) + 1)])


def _app_pack(tmp_path, version, page):
    """A signed app pack: a built web app whose page says `page`."""
    source = tmp_path / f"app-{version}"
    (source / "assets").mkdir(parents=True)
    (source / "index.html").write_text(page)
    (source / "assets" / "index-new.js").write_text("console.log('new')")
    out = tmp_path / f"app-{version}.arcxpack"
    build(source, out, pack_id="arcx-app", kind="app", version=version,
          min_app_version=VERSION, languages=["en"])  # fmt: skip
    sign(out, PRIVATE)
    return out


@pytest.fixture
def devices(tmp_path):
    """What tablets on the hub load: the web app, bundled build in `dist`."""
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("bundled app")
    web = FastAPI()
    serve_frontend(web, dist)
    return TestClient(web)


def test_an_app_pack_gives_devices_the_new_app_with_no_internet(tmp_path, devices):
    assert devices.get("/").text == "bundled app"
    res = _upload(_app_pack(tmp_path, NEWER, "new app"))
    assert res.status_code == 201 and res.json()["kind"] == "app"
    assert devices.get("/").text == "new app"  # no restart
    assert devices.get("/assets/index-new.js").status_code == 200
    assert devices.get("/assets/%2E%2E/%2E%2E/state.json").status_code == 404
    assert client.post("/api/packs/app/rollback").status_code == 200
    assert devices.get("/").text == "bundled app"


def test_once_the_hub_is_updated_past_an_app_pack_its_own_app_is_served(
    tmp_path, devices, monkeypatch
):
    _upload(_app_pack(tmp_path, NEWER, "new app"))
    monkeypatch.setattr(packs, "VERSION", NEWER)  # the hub's own app caught up
    assert devices.get("/").text == "bundled app"
