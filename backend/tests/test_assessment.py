"""Term assessments: the item bank, scoring, the API, and separation from mastery."""

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from services import hub_pin, learner_sign_in
from services.assessment import BANK, SUBTASKS, BankError, load_bank, score
from services.learners import LearnerStore

client = TestClient(app)


# --- The item bank ----------------------------------------------------------------


def test_the_shipped_bank_has_every_subtask_for_grades_1_to_3():
    assert BANK.version >= 1
    assert sorted(BANK.grades) == [1, 2, 3]
    for items in BANK.grades.values():
        assert {i.subtask for i in items} == set(SUBTASKS)


@pytest.mark.parametrize(
    ("subtask", "raw", "answer"),
    [
        ("number-identification", {"number": 12, "choices": [21, 12, 2]}, 12),
        ("quantity-discrimination", [14, 11], 14),
        ("missing-number", [2, 4, None, 8], 6),
        ("missing-number", [None, 11, 12, 13], 10),
        ("missing-number", [20, 15, 10, None], 5),
        ("addition", [36, 47], 83),
        ("subtraction", [72, 38], 34),
    ],
)
def test_answers_are_worked_out_in_code(tmp_path, subtask, raw, answer):
    bank = load_bank(_bank_file(tmp_path, {subtask: [raw]}))
    assert next(i for i in bank.grades[1] if i.subtask == subtask).answer == answer


@pytest.mark.parametrize(
    ("subtask", "raw", "problem"),
    [
        ("number-identification", {"number": 5, "choices": [1, 2]}, "include the number"),
        ("quantity-discrimination", [7, 7], "must be different"),
        ("missing-number", [2, 4, 7, None], "same step"),
        ("missing-number", [2, None, None, 8], "one gap"),
        ("missing-number", [2, 1, 0, None], "below 0"),
        ("subtraction", [3, 8], "take away more"),
        ("addition", [3], "two numbers"),
    ],
)
def test_a_malformed_item_stops_the_bank_loading(tmp_path, subtask, raw, problem):
    with pytest.raises(BankError, match=problem):
        load_bank(_bank_file(tmp_path, {subtask: [raw]}))


def test_every_grade_needs_every_subtask(tmp_path):
    path = tmp_path / "items.yaml"
    path.write_text("version: 1\ngrades:\n  1:\n    addition: [[1, 2]]\n")
    with pytest.raises(BankError, match="exactly the subtasks"):
        load_bank(path)


def _bank_file(tmp_path, override):
    """A one-grade bank with one simple item per subtask, plus `override`."""
    import yaml

    items = {
        "number-identification": [{"number": 1, "choices": [1, 2]}],
        "quantity-discrimination": [[1, 2]],
        "missing-number": [[1, 2, None]],
        "addition": [[1, 1]],
        "subtraction": [[2, 1]],
    } | override
    path = tmp_path / "items.yaml"
    path.write_text(yaml.safe_dump({"version": 1, "grades": {1: items}}))
    return path


# --- Scoring ----------------------------------------------------------------------


def test_scores_per_subtask_count_unanswered_as_wrong():
    scores = score(
        [("addition", True), ("addition", False), ("addition", None), ("subtraction", True)]
    )
    assert [(s.subtask, s.correct, s.answered, s.total) for s in scores] == [
        ("addition", 1, 2, 3),
        ("subtraction", 1, 1, 1),
    ]


# --- The API ----------------------------------------------------------------------


def _learner(db, grade=1):
    db_learner = LearnerStore(db).create("Amani", "lion")
    with db.connect() as conn:
        conn.execute("UPDATE classes SET grade = ? WHERE id = 1", (grade,))
    return db_learner.id


def _start(learner_id, **body):
    return client.post(
        f"/api/learners/{learner_id}/assessments", json={"kind": "pre", "term": "2027-T1"} | body
    )


def test_start_uses_the_class_grade_and_never_sends_answers(db):
    res = _start(_learner(db, grade=2))
    assert res.status_code == 201
    body = res.json()
    assert (body["kind"], body["term"], body["grade"]) == ("pre", "2027-T1", 2)
    assert body["bank_version"] == BANK.version
    assert len(body["items"]) == len(BANK.grades[2])
    assert "answer" not in body["items"][0]
    assert body["items"][0]["choices"]  # number identification is answered by tapping


def test_start_needs_a_grade_when_the_class_has_none(db):
    learner_id = _learner(db, grade=None)
    assert _start(learner_id).status_code == 422
    assert _start(learner_id, grade=3).json()["grade"] == 3


@pytest.mark.parametrize("body", [{"kind": "mid"}, {"term": "term one"}])
def test_start_checks_kind_and_term(db, body):
    assert _start(_learner(db), **body).status_code == 422


def test_answer_score_and_finish(db):
    learner_id = _learner(db)
    a = _start(learner_id).json()
    items = BANK.grades[1]
    # Right for every question except the first, which is wrong.
    for position, item in enumerate(items, 1):
        given = item.answer + 1 if position == 1 else item.answer
        res = client.post(
            f"/api/assessments/{a['id']}/answers", json={"position": position, "answer": given}
        )
        assert res.status_code == 200
        assert res.json()["message"] == "Thank you."  # the same, right or wrong
    assert res.json() == {
        "message": "Thank you.",
        "answered": len(items),
        "total": len(items),
        "finished": True,
    }

    result = client.get(f"/api/assessments/{a['id']}").json()
    assert result["finished_at"] is not None
    assert (result["correct"], result["total"]) == (len(items) - 1, len(items))
    first = result["scores"][0]
    assert first["subtask"] == "number-identification"
    assert first["correct"] == first["total"] - 1


def test_each_question_is_answered_once_and_not_after_finishing(db):
    a = _start(_learner(db)).json()
    url = f"/api/assessments/{a['id']}/answers"
    assert client.post(url, json={"position": 1, "answer": 7}).status_code == 200
    assert client.post(url, json={"position": 1, "answer": 4}).status_code == 409
    assert client.post(url, json={"position": 999, "answer": 4}).status_code == 404
    assert client.post(f"/api/assessments/{a['id']}/finish").status_code == 204
    assert client.post(url, json={"position": 2, "answer": 4}).status_code == 409
    result = client.get(f"/api/assessments/{a['id']}").json()
    assert result["correct"] == 1  # 7 is the first answer; the rest count as wrong


def test_unknown_assessment_is_404(db):
    assert client.get("/api/assessments/99").status_code == 404
    assert (
        client.post("/api/assessments/99/answers", json={"position": 1, "answer": 1}).status_code
        == 404
    )


@pytest.mark.real_pins
def test_starting_and_scores_are_for_grown_ups(db, monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    learner_id = _learner(db)
    assert _start(learner_id).status_code == 401
    auth = {"Authorization": f"Bearer {hub_pin.issue_token()}"}
    a = client.post(
        f"/api/learners/{learner_id}/assessments",
        json={"kind": "pre", "term": "2027-T1"},
        headers=auth,
    ).json()
    # The child answers without the PIN, signed in as themselves.
    answer = {"position": 1, "answer": 7}
    url = f"/api/assessments/{a['id']}/answers"
    assert client.post(url, json=answer).status_code == 401
    public_id = LearnerStore(db).get(learner_id).public_id
    me = {"Authorization": f"Bearer {learner_sign_in.issue_token(public_id)}"}
    assert client.post(url, json=answer, headers=me).status_code == 200
    assert client.get(f"/api/assessments/{a['id']}").status_code == 401
    assert client.get(f"/api/assessments/{a['id']}", headers=auth).status_code == 200


# --- Separate from mastery and practice --------------------------------------------


def test_assessment_answers_never_count_towards_mastery_or_practice(db):
    learner_id = _learner(db)
    before = (
        client.get(f"/api/learners/{learner_id}/progress").json(),
        client.get(f"/api/learners/{learner_id}/next-skill").json(),
    )
    a = _start(learner_id).json()
    for position, item in enumerate(BANK.grades[1], 1):
        client.post(
            f"/api/assessments/{a['id']}/answers",
            json={"position": position, "answer": item.answer},
        )
    after = (
        client.get(f"/api/learners/{learner_id}/progress").json(),
        client.get(f"/api/learners/{learner_id}/next-skill").json(),
    )
    assert after == before
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0] == 0


def test_deleting_a_learner_removes_their_assessments(db):
    learner_id = _learner(db)
    _start(learner_id)
    LearnerStore(db).delete(learner_id)
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM assessments").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM assessment_items").fetchone()[0] == 0
