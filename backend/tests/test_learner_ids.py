"""Stable learner ids: public_id and learner_code, nicknames unique per class."""

import re
import sqlite3
import uuid

from fastapi.testclient import TestClient

from main import app
from services import learners as learners_service
from services import migrations
from services.db import Database

client = TestClient(app)
CODE = re.compile(r"^[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}$")


def _learner(nickname, class_id=None):
    return client.post("/api/learners", json={"nickname": nickname, "class_id": class_id})


def _class(name):
    return client.post("/api/classes", json={"name": name}).json()["id"]


# --- The upgrade -------------------------------------------------------------------


def test_upgrading_gives_every_learner_ids_and_keeps_their_answers(tmp_path):
    path = tmp_path / "arcx.db"
    migrations.upgrade(path, migrations.MIGRATIONS[:1])  # version 7, before this change
    with sqlite3.connect(path) as conn:
        conn.execute("INSERT INTO learners VALUES (1, 'Simba', 'lion', 'x', 1)")
        conn.execute("INSERT INTO learners VALUES (2, 'Amina', NULL, 'y', 1)")
        conn.execute(
            """INSERT INTO problems (id, learner_id, skill_id, kind, question, operands,
               answer, seed, created_at) VALUES ('p1', 2, 's', 'add', 'q', '[1]', 1, 1, 'x')"""
        )
    Database(path).init()
    with sqlite3.connect(path) as conn:
        rows = conn.execute(
            "SELECT id, nickname, avatar, created_at, class_id, public_id, learner_code "
            "FROM learners ORDER BY id"
        ).fetchall()
        assert [r[:5] for r in rows] == [(1, "Simba", "lion", "x", 1), (2, "Amina", None, "y", 1)]
        assert len({r[5] for r in rows}) == 2 and all(uuid.UUID(r[5]).version == 4 for r in rows)
        assert len({r[6] for r in rows}) == 2 and all(CODE.match(r[6]) for r in rows)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        # Deleting a learner still removes their problems (the foreign key survived).
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM learners WHERE id = 2")
        assert conn.execute("SELECT COUNT(*) FROM problems").fetchone()[0] == 0


# --- Nicknames per class -----------------------------------------------------------


def test_the_same_nickname_can_be_used_in_another_class_but_not_the_same_one():
    other = _class("Grade 2")
    assert _learner("Amina").status_code == 201
    assert _learner("Amina", other).status_code == 201
    assert _learner("amina", other).status_code == 409


def test_a_clashing_learner_code_is_replaced(monkeypatch):
    codes = iter(["AAAAAA", "AAAAAA", "BBBBBB"])
    monkeypatch.setattr(learners_service, "new_learner_code", lambda: next(codes))
    assert _learner("Simba").json()["learner_code"] == "AAAAAA"
    assert _learner("Amina").json()["learner_code"] == "BBBBBB"


# --- The API takes either id -------------------------------------------------------


def test_new_learners_get_a_public_id_and_a_code():
    body = _learner("Simba").json()
    assert uuid.UUID(body["public_id"]).version == 4
    assert CODE.match(body["learner_code"])
    assert client.get("/api/learners").json()[0]["public_id"] == body["public_id"]


def test_learner_routes_work_with_public_id_and_integer_id():
    body = _learner("Simba").json()
    for ref in (body["public_id"], body["id"]):
        assert client.get(f"/api/learners/{ref}").json()["id"] == body["id"]
        for path in ("progress", "next-skill", "path", "reviews"):
            assert client.get(f"/api/learners/{ref}/{path}").status_code == 200, path


def test_lessons_and_placement_record_for_a_public_id(db):
    public_id = _learner("Simba").json()["public_id"]
    res = client.post(
        "/api/lesson/problems", json={"skill_id": "add-within-10", "learner_id": public_id}
    )
    assert res.status_code == 201
    client.post(f"/api/lesson/problems/{res.json()['id']}/answer", json={"answer": 0})
    assert client.get(f"/api/learners/{public_id}/progress").json()[0]["problems"] == 1
    assert client.post(f"/api/learners/{public_id}/placement").status_code == 201
    assert client.get(f"/api/learners/{public_id}/placement").status_code == 404  # not finished


def test_unknown_public_ids_are_404_and_bad_ids_are_422():
    unknown = str(uuid.uuid4())
    assert client.get(f"/api/learners/{unknown}").status_code == 404
    assert client.delete(f"/api/learners/{unknown}").status_code == 404
    assert client.post(f"/api/learners/{unknown}/placement").status_code == 404
    res = client.post("/api/lesson/problems", json={"skill_id": "add-within-10",
                                                    "learner_id": unknown})  # fmt: skip
    assert res.status_code == 404
    assert client.get("/api/learners/not-an-id").status_code == 422


def test_delete_by_public_id():
    public_id = _learner("Simba").json()["public_id"]
    assert client.delete(f"/api/learners/{public_id}").status_code == 204
    assert client.get("/api/learners").json() == []
