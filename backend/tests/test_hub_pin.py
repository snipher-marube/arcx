"""The grown-ups PIN: tokens, the wrong-PIN lockout, and which endpoints need it."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from config import Settings, settings
from dependencies import get_db
from main import app
from services import hub_pin, learner_sign_in
from services.learners import LearnerStore
from services.placement_store import PlacementStore

client = TestClient(app)
pytestmark = pytest.mark.real_pins


@pytest.fixture
def pin(monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    monkeypatch.setattr(hub_pin, "limiter", hub_pin.WrongPinLimiter())
    return "0123"


def _token() -> dict[str, str]:
    res = client.post("/api/hub/unlock", json={"pin": "0123"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def _learner(nickname: str = "Simba") -> int:
    return LearnerStore(app.dependency_overrides[get_db]()).create(nickname, "lion").id


def _signed_in(learner_id: int) -> dict:
    """The learner's own sign-in, as after tapping their card and pictures."""
    learner = LearnerStore(app.dependency_overrides[get_db]()).get(learner_id)
    return {"Authorization": f"Bearer {learner_sign_in.issue_token(learner.public_id)}"}


# --- Service -----------------------------------------------------------------------


def test_token_is_valid_until_it_expires():
    token = hub_pin.issue_token(now=1000)
    assert hub_pin.token_valid(token, now=1000)
    assert hub_pin.token_valid(token, now=1000 + hub_pin.TOKEN_SECONDS - 1)
    assert not hub_pin.token_valid(token, now=1000 + hub_pin.TOKEN_SECONDS)


@pytest.mark.parametrize("token", ["", "abc", "123.", "99999999999.deadbeef", ".x"])
def test_forged_tokens_are_refused(token):
    assert not hub_pin.token_valid(token, now=0)


def test_token_from_another_secret_is_refused():
    assert not hub_pin.token_valid(hub_pin.issue_token(now=0, secret=b"other"), now=0)


def test_limiter_locks_a_device_after_too_many_wrong_pins():
    limiter = hub_pin.WrongPinLimiter()
    for _ in range(hub_pin.MAX_WRONG):
        assert limiter.wait_seconds("a", now=0) == 0
        limiter.record("a", ok=False, now=0)
    assert limiter.wait_seconds("a", now=0) == hub_pin.LOCK_SECONDS
    assert limiter.wait_seconds("b", now=0) == 0  # other devices are not locked
    assert limiter.wait_seconds("a", now=hub_pin.LOCK_SECONDS) == 0


def test_right_pin_clears_the_wrong_count():
    limiter = hub_pin.WrongPinLimiter()
    for _ in range(hub_pin.MAX_WRONG - 1):
        limiter.record("a", ok=False, now=0)
    limiter.record("a", ok=True, now=0)
    limiter.record("a", ok=False, now=0)
    assert limiter.wait_seconds("a", now=0) == 0


@pytest.mark.parametrize("value", ["123", "123456789", "12a4", " 1234"])
def test_setting_rejects_pins_that_are_not_4_to_8_digits(value):
    with pytest.raises(ValidationError):
        Settings(ARCX_ADMIN_PIN=value)


def test_setting_accepts_a_pin_and_defaults_to_none():
    assert Settings(ARCX_ADMIN_PIN="00001234").ARCX_ADMIN_PIN == "00001234"
    assert Settings().ARCX_ADMIN_PIN is None


# --- API ---------------------------------------------------------------------------


def test_with_no_pin_yet_grown_up_screens_stay_locked_until_one_is_chosen():
    assert client.get("/api/hub").json() == {"needs_setup": True}
    assert client.post("/api/hub/unlock", json={"pin": "1234"}).status_code == 409
    learner = _learner()
    res = client.get("/api/overview")
    assert res.status_code == 401 and "Choose a grown-ups PIN" in res.json()["detail"]
    assert client.delete(f"/api/learners/{learner}").status_code == 401


def test_hub_reports_no_setup_needed_with_a_pin(pin):
    assert client.get("/api/hub").json() == {"needs_setup": False}


def test_wrong_pin_is_401_then_locked_out(pin):
    for _ in range(hub_pin.MAX_WRONG):
        assert client.post("/api/hub/unlock", json={"pin": "9999"}).status_code == 401
    res = client.post("/api/hub/unlock", json={"pin": pin})
    assert res.status_code == 429
    assert int(res.headers["Retry-After"]) > 0


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/overview"),
        ("delete", "/api/learners/{id}"),
        ("delete", "/api/learners/{id}/progress"),
        ("post", "/api/update/install"),
        ("get", "/api/hub/health"),
    ],
)
def test_grown_up_endpoints_need_a_valid_token(pin, method, path):
    url = path.format(id=_learner())
    assert getattr(client, method)(url).status_code == 401
    bad = {"Authorization": "Bearer 1.abc"}
    assert getattr(client, method)(url, headers=bad).status_code == 401
    # With the token the request gets past the PIN (install may still fail for other reasons).
    assert getattr(client, method)(url, headers=_token()).status_code != 401


def test_learner_endpoints_are_for_that_learner_or_a_grown_up(pin):
    learner, other = _learner(), _learner("Baraka")
    assert client.get("/api/learners").status_code == 200  # the cards to tap
    url = f"/api/learners/{learner}/progress"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=_signed_in(other)).status_code == 401
    assert client.get(url, headers=_signed_in(learner)).status_code == 200
    assert client.get(url, headers=_token()).status_code == 200
    assert client.get("/api/hub").status_code == 200


def test_first_placement_is_open_but_rerun_needs_the_pin(pin, db):
    learner = _learner()
    me = _signed_in(learner)
    started = client.post(f"/api/learners/{learner}/placement", headers=me)
    assert started.status_code == 201
    # Finish that check, so the next one is a re-run.
    PlacementStore(db).finish(started.json()["placement_id"], "done", [])
    assert client.post(f"/api/learners/{learner}/placement", headers=me).status_code == 401
    res = client.post(f"/api/learners/{learner}/placement", headers=_token())
    assert res.status_code == 201


# --- Hub mode (ARCX_HOST) ----------------------------------------------------------


def test_lan_refusal_only_without_a_pin_on_the_network():
    assert hub_pin.lan_refusal("127.0.0.1", False) is None
    assert hub_pin.lan_refusal("0.0.0.0", True) is None
    assert "ARCX_ADMIN_PIN" in hub_pin.lan_refusal("0.0.0.0", False)


def test_host_and_port_settings(monkeypatch):
    for key in ("ARCX_HOST", "ARCX_PORT"):
        monkeypatch.delenv(key, raising=False)
    assert (Settings().ARCX_HOST, Settings().ARCX_PORT) == ("127.0.0.1", 8765)
    assert Settings(ARCX_HOST="0.0.0.0", ARCX_PORT=8000).ARCX_HOST == "0.0.0.0"


@pytest.mark.parametrize("bad", [{"ARCX_HOST": "192.168.1.5"}, {"ARCX_PORT": 0}])
def test_host_and_port_settings_reject_bad_values(bad):
    with pytest.raises(ValidationError):
        Settings(**bad)


def test_make_start_refuses_hub_mode_without_a_pin(tmp_path):
    # `fastapi run` imports main; it must stop before serving anything.
    env = {**os.environ, "ARCX_HOST": "0.0.0.0", "DATABASE_PATH": str(tmp_path / "a.db")}
    env.pop("ARCX_ADMIN_PIN", None)
    result = subprocess.run(
        [sys.executable, "-c", "import main"],
        env=env,
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "ARCX_ADMIN_PIN" in result.stderr


# --- Two PINs: teachers and whoever runs the hub ---------------------------------------

TEACHING = [("get", "/api/overview"), ("delete", "/api/learners/{id}/progress")]
RUNNING = [("get", "/api/packs"), ("get", "/api/hub/health"), ("get", "/api/usage"),
           ("get", "/api/exports"), ("post", "/api/update/install")]  # fmt: skip


@pytest.fixture
def two_pins(pin, monkeypatch):
    monkeypatch.setattr(settings, "ARCX_TEACHER_PIN", "4567")


def _unlock(code):
    res = client.post("/api/hub/unlock", json={"pin": code}).json()
    return res["roles"], {"Authorization": f"Bearer {res['token']}"}


def test_one_pin_opens_everything_as_before(pin):
    roles, headers = _unlock("0123")
    assert roles == ["teacher", "hub"]
    learner = _learner()
    for method, path in TEACHING + RUNNING:
        url = path.format(id=learner)
        assert getattr(client, method)(url, headers=headers).status_code not in (401, 403), path


def test_with_two_pins_each_opens_only_its_own_screens(two_pins):
    teacher_roles, teacher = _unlock("4567")
    hub_roles, hub = _unlock("0123")
    assert (teacher_roles, hub_roles) == (["teacher"], ["hub"])
    learner = _learner()
    for method, path in TEACHING:
        url = path.format(id=learner)
        assert getattr(client, method)(url, headers=hub).status_code == 403, path
        assert getattr(client, method)(url, headers=teacher).status_code not in (401, 403), path
    for method, path in RUNNING:
        assert getattr(client, method)(path, headers=teacher).status_code == 403, path
        assert getattr(client, method)(path, headers=hub).status_code not in (401, 403), path
    assert "the hub's PIN" in client.get("/api/packs", headers=teacher).json()["detail"]


def test_a_token_cannot_be_changed_to_another_role():
    teacher = hub_pin.issue_token("teacher", now=0)
    forged = "hub" + teacher.removeprefix("teacher")
    assert hub_pin.token_role(teacher, now=0) == "teacher"
    assert hub_pin.token_role(forged, now=0) is None


@pytest.mark.parametrize(
    ("values", "problem"),
    [
        ({"ARCX_TEACHER_PIN": "4567"}, "needs ARCX_ADMIN_PIN"),
        ({"ARCX_ADMIN_PIN": "4567", "ARCX_TEACHER_PIN": "4567"}, "must differ"),
    ],
)
def test_teacher_pin_settings_that_are_refused(values, problem):
    with pytest.raises(ValidationError, match=problem):
        Settings(**values)


def test_tokens_still_work_after_a_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_PATH", tmp_path / "arcx.db")
    token = hub_pin.issue_token("teacher")
    assert (tmp_path / "token.key").stat().st_mode & 0o777 == 0o600
    hub_pin._load_secret.cache_clear()  # a restart: the key is read again from disk
    assert hub_pin.token_role(token) == "teacher"
    (tmp_path / "token.key").unlink()  # a new key signs everyone out
    hub_pin._load_secret.cache_clear()
    assert hub_pin.token_role(token) is None
