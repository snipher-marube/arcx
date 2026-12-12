"""Hub health (PR-31): version, active packs, storage, uptime, battery, last export."""

from fastapi.testclient import TestClient

from main import app
from services import hub_health, packs
from version import VERSION

client = TestClient(app)


def test_the_health_screen_says_how_the_hub_is_doing(db, monkeypatch):
    monkeypatch.setattr(hub_health, "battery", lambda: hub_health.Battery(80, True))
    lessons = packs.Installed("kenya-g1", "1.1.0", ["en"], "t")
    monkeypatch.setattr(
        packs,
        "state",
        lambda: {"content": {"active": lessons, "previous": None}, "audio": {"active": None}},
    )
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO outbox (kind, ref, payload, created_at, exported_at) VALUES
               ('class-week', '1/2027-01-04', '{}', 't', '2027-01-11T08:00:00+00:00'),
               ('class-week', '1/2027-01-11', '{}', 't', NULL)"""
        )
    body = client.get("/api/hub/health").json()
    assert body["version"] == VERSION and body["uptime_seconds"] >= 0
    assert body["packs"] == [{"kind": "content", "id": "kenya-g1", "version": "1.1.0"}]
    storage = body["storage"]
    assert 0 < storage["free_bytes"] <= storage["total_bytes"] and storage["database_bytes"] > 0
    assert body["battery"] == {"percent": 80, "charging": True}
    assert body["last_export"] == "2027-01-11T08:00:00+00:00"


def _supply(root, name, kind, capacity="", status=""):
    folder = root / name
    folder.mkdir()
    (folder / "type").write_text(f"{kind}\n")
    (folder / "capacity").write_text(capacity)
    (folder / "status").write_text(status)


def test_the_battery_is_read_from_linux_and_mains_only_is_none(tmp_path):
    _supply(tmp_path, "AC", "Mains")
    assert hub_health.battery(tmp_path) is None
    _supply(tmp_path, "BAT0", "Battery", "37\n", "Discharging\n")
    assert hub_health.battery(tmp_path) == hub_health.Battery(37, False)
    assert hub_health.battery(tmp_path / "missing") is None
