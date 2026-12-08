"""Attempts ready for sync: device, session and seq on every new answer, append-only."""

import sqlite3
import uuid

import pytest
from fastapi.testclient import TestClient

from main import app
from services import migrations
from services.db import Database
from services.problem_store import ProblemStore
from services.problems import Problem

client = TestClient(app)
SEVEN_PLUS_FIVE = Problem("add-within-20", "add", "7 + 5 = ?", (7, 5), 12)
DEVICE, OTHER_DEVICE, SESSION = (str(uuid.uuid4()) for _ in range(3))


def _answer(problem_id, answer, **source):
    return client.post(
        f"/api/lesson/problems/{problem_id}/answer", json={"answer": answer, **source}
    )


def _attempts(db):
    with db.connect() as conn:
        return [
            dict(r)
            for r in conn.execute(
                "SELECT given, misconception, device_id, session_id, seq FROM attempts ORDER BY id"
            )
        ]


# --- The upgrade -------------------------------------------------------------------


def test_upgrading_keeps_old_attempts_with_empty_sync_fields(tmp_path):
    path = tmp_path / "arcx.db"
    migrations.upgrade(path, migrations.MIGRATIONS[:2])  # version 8, before this change
    with sqlite3.connect(path) as conn:
        conn.execute(
            """INSERT INTO problems (id, skill_id, kind, question, operands, answer, seed,
               created_at) VALUES ('p1', 's', 'add', 'q', '[7, 5]', 12, 1, 'x')"""
        )
        conn.execute("INSERT INTO attempts VALUES (1, 'p1', 75, 0, 'joined-digits', 'x')")
    Database(path).init()
    with sqlite3.connect(path) as conn:
        row = conn.execute(
            "SELECT given, misconception, device_id, session_id, seq, pack_version FROM attempts"
        ).fetchone()
    assert row == (75, "joined-digits", None, None, None, None)


def test_attempts_are_append_only_but_can_be_deleted(db):
    pid = ProblemStore(db).add(SEVEN_PLUS_FIVE).id
    ProblemStore(db).record_attempt(pid, 75, False, "joined-digits")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"), db.connect() as conn:
        conn.execute("UPDATE attempts SET correct = 1")
    with db.connect() as conn:  # resetting progress and deleting learners still work
        conn.execute("DELETE FROM attempts")


# --- Answers record where they came from -------------------------------------------


def test_an_answer_records_its_device_session_seq_and_mistake(db):
    pid = ProblemStore(db).add(SEVEN_PLUS_FIVE).id
    assert _answer(pid, 75, device_id=DEVICE, session_id=SESSION, seq=1).status_code == 200
    assert _answer(pid, 12, device_id=DEVICE, session_id=SESSION, seq=2).json()["correct"]
    assert _attempts(db) == [
        {"given": 75, "misconception": "joined-digits", "device_id": DEVICE,
         "session_id": SESSION, "seq": 1},
        {"given": 12, "misconception": None, "device_id": DEVICE, "session_id": SESSION,
         "seq": 2},
    ]  # fmt: skip


def test_the_same_answer_sent_twice_is_saved_once(db):
    pid = ProblemStore(db).add(SEVEN_PLUS_FIVE).id
    assert _answer(pid, 75, device_id=DEVICE, seq=5).status_code == 200
    res = _answer(pid, 75, device_id=DEVICE, seq=5)
    assert res.status_code == 409
    assert res.json()["detail"] == "This answer was already saved."
    assert _answer(pid, 75, device_id=OTHER_DEVICE, seq=5).status_code == 200  # another device
    assert [a["device_id"] for a in _attempts(db)] == [DEVICE, OTHER_DEVICE]


def test_older_clients_without_a_device_still_work(db):
    pid = ProblemStore(db).add(SEVEN_PLUS_FIVE).id
    assert _answer(pid, 75).status_code == 200
    assert _answer(pid, 76).status_code == 200
    assert [a["seq"] for a in _attempts(db)] == [None, None]


@pytest.mark.parametrize(
    "source",
    [{"device_id": DEVICE}, {"seq": 1}, {"device_id": "not-a-uuid", "seq": 1},
     {"device_id": DEVICE, "seq": -1}],
)  # fmt: skip
def test_incomplete_or_bad_device_fields_are_refused(db, source):
    pid = ProblemStore(db).add(SEVEN_PLUS_FIVE).id
    assert _answer(pid, 75, **source).status_code == 422


def test_placement_answers_record_their_device_too(db):
    learner = client.post("/api/learners", json={"nickname": "Simba"}).json()
    step = client.post(f"/api/learners/{learner['public_id']}/placement").json()
    body = {"problem_id": step["problem"]["id"], "answer": 0, "device_id": DEVICE, "seq": 9}
    url = f"/api/placement/{step['placement_id']}/answer"
    assert client.post(url, json=body).status_code == 200
    assert [(a["device_id"], a["seq"]) for a in _attempts(db)] == [(DEVICE, 9)]
