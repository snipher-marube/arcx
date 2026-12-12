"""Learners sign in with their card and 3 secret pictures (services/learner_sign_in.py):
only they, or a grown-up, can see or add to their progress."""

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from services import hub_pin, learner_sign_in

client = TestClient(app)
pytestmark = pytest.mark.real_pins


@pytest.fixture
def grown_up(monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    monkeypatch.setattr(learner_sign_in, "limiter", hub_pin.WrongPinLimiter())
    return {"Authorization": f"Bearer {hub_pin.issue_token()}"}


def _card(grown_up, nickname="Amani"):
    res = client.post("/api/learners", json={"nickname": nickname}, headers=grown_up)
    assert res.status_code == 201
    return res.json()


def _sign_in(learner, pictures):
    return client.post(f"/api/learners/{learner['public_id']}/sign-in", json={"pictures": pictures})


def test_only_grown_ups_make_cards_and_see_the_pictures(grown_up):
    assert client.post("/api/learners", json={"nickname": "Amani"}).status_code == 401
    amani = _card(grown_up)
    assert len(amani["pictures"]) == 3
    assert set(amani["pictures"]) <= set(learner_sign_in.PICTURES)
    (card,) = client.get("/api/learners").json()  # the card screen: no secrets
    assert card["pictures"] is None and card["learner_code"] == ""
    (seen,) = client.get("/api/learners", headers=grown_up).json()
    assert seen["pictures"] == amani["pictures"] and seen["learner_code"]


def test_a_learner_signs_in_with_their_pictures_and_reaches_only_their_own(grown_up):
    amani, baraka = _card(grown_up), _card(grown_up, "Baraka")
    res = _sign_in(amani, amani["pictures"])
    assert res.status_code == 200
    me = {"Authorization": f"Bearer {res.json()['token']}"}
    assert client.get(f"/api/learners/{amani['public_id']}/path", headers=me).status_code == 200
    assert client.get(f"/api/learners/{baraka['public_id']}/path", headers=me).status_code == 401
    problem = {"skill_id": "add-within-10", "learner_id": baraka["public_id"]}
    assert client.post("/api/lesson/problems", json=problem, headers=me).status_code == 401
    problem["learner_id"] = amani["public_id"]
    assert client.post("/api/lesson/problems", json=problem, headers=me).status_code == 201
    # A learner's token opens no grown-ups' screen.
    assert client.get("/api/overview", headers=me).status_code == 401


def test_wrong_pictures_lock_that_card_on_that_device_for_a_while(grown_up):
    amani, baraka = _card(grown_up), _card(grown_up, "Baraka")
    wrong = [p for p in learner_sign_in.PICTURES if p not in amani["pictures"]][:3]
    for _ in range(hub_pin.MAX_WRONG):
        assert _sign_in(amani, wrong).status_code == 401
    locked = _sign_in(amani, amani["pictures"])
    assert locked.status_code == 429 and int(locked.headers["Retry-After"]) > 0
    assert _sign_in(baraka, baraka["pictures"]).status_code == 200  # other cards still work
    # New pictures from the teacher end the wait.
    new = client.post(f"/api/learners/{amani['public_id']}/pictures", headers=grown_up).json()
    assert _sign_in(amani, new["pictures"]).status_code == 200


def test_a_teacher_gives_new_pictures(grown_up):
    amani = _card(grown_up)
    url = f"/api/learners/{amani['public_id']}/pictures"
    assert client.post(url).status_code == 401
    new = client.post(url, headers=grown_up).json()["pictures"]
    if new != amani["pictures"]:  # 1 in 1,728 they come out the same
        assert _sign_in(amani, amani["pictures"]).status_code == 401
    assert _sign_in(amani, new).status_code == 200


def _forged(token):
    return token[:-1] + ("1" if token.endswith("0") else "0")


@pytest.mark.parametrize(
    "token",
    [
        lambda pid: learner_sign_in.issue_token(pid, now=0),  # expired
        lambda pid: learner_sign_in.issue_token(pid).replace(pid, "0" * 36),  # another learner
        lambda pid: _forged(learner_sign_in.issue_token(pid)),
        lambda pid: "learner",
    ],
)
def test_tokens_that_are_refused(grown_up, token):
    amani = _card(grown_up)
    pid = amani["public_id"]
    me = {"Authorization": f"Bearer {token(pid)}"}
    assert client.get(f"/api/learners/{pid}/path", headers=me).status_code == 401
