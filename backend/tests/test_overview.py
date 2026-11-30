"""The class overview for teachers and parents."""

import json

from fastapi.testclient import TestClient

from main import app
from services.learners import LearnerStore
from services.problem_store import ProblemStore
from services.problems import Problem

client = TestClient(app)

FIRST_SKILLS = ["count-to-20", "add-within-10", "subtract-within-10"]


def _learner(db, nickname, avatar="lion"):
    return LearnerStore(db).create(nickname, avatar).id


def _placed(db, learner_id, known):
    """A finished placement check that found these skills known (so they count as mastered)."""
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO placements (learner_id, started_at, finished_at, stop_reason,
                                       known_skills)
               VALUES (?, '2026-11-01T08:00:00+00:00', '2026-11-01T08:10:00+00:00', 'done', ?)""",
            (learner_id, json.dumps(known)),
        )


def _practise(db, learner_id, problem, answer):
    store = ProblemStore(db)
    stored = store.add(problem, learner_id=learner_id)
    store.record_attempt(stored.id, answer, answer == problem.answer, None)


def _overview():
    res = client.get("/api/overview")
    assert res.status_code == 200
    return res.json()


def test_empty_class(db):
    body = _overview()
    assert body["learners"] == [] and body["groups"] == []
    assert body["skills"][0] == {"id": "count-to-20", "name": "Count objects to 20", "grade": 1}


def test_each_learner_shows_what_they_are_working_on(db):
    new = _learner(db, "Simba")
    placed = _learner(db, "Amani", "zebra")
    _placed(db, placed, ["count-to-20"])
    learners = {lr["nickname"]: lr for lr in _overview()["learners"]}

    assert learners["Simba"]["working_on"] == "count-to-20"
    assert learners["Simba"]["mastered"] == 0
    assert learners["Simba"]["last_practised"] is None
    assert learners["Amani"]["working_on"] == "add-within-10"
    assert learners["Amani"]["mastered"] == 1
    assert learners["Amani"]["statuses"]["count-to-20"] == "mastered"
    assert learners["Amani"]["avatar"] == "zebra"
    assert {new, placed} == {lr["id"] for lr in learners.values()}


def test_statuses_cover_every_skill(db):
    lid = _learner(db, "Simba")
    _practise(db, lid, Problem("count-to-20", "count", "Count", (7,), 7), 6)
    (learner,) = _overview()["learners"]
    assert learner["statuses"]["count-to-20"] == "practising"
    assert learner["statuses"]["add-within-10"] == "not-started"
    assert set(learner["statuses"]) == {s["id"] for s in _overview()["skills"]}
    assert learner["last_practised"] is not None


def test_learners_are_listed_by_nickname(db):
    for name in ["zuri", "Amani", "Baraka"]:
        _learner(db, name)
    assert [lr["nickname"] for lr in _overview()["learners"]] == ["Amani", "Baraka", "zuri"]


def test_groups_put_learners_on_the_same_skill_together_in_teaching_order(db):
    a = _learner(db, "Amani")
    b = _learner(db, "Baraka")
    c = _learner(db, "Chebet")
    _placed(db, b, ["count-to-20"])
    _placed(db, c, ["count-to-20"])
    groups = _overview()["groups"]
    assert [(g["skill_id"], sorted(g["learner_ids"])) for g in groups] == [
        ("count-to-20", [a]),
        ("add-within-10", sorted([b, c])),
    ]
    assert groups[1]["name"] == "Add within 10" and groups[1]["grade"] == 1


def test_learners_who_mastered_everything_get_their_own_group(db):
    lid = _learner(db, "Amani")
    _placed(db, lid, [s["id"] for s in _overview()["skills"]])
    (group,) = _overview()["groups"]
    assert group == {
        "skill_id": None,
        "name": "Mastered every skill",
        "grade": None,
        "learner_ids": [lid],
    }
