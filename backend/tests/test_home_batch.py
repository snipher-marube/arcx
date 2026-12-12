"""Home practice (PR-32): a batch of problems to practise offline, whose answers come
back later without duplicates and count on the day they were given."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from services import hub_pin, learner_sign_in
from services.difficulty import difficulty
from services.problems import Problem
from services.skill_map import load_skill_map

client = TestClient(app)


def _learner(nickname="Amani"):
    return client.post("/api/learners", json={"nickname": nickname}).json()


def _batch(learner, count=6, **kw):
    return client.post(
        "/api/lesson/home-batch", json={"learner_id": learner["public_id"], "count": count}, **kw
    )


def test_a_batch_has_answers_and_hints_and_steps_from_easy_to_hard():
    res = _batch(_learner(), count=9)
    assert res.status_code == 201
    batch = res.json()
    assert batch["skill_id"] == "count-to-20"  # a new learner's first skill
    assert len(batch["problems"]) == 9
    for p in batch["problems"]:
        assert isinstance(p["answer"], int) and p["hints"][0]["step"] == "nudge"
    skill = load_skill_map().get(batch["skill_id"])
    levels = [
        difficulty(
            Problem(p["skill_id"], p["kind"], "", tuple(p["operands"]), p["answer"]), skill
        ).level
        for p in batch["problems"]
    ]
    assert sum(levels[:3]) < sum(levels[-3:])  # easy first, hard last


def test_taking_a_batch_home_shows_no_practice_until_answered(db):
    learner = _learner()
    batch = _batch(learner).json()
    progress = f"/api/learners/{learner['public_id']}/progress"
    assert client.get(progress).json() == []
    p = batch["problems"][0]
    client.post(f"/api/lesson/problems/{p['id']}/answer", json={"answer": p["answer"]})
    (row,) = client.get(progress).json()
    assert (row["problems"], row["correct"]) == (1, 1)


def test_answers_replayed_later_count_once_on_the_day_they_were_given(db):
    learner = _learner()
    batch = _batch(learner, count=2).json()
    made = datetime.now(UTC) - timedelta(days=2)
    with db.connect() as conn:  # taken home two days ago
        conn.execute("UPDATE problems SET created_at = ?", (made.isoformat(timespec="seconds"),))
    yesterday = datetime.now(UTC) - timedelta(days=1)
    device = str(uuid.uuid4())
    first, second = batch["problems"]
    body = {"answer": first["answer"], "device_id": device, "seq": 1,
            "answered_at": yesterday.isoformat()}  # fmt: skip
    url = f"/api/lesson/problems/{first['id']}/answer"
    assert client.post(url, json=body).status_code == 200
    assert client.post(url, json=body).status_code == 409  # sent again: saved once
    # A clock far off can't move an answer before the problem was made, or into the future.
    for seq, when in ((2, made - timedelta(days=30)), (3, datetime.now(UTC) + timedelta(days=9))):
        body = {"answer": 0, "device_id": device, "seq": seq, "answered_at": when.isoformat()}
        client.post(f"/api/lesson/problems/{second['id']}/answer", json=body)
    with db.connect() as conn:
        times = [r[0] for r in conn.execute("SELECT created_at FROM attempts ORDER BY id")]
    assert times[0] == yesterday.isoformat(timespec="seconds")
    assert times[1] == made.isoformat(timespec="seconds")
    assert times[2] <= datetime.now(UTC).isoformat(timespec="seconds")


def test_answered_at_needs_a_time_zone():
    learner = _learner()
    p = _batch(learner, count=1).json()["problems"][0]
    body = {"answer": 1, "answered_at": "2027-01-01T08:00:00"}
    assert client.post(f"/api/lesson/problems/{p['id']}/answer", json=body).status_code == 422


@pytest.mark.parametrize("count", [0, 31])
def test_batch_size_is_limited(count):
    assert _batch(_learner(), count=count).status_code == 422


@pytest.mark.real_pins
def test_only_the_learner_or_a_grown_up_takes_their_batch(db, monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    grown_up = {"Authorization": f"Bearer {hub_pin.issue_token()}"}
    amani = client.post("/api/learners", json={"nickname": "Amani"}, headers=grown_up).json()
    baraka = client.post("/api/learners", json={"nickname": "Baraka"}, headers=grown_up).json()
    as_baraka = {"Authorization": f"Bearer {learner_sign_in.issue_token(baraka['public_id'])}"}
    as_amani = {"Authorization": f"Bearer {learner_sign_in.issue_token(amani['public_id'])}"}
    assert _batch(amani).status_code == 401
    assert _batch(amani, headers=as_baraka).status_code == 401
    assert _batch(amani, headers=as_amani).status_code == 201
