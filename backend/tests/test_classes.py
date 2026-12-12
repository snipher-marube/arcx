"""Schools and classes: the upgrade, the classes API, and learners per class."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from services import migrations
from services.db import Database

client = TestClient(app)


def _learner(nickname, class_id=None):
    body = {"nickname": nickname, "avatar": "lion"}
    if class_id is not None:
        body["class_id"] = class_id
    res = client.post("/api/learners", json=body)
    assert res.status_code == 201, res.text
    return res.json()


def _class(name, grade=None):
    res = client.post("/api/classes", json={"name": name, "grade": grade, "year": 2027})
    assert res.status_code == 201, res.text
    return res.json()


# --- The upgrade -------------------------------------------------------------------


def test_upgrading_puts_every_learner_in_one_default_class(tmp_path):
    path = tmp_path / "arcx.db"
    migrations.upgrade(path, [])  # a version-6 database, as v0.18.0 left it
    with sqlite3.connect(path) as conn:
        conn.execute("INSERT INTO learners VALUES (1, 'Simba', 'lion', 'x')")
        conn.execute("INSERT INTO learners VALUES (2, 'Amina', NULL, 'x')")
    Database(path).init()
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT id, name FROM schools").fetchall() == [(1, "My school")]
        assert conn.execute("SELECT id, school_id, name FROM classes").fetchall() == [
            (1, 1, "My class")
        ]
        assert conn.execute("SELECT nickname, class_id FROM learners ORDER BY id").fetchall() == [
            ("Simba", 1),
            ("Amina", 1),
        ]


def test_a_new_database_has_one_class_and_new_learners_join_it():
    assert [c["name"] for c in client.get("/api/classes").json()] == ["My class"]
    assert _learner("Simba")["class_id"] == 1


# --- Classes API -------------------------------------------------------------------


def test_create_rename_and_delete_a_class():
    made = _class("Grade 2 East", grade=2)
    assert made == {"id": made["id"], "code": "grade-2-east", "name": "Grade 2 East",
                    "grade": 2, "year": 2027, "deletes_on": "2028-01-01"}  # fmt: skip
    res = client.put(f"/api/classes/{made['id']}", json={"name": "Grade 2 West", "grade": 2})
    assert res.json()["code"] == "grade-2-west"
    assert client.delete(f"/api/classes/{made['id']}").status_code == 204
    assert [c["name"] for c in client.get("/api/classes").json()] == ["My class"]


def test_class_names_are_unique():
    _class("Grade 1")
    assert client.post("/api/classes", json={"name": "grade 1"}).status_code == 409


@pytest.mark.parametrize("body", [{"name": ""}, {"name": "   "}, {"name": "x" * 41},
                                  {"name": "Grade 4", "grade": 4}])  # fmt: skip
def test_bad_classes_are_refused(body):
    assert client.post("/api/classes", json=body).status_code == 422


def test_a_class_with_learners_or_the_last_class_cant_be_deleted():
    other = _class("Grade 3")
    _learner("Simba", other["id"])
    assert client.delete(f"/api/classes/{other['id']}").status_code == 409
    assert client.delete("/api/classes/1").status_code == 204  # empty, and not the last
    assert client.delete(f"/api/classes/{other['id']}").status_code == 409  # still has Simba


def test_unknown_classes_are_404():
    assert client.put("/api/classes/99", json={"name": "X"}).status_code == 404
    _class("Grade 3")
    assert client.delete("/api/classes/99").status_code == 404
    res = client.post("/api/learners", json={"nickname": "Simba", "class_id": 99})
    assert res.status_code == 404


@pytest.mark.real_pins
def test_changing_classes_needs_the_pin_but_listing_them_does_not(monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "2580")
    assert client.get("/api/classes").status_code == 200
    assert client.post("/api/classes", json={"name": "Grade 1"}).status_code == 401
    assert client.put("/api/classes/1", json={"name": "Grade 1"}).status_code == 401
    assert client.delete("/api/classes/1").status_code == 401


# --- Learners and the overview per class -------------------------------------------


def test_two_classes_see_their_own_learners_and_overview():
    other = _class("Grade 2", grade=2)
    _learner("Simba")
    _learner("Amina", other["id"])

    def names(url):
        body = client.get(url).json()
        return [lr["nickname"] for lr in (body["learners"] if "learners" in body else body)]

    assert names("/api/learners") == ["Amina", "Simba"]
    assert names("/api/learners?class_id=1") == ["Simba"]
    assert names(f"/api/learners?class_id={other['id']}") == ["Amina"]
    assert names("/api/overview?class_id=1") == ["Simba"]
    assert names(f"/api/overview?class_id={other['id']}") == ["Amina"]
    assert names("/api/overview") == ["Amina", "Simba"]  # one class: as before
