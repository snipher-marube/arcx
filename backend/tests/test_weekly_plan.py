"""This week's plan for a class: the service, and GET /api/classes/{id}/plan."""

import json

from fastapi.testclient import TestClient

from main import app
from services.answer_checker import MISCONCEPTIONS
from services.learners import LearnerStore
from services.problem_store import ProblemStore
from services.problems import Problem
from services.skill_map import load_skill_map
from services.weekly_plan import MAX_GROUPS, build_plan

client = TestClient(app)
SKILLS = load_skill_map()


# --- The service ----------------------------------------------------------------


def test_no_learners_no_groups():
    assert build_plan(SKILLS, {}, {}) == []


def test_everyone_mastered_no_groups():
    assert build_plan(SKILLS, {1: None, 2: None}, {}) == []


def test_one_learner_one_group_with_the_app_screens():
    (group,) = build_plan(SKILLS, {7: "add-within-10"}, {})
    assert group.skill_id == "add-within-10" and group.learner_ids == [7]
    assert group.mistake_id is None and group.mistake_learner_ids == []
    assert group.sentence == "1 learner is learning Add within 10."
    assert [a.kind for a in group.activities] == ["teach-the-class", "worksheet"]


def test_biggest_groups_first_then_teaching_order_and_at_most_three():
    working_on = {
        1: "subtract-within-10",
        2: "subtract-within-10",
        3: "add-within-10",
        4: "count-to-20",
        5: "make-10",
        6: "add-within-20",
    }
    groups = build_plan(SKILLS, working_on, {})
    assert len(groups) == MAX_GROUPS
    # 2 learners first; then the 1-learner skills in teaching order.
    assert [g.skill_id for g in groups] == ["subtract-within-10", "count-to-20", "add-within-10"]
    assert groups[0].learner_ids == [1, 2]


def test_the_main_mistake_is_the_one_most_learners_make_with_its_class_activity():
    working_on = {1: "add-within-10", 2: "add-within-10", 3: "add-within-10"}
    mistakes = {
        1: [("joined-digits", 2), ("counted-start", 5)],
        2: [("joined-digits", 3)],
        3: [("counted-start", 2)],
    }
    (group,) = build_plan(SKILLS, working_on, mistakes)
    # Two learners each, so the one made on more problems (7 vs 5) wins.
    assert group.mistake_id == "counted-start" and group.mistake_learner_ids == [1, 3]
    note = MISCONCEPTIONS["counted-start"].teacher_note
    assert group.sentence == (
        f"3 learners are learning Add within 10. 2 of them keep making the same mistake: {note}"
    )
    activity = group.activities[-1]
    assert activity.kind == "class-activity"
    assert activity.text == MISCONCEPTIONS["counted-start"].class_activity


def test_ties_break_by_id_and_unknown_ids_are_skipped():
    working_on = {1: "add-within-10", 2: "add-within-10"}
    mistakes = {1: [("joined-digits", 2), ("no-longer-a-rule", 9)], 2: [("counted-extra", 2)]}
    (group,) = build_plan(SKILLS, working_on, mistakes)
    assert group.mistake_id == "counted-extra"  # 1 learner and 2 problems each: by id


def test_the_same_data_always_gives_the_same_plan():
    working_on = {3: "make-10", 1: "make-10", 2: "count-to-20"}
    mistakes = {1: [("missing-gave-total", 2)], 3: [("missing-gave-total", 2)]}
    shuffled = dict(reversed(list(working_on.items())))
    assert build_plan(SKILLS, working_on, mistakes) == build_plan(SKILLS, shuffled, mistakes)


# --- The endpoint ---------------------------------------------------------------


def _learner(db, nickname):
    return LearnerStore(db).create(nickname, "lion").id


def _mistake(db, learner_id, problem, answer, misconception):
    store = ProblemStore(db)
    stored = store.add(problem, learner_id=learner_id)
    store.record_attempt(stored.id, answer, False, misconception)


def test_unknown_class_is_404(db):
    assert client.get("/api/classes/999/plan").status_code == 404


def test_an_empty_class_has_no_groups(db):
    assert client.get("/api/classes/1/plan").json() == {"groups": []}


def test_a_class_where_everyone_has_mastered_everything_has_no_groups(db):
    lid = _learner(db, "Simba")
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO placements (learner_id, started_at, finished_at, stop_reason,
                                       known_skills)
               VALUES (?, '2026-11-01T08:00:00+00:00', '2026-11-01T08:10:00+00:00', 'done', ?)""",
            (lid, json.dumps([s.id for s in SKILLS])),
        )
    assert client.get("/api/classes/1/plan").json() == {"groups": []}


def test_the_plan_names_the_group_and_its_mistake(db):
    simba, amani = _learner(db, "Simba"), _learner(db, "Amani")
    add = Problem("count-to-20", "count", "?", (17,), 17)
    for lid in (simba, amani):
        _mistake(db, lid, add, 71, "teen-reversed")
        _mistake(db, lid, add, 71, "teen-reversed")
    (group,) = client.get("/api/classes/1/plan").json()["groups"]
    assert group["skill_id"] == "count-to-20"
    assert group["skill_name"] == "Count objects to 20"
    assert [lr["nickname"] for lr in group["learners"]] == ["Simba", "Amani"]
    assert group["learner_ids"] == [simba, amani]
    assert group["mistake_id"] == "teen-reversed"
    assert group["sentence"].startswith("2 learners are learning Count objects to 20. 2 of them")
    assert group["activities"][-1] == {
        "kind": "class-activity",
        "text": MISCONCEPTIONS["teen-reversed"].class_activity,
    }
