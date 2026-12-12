"""Exports for the county (PR-25): off by default, signed and encrypted, marked only
once delivered, and the same file imported twice stores nothing twice."""

import base64
import json

import pytest
from fastapi.testclient import TestClient
from nacl.public import PrivateKey

from config import settings
from main import app
from services import exports
from tests.test_aggregates import NAMES, school  # noqa: F401 (a fixture)
from tools import export as county_tool

client = TestClient(app)
COUNTY = PrivateKey.generate()
COUNTY_PRIVATE = base64.b64encode(bytes(COUNTY)).decode()


@pytest.fixture
def stick(tmp_path, monkeypatch):
    folder = tmp_path / "media" / "head" / "USB"
    folder.mkdir(parents=True)
    monkeypatch.setattr(exports, "usb_folders", lambda: [folder])
    return folder


@pytest.fixture
def switched_on(school, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "DATABASE_PATH", tmp_path / "data" / "arcx.db")
    monkeypatch.setattr(settings, "ARCX_EXPORT", True)
    monkeypatch.setattr(
        exports, "county_key", lambda: base64.b64encode(bytes(COUNTY.public_key)).decode()
    )
    return school


def _waiting():
    return client.get("/api/exports").json()["waiting"]


def test_exports_are_off_by_default(school, stick):  # noqa: F811
    assert settings.ARCX_EXPORT is False and exports.county_key() is None
    assert client.get("/api/exports").json() == {
        "off": "off",
        "waiting": 0,
        "can_upload": False,
        "hub_key": None,
    }
    assert client.post("/api/exports/usb", json={"path": str(stick)}).status_code == 409
    assert list(stick.iterdir()) == []


def test_switched_on_without_the_county_key_still_exports_nothing(school, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "ARCX_EXPORT", True)
    assert client.get("/api/exports").json()["off"] == "no-county-key"


def test_a_usb_export_only_the_county_can_read_and_twice_stores_once(switched_on, stick, tmp_path):
    assert _waiting() == 8  # Grade 2 East's last 8 finished weeks; Grade 1 is too small
    hub_key = client.get("/api/exports").json()["hub_key"]
    res = client.post("/api/exports/usb", json={"path": str(stick)}).json()
    assert res["summaries"] == 8
    data = (stick / res["file"].rsplit("/", 1)[1]).read_bytes()
    assert not any(name.encode() in data for name in NAMES)  # encrypted
    assert _waiting() == 0
    assert client.post("/api/exports/usb", json={"path": str(stick)}).json()["summaries"] == 0

    store = {}  # the county's: one row per (hub, kind, ref)
    for _ in range(2):
        hub, items = exports.read(data, COUNTY_PRIVATE)
        assert hub == hub_key  # what the county registers
        store |= {(hub, i["kind"], i["ref"]): i["payload"] for i in items}
    assert len(store) == 8

    with pytest.raises(exports.ExportError):  # another county's key can't read it
        exports.read(data, base64.b64encode(bytes(PrivateKey.generate())).decode())
    file = json.loads(data)
    file["data"] = file["data"][:-8] + "AAAAAAA="
    with pytest.raises(exports.ExportError):  # changed on the way
        exports.read(json.dumps(file).encode(), COUNTY_PRIVATE)


def test_nothing_is_marked_until_it_is_delivered(switched_on, stick, monkeypatch):
    def full(*a):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(exports, "to_usb", full)
    res = client.post("/api/exports/usb", json={"path": str(stick)})
    assert res.status_code == 507 and "No space" in res.json()["detail"]
    assert _waiting() == 8

    monkeypatch.setattr(settings, "COUNTY_URL", "https://county.example/arcx")
    sent = []

    def down(export, url):
        raise exports.ExportError("Couldn't reach the county service: timed out")

    monkeypatch.setattr(exports, "upload", down)
    assert client.post("/api/exports/upload").status_code == 502
    assert _waiting() == 8
    monkeypatch.setattr(exports, "upload", lambda export, url: sent.append((url, export.data)))
    assert client.post("/api/exports/upload").json()["summaries"] == 8
    assert sent[0][0] == "https://county.example/arcx" and _waiting() == 0


def test_upload_needs_a_county_address(switched_on):
    assert client.post("/api/exports/upload").status_code == 409


def test_only_a_plugged_in_stick_can_be_written(switched_on, stick, tmp_path):
    other = tmp_path / "elsewhere"
    other.mkdir()
    assert client.post("/api/exports/usb", json={"path": str(other)}).status_code == 404


def test_the_county_tool_makes_a_key_and_reads_a_file(switched_on, stick, tmp_path, capsys):
    key = tmp_path / "county.key"
    assert county_tool.main(["keygen", "--out", str(key)]) == 0
    assert county_tool.main(["keygen", "--out", str(key)]) == 1  # never overwrites
    key.write_text(COUNTY_PRIVATE)
    capsys.readouterr()
    res = client.post("/api/exports/usb", json={"path": str(stick)}).json()
    assert county_tool.main(["read", res["file"], "--key", str(key)]) == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(lines) == 8 and {r["kind"] for r in lines} == {"class-week"}
    assert lines[0]["hub"] and "2026-03-02" in {r["ref"].split("/")[1] for r in lines}


@pytest.mark.real_pins
def test_exports_are_for_grown_ups(monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    assert client.get("/api/exports").status_code == 401
    assert client.post("/api/exports/upload").status_code == 401
