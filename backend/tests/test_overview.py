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


def _mistake(db, learner_id, problem, answer, misconception):
    store = ProblemStore(db)
    stored = store.add(problem, learner_id=learner_id)
    store.record_attempt(stored.id, answer, False, misconception)
    return stored.id


ADD_7_5 = Problem("add-within-10", "add", "7 + 5", (7, 5), 12)


def test_a_mistake_made_on_two_problems_is_shown_with_the_teacher_note(db):
    lid = _learner(db, "Simba")
    _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    (learner,) = _overview()["learners"]
    (mistake,) = learner["mistakes"]
    assert mistake["id"] == "joined-digits" and mistake["problems"] == 2
    assert mistake["skill_id"] == "add-within-10"
    assert mistake["note"].startswith("Writes the two numbers next to each other")


def test_a_one_off_slip_is_not_shown(db):
    lid = _learner(db, "Simba")
    _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    assert _overview()["learners"][0]["mistakes"] == []


def test_retrying_one_problem_with_the_same_mistake_counts_once(db):
    lid = _learner(db, "Simba")
    pid = _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    ProblemStore(db).record_attempt(pid, 75, False, "joined-digits")
    assert _overview()["learners"][0]["mistakes"] == []


def test_mistakes_are_most_often_first_and_unknown_ids_are_skipped(db):
    lid = _learner(db, "Simba")
    for _ in range(2):
        _mistake(db, lid, ADD_7_5, 11, "counted-start")
        _mistake(db, lid, ADD_7_5, 1, "an-old-rule")
    for _ in range(3):
        _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    ids = [m["id"] for m in _overview()["learners"][0]["mistakes"]]
    assert ids == ["joined-digits", "counted-start"]


def test_only_recent_answers_count(db):
    lid = _learner(db, "Simba")
    for _ in range(2):
        _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    for _ in range(40):  # RECENT_ANSWERS correct answers since
        _practise(db, lid, ADD_7_5, 12)
    assert _overview()["learners"][0]["mistakes"] == []


def test_placement_answers_do_not_count(db):
    lid = _learner(db, "Simba")
    for _ in range(2):
        pid = _mistake(db, lid, ADD_7_5, 75, "joined-digits")
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO placements (learner_id, started_at) VALUES (?, '2026-11-01')", (lid,)
            )
            conn.execute(
                "INSERT INTO placement_problems (placement_id, problem_id, position) "
                "VALUES (last_insert_rowid(), ?, 1)",
                (pid,),
            )
    assert _overview()["learners"][0]["mistakes"] == []


def test_skills_confirmed_by_a_check_are_marked_for_the_teacher(db):
    lid = _learner(db, "Amani", "zebra")
    _placed(db, lid, ["add-tens"])  # a Grade 2 skill, so Grade 1 skills can be quick-checked
    coins = Problem("count-coins", "count-money", "?", (10, 5), 15)
    for _ in range(2):  # the quick check: 2 right first tries
        _practise(db, lid, coins, 15)
    learner = _overview()["learners"][0]

    assert learner["statuses"]["count-coins"] == "mastered"
    assert learner["checked"]["count-coins"] == "quick-check"
    assert learner["checked"]["add-tens"] == "placement"
    assert all(learner["statuses"][sid] == "mastered" for sid in learner["checked"])


def test_a_new_learner_has_nothing_checked(db):
    _learner(db, "Simba")
    assert _overview()["learners"][0]["checked"] == {}


# --- Groups by mistake ------------------------------------------------------------

ADD_17_5 = Problem("add-within-20", "add", "17 + 5", (17, 5), 22)


def test_a_mistake_is_marked_with_the_skill_it_was_last_made_on(db):
    lid = _learner(db, "Simba")
    _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    _mistake(db, lid, ADD_17_5, 175, "joined-digits")
    (mistake,) = _overview()["learners"][0]["mistakes"]
    assert mistake["skill_id"] == "add-within-20"


def test_learners_who_keep_making_the_same_mistake_are_grouped(db):
    amani, baraka, chebet = (_learner(db, n) for n in ("Amani", "Baraka", "Chebet"))
    for lid in (amani, baraka, chebet):
        for _ in range(2):
            _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    for _ in range(2):
        _mistake(db, chebet, ADD_17_5, 175, "joined-digits")  # Chebet's latest is in add-within-20
        _mistake(db, amani, ADD_7_5, 11, "counted-start")  # only Amani: no group
    (group,) = _overview()["mistake_groups"]
    assert group["id"] == "joined-digits"
    assert group["learner_ids"] == [amani, baraka, chebet]
    assert group["skill_id"] == "add-within-10"  # where most of them made it last
    assert group["note"].startswith("Writes the two numbers next to each other")


def test_mistake_groups_with_more_learners_come_first(db):
    amani, baraka, chebet = (_learner(db, n) for n in ("Amani", "Baraka", "Chebet"))
    for lid in (amani, baraka):
        for _ in range(2):
            _mistake(db, lid, ADD_7_5, 11, "counted-start")
    for lid in (amani, baraka, chebet):
        for _ in range(2):
            _mistake(db, lid, ADD_7_5, 75, "joined-digits")
    ids = [g["id"] for g in _overview()["mistake_groups"]]
    assert ids == ["joined-digits", "counted-start"]


def test_no_mistake_groups_without_shared_mistakes(db):
    _learner(db, "Simba")
    assert _overview()["mistake_groups"] == []
