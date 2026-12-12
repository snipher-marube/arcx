"""The "Let tablets and phones connect" switch: hub mode from the app, no settings to edit."""

import os

import pytest
from fastapi.testclient import TestClient

import launcher
from config import settings
from main import app
from routers import hub as hub_router
from services import hub_network, pins
from services.db import Database

client = TestClient(app)


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_PATH", tmp_path / "arcx.db")
    # load() may set ARCX_HOST: make sure the test leaves it as it found it.
    monkeypatch.setenv("ARCX_HOST", "127.0.0.1")
    monkeypatch.delenv("ARCX_HOST")
    return tmp_path


def test_the_switch_is_saved_and_read_at_start(data):
    db = data / "arcx.db"
    assert not hub_network.saved(db)
    hub_network.save(db, True)
    hub_network.load(db)
    assert os.environ["ARCX_HOST"] == "0.0.0.0"
    hub_network.save(db, False)
    assert not hub_network.saved(db)


def test_a_host_set_by_hand_wins(data, monkeypatch):
    hub_network.save(data / "arcx.db", True)
    monkeypatch.setenv("ARCX_HOST", "192.168.1.20")
    hub_network.load(data / "arcx.db")
    assert os.environ["ARCX_HOST"] == "192.168.1.20"


def test_a_pin_chosen_in_the_app_counts(data):
    db_path = data / "arcx.db"
    assert not hub_network.pin_chosen(db_path)  # no database yet
    db = Database(db_path)
    db.init()
    assert not hub_network.pin_chosen(db_path)
    pins.setup(db, "2580")
    assert hub_network.pin_chosen(db_path)


def test_hub_mode_starts_from_the_switch_with_a_pin_chosen_in_the_app(data, monkeypatch):
    db = Database(data / "arcx.db")
    db.init()
    pins.setup(db, "2580")
    hub_network.save(db.path, True)
    monkeypatch.setenv("DATABASE_PATH", str(db.path))
    monkeypatch.setenv("FRONTEND_DIST", str(data / "dist"))
    monkeypatch.delenv("ARCX_ADMIN_PIN", raising=False)
    monkeypatch.setenv("ARCX_PORT", str(launcher.free_port()))
    monkeypatch.setattr(launcher, "port_file", lambda: data / "port")
    monkeypatch.setattr(launcher, "open_when_ready", lambda port: None)
    monkeypatch.setattr(launcher, "ensure_model", lambda *a, **k: None)
    monkeypatch.setattr(launcher, "lan_addresses", lambda: ["192.168.1.20"])
    started = {}
    monkeypatch.setattr("uvicorn.run", lambda app, host, port, **k: started.update(host=host))
    launcher.main()
    assert started == {"host": "0.0.0.0"}


def test_the_switch_only_changes_on_the_computer_itself(data):
    res = client.put("/api/hub/network", json={"on": True})  # the test client isn't local
    assert res.status_code == 403
    assert not hub_network.saved(data / "arcx.db")


def test_switching_on_and_the_addresses_to_open(data, monkeypatch):
    monkeypatch.setattr(hub_router, "LOCAL_CLIENTS", {"testclient"})
    res = client.put("/api/hub/network", json={"on": True}).json()
    assert res == {"on": False, "saved": True, "addresses": []}  # from the next start
    monkeypatch.setattr(settings, "ARCX_HOST", "0.0.0.0")
    monkeypatch.setattr(hub_network, "lan_addresses", lambda: ["192.168.1.20"])
    got = client.get("http://localhost:8765/api/hub/network").json()
    assert got["addresses"] == ["http://192.168.1.20:8765/"]


@pytest.mark.real_pins
def test_only_the_hub_admin_sees_the_switch(monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    assert client.get("/api/hub/network").status_code == 401
