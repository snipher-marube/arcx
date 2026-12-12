"""Grown-ups PINs chosen in the app (services/pins.py): always needed, chosen once on this
computer only, stored hashed, and settings win."""

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from routers import hub
from services import hub_pin, pins

client = TestClient(app)
pytestmark = pytest.mark.real_pins


@pytest.fixture
def here(monkeypatch):
    """Requests come from this computer (TestClient's own address counts as local)."""
    monkeypatch.setattr(hub, "LOCAL_CLIENTS", {"testclient"})
    monkeypatch.setattr(hub_pin, "limiter", hub_pin.WrongPinLimiter())


def _bearer(res):
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_the_first_pin_is_chosen_once_and_then_opens_the_screens(here, db):
    assert client.get("/api/overview").status_code == 401
    res = client.post("/api/hub/setup", json={"pin": "2580"})
    assert res.status_code == 201 and res.json()["roles"] == ["teacher", "hub"]
    assert client.get("/api/overview", headers=_bearer(res)).status_code == 200
    assert client.get("/api/hub").json()["needs_setup"] is False
    assert client.post("/api/hub/setup", json={"pin": "1111"}).status_code == 409
    assert client.post("/api/hub/unlock", json={"pin": "1111"}).status_code == 401
    assert client.post("/api/hub/unlock", json={"pin": "2580"}).status_code == 200
    with db.connect() as conn:
        stored = " ".join(str(v) for r in conn.execute("SELECT * FROM grown_up_pins") for v in r)
    assert "2580" not in stored  # hashed, never the PIN itself


def test_a_teachers_pin_chosen_too_opens_only_teaching(here):
    client.post("/api/hub/setup", json={"pin": "2580", "teacher_pin": "4713"})
    teacher = client.post("/api/hub/unlock", json={"pin": "4713"})
    assert teacher.json()["roles"] == ["teacher"]
    assert client.get("/api/packs", headers=_bearer(teacher)).status_code == 403
    assert client.get("/api/overview", headers=_bearer(teacher)).status_code == 200


def test_only_this_computer_may_choose_the_pin():
    res = client.post("/api/hub/setup", json={"pin": "2580"})  # from "testclient": not local
    assert res.status_code == 403
    assert client.get("/api/hub").json()["needs_setup"] is True


@pytest.mark.parametrize(
    "body", [{"pin": "12"}, {"pin": "12ab"}, {"pin": "2580", "teacher_pin": "2580"}]
)
def test_pins_that_are_refused(here, body):
    assert client.post("/api/hub/setup", json=body).status_code in (409, 422)
    assert client.get("/api/hub").json()["needs_setup"] is True


def test_settings_win_over_a_pin_chosen_in_the_app(here, db, monkeypatch):
    client.post("/api/hub/setup", json={"pin": "2580"})
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "9999")
    assert client.post("/api/hub/unlock", json={"pin": "2580"}).status_code == 401
    assert client.post("/api/hub/unlock", json={"pin": "9999"}).status_code == 200
    assert client.post("/api/hub/setup", json={"pin": "1234"}).status_code == 409


def test_a_forgotten_pin_is_reset_on_the_computer(here, db):
    client.post("/api/hub/setup", json={"pin": "2580"})
    assert pins.reset(db) == 1
    assert client.get("/api/hub").json()["needs_setup"] is True
