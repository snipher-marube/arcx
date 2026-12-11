"""Packs on the hub: import, activate without restarting, roll back, and refuse bad packs."""

import shutil

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from services import hub_pin, pack_format, packs
from services.pack_format import build, new_key, sign
from services.skill_map import SKILLS_DIR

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
    tmp_path, version, name="Add within 10", min_app="0.1.0", drop=None, kind="content"
):
    """A signed content pack: the bundled skills, with add-within-10 renamed to `name`."""
    source = tmp_path / f"src-{version}-{kind}"
    shutil.copytree(SKILLS_DIR, source / "skills")
    addition = source / "skills" / "addition.yaml"
    addition.write_text(addition.read_text().replace("name: Add within 10", f"name: {name}", 1))
    if drop:
        (source / "skills" / drop).unlink()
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
        (lambda t: _content_pack(t, "1.0.0", kind="app"), "can't be imported"),
        (lambda t: _content_pack(t, "1.0.0", drop="money.yaml"), "leave out"),
        (lambda t: _content_pack(t, "1.0.0", name="[broken"), "skills have problems"),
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


def test_packs_are_for_grown_ups(monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    assert client.get("/api/packs").status_code == 401
    assert client.post("/api/packs/content/rollback").status_code == 401
    auth = {"Authorization": f"Bearer {hub_pin.issue_token()}"}
    assert client.get("/api/packs", headers=auth).status_code == 200
