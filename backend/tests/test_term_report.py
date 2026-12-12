"""Assessments for a whole class, the child's open assessment, and the term report."""

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from services import hub_pin
from services.assessment import BANK, SubtaskScore
from services.learners import LearnerStore
from services.term_report import practice_minutes, subtask_change

client = TestClient(app)
TERM = "2027-T1"


# --- The numbers --------------------------------------------------------------------


def _at(minute: int) -> str:
    return f"2026-01-10T08:{minute:02d}:00+00:00"


def test_minutes_count_the_time_between_answers_but_not_breaks():
    assert practice_minutes([]) == 0
    assert practice_minutes([_at(0)]) == 0
    # 0 -> 2 -> 5 is 5 minutes; the 20-minute gap is a break; 25 -> 27 is 2 more.
    assert practice_minutes([_at(5), _at(0), _at(2), _at(25), _at(27)]) == 7


def test_subtask_change_is_over_learners_who_did_both():
    def scores(correct):
        return [SubtaskScore("addition", correct, 5, 5)]

    [change] = subtask_change([(scores(1), scores(4)), (scores(2), scores(5))])
    assert (change.subtask, change.learners) == ("addition", 2)
    assert (change.pre_percent, change.post_percent) == (30, 90)
    assert subtask_change([]) == []


# --- Starting for a class -----------------------------------------------------------


def _class(db, grade=1, nicknames=("Amani", "Baraka")):
    with db.connect() as conn:
        conn.execute("UPDATE classes SET grade = ? WHERE id = 1", (grade,))
    return [LearnerStore(db).create(n, "lion").id for n in nicknames]


def _start_class(kind="pre", class_id=1):
    return client.post(f"/api/classes/{class_id}/assessments", json={"kind": kind, "term": TERM})


def test_starting_for_a_class_skips_learners_who_already_have_it(db):
    _class(db)
    assert _start_class().json() == {"started": 2, "skipped": 0}
    LearnerStore(db).create("Chebet", "zebra")
    assert _start_class().json() == {"started": 1, "skipped": 2}
    assert _start_class("post").json() == {"started": 3, "skipped": 0}


def test_starting_for_a_class_needs_the_class_and_its_grade(db):
    assert _start_class(class_id=99).status_code == 404
    _class(db, grade=None)
    assert _start_class().status_code == 422


@pytest.mark.real_pins
def test_starting_for_a_class_is_for_grown_ups(db, monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    _class(db)
    assert _start_class().status_code == 401


# --- The child's open assessment ----------------------------------------------------


def test_the_child_finds_their_open_assessment_and_carries_on(db, monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    learner_id = _class(db, nicknames=("Amani",))[0]
    public_id = LearnerStore(db).get(learner_id).public_id
    assert client.get(f"/api/learners/{public_id}/assessment").json() is None

    auth = {"Authorization": f"Bearer {hub_pin.issue_token()}"}
    client.post("/api/classes/1/assessments", json={"kind": "pre", "term": TERM}, headers=auth)
    # No PIN needed for the child.
    a = client.get(f"/api/learners/{public_id}/assessment").json()
    assert [i["answered"] for i in a["items"][:2]] == [False, False]
    assert "answer" not in a["items"][0]

    client.post(f"/api/assessments/{a['id']}/answers", json={"position": 1, "answer": 7})
    again = client.get(f"/api/learners/{public_id}/assessment").json()
    assert [i["answered"] for i in again["items"][:2]] == [True, False]

    client.post(f"/api/assessments/{a['id']}/finish")
    assert client.get(f"/api/learners/{public_id}/assessment").json() is None


def test_open_assessment_for_an_unknown_learner_is_404(db):
    assert client.get("/api/learners/999/assessment").status_code == 404


# --- The term report ----------------------------------------------------------------


def _take(learner_id, kind, right):
    """Start and answer a whole assessment, getting the first `right` questions right."""
    a = client.post(
        f"/api/learners/{learner_id}/assessments", json={"kind": kind, "term": TERM}
    ).json()
    for position, item in enumerate(BANK.grades[1], 1):
        given = item.answer if position <= right else item.answer + 1
        client.post(
            f"/api/assessments/{a['id']}/answers", json={"position": position, "answer": given}
        )


def _practise(db, learner_id, minutes, misconception=None):
    """One answer a minute, each to its own problem, from 08:00 on 10 January 2026."""
    with db.connect() as conn:
        for m in range(minutes + 1):
            problem_id = f"p{learner_id}-{m}"
            conn.execute(
                """INSERT INTO problems (id, learner_id, skill_id, kind, question, operands,
                                         answer, seed, created_at)
                   VALUES (?, ?, 'add-within-10', 'add', '3 + 4 = ?', '[3, 4]', 7, 0, ?)""",
                (problem_id, learner_id, _at(m)),
            )
            conn.execute(
                """INSERT INTO attempts (problem_id, given, correct, misconception, created_at)
                   VALUES (?, 34, 0, ?, ?)""",
                (problem_id, misconception, _at(m)),
            )


def _report(**params):
    return client.get("/api/classes/1/report", params={"term": TERM} | params)


def test_the_report_matches_a_known_class(db):
    amani, baraka = _class(db)
    _take(amani, "pre", right=5)
    _take(amani, "post", right=15)
    _take(baraka, "pre", right=10)  # no post yet: not in the pre/post change
    with db.connect() as conn:  # practice after the pre assessment started counts
        conn.execute("UPDATE assessments SET started_at = ?", ("2026-01-01T00:00:00+00:00",))
    _practise(db, amani, minutes=12)

    report = _report().json()
    assert (report["class_name"], report["term"]) == ("My class", TERM)
    assert report["since"] == "2026-01-01T00:00:00+00:00"
    total = len(BANK.grades[1])
    assert report["learners"] == [
        {
            "nickname": "Amani",
            "avatar": "lion",
            "minutes": 12,
            "mastered": 0,
            "pre": {"correct": 5, "total": total},
            "post": {"correct": 15, "total": total},
        },
        {
            "nickname": "Baraka",
            "avatar": "lion",
            "minutes": 0,
            "mastered": 0,
            "pre": {"correct": 10, "total": total},
            "post": None,
        },
    ]
    first = report["subtasks"][0]
    assert first["subtask"] == "number-identification"
    assert (first["learners"], first["pre_percent"], first["post_percent"]) == (1, 100, 100)
    # The first 5 questions are number identification, the next 5 quantity discrimination.
    second = report["subtasks"][1]
    assert (second["pre_percent"], second["post_percent"]) == (0, 100)


def test_the_report_lists_mistakes_learners_keep_making(db):
    amani, baraka = _class(db)
    _practise(db, amani, minutes=3, misconception="joined-digits")
    _practise(db, baraka, minutes=3, misconception="joined-digits")
    [mistake] = _report().json()["mistakes"]
    assert (mistake["id"], mistake["learners"]) == ("joined-digits", 2)
    assert mistake["note"]


def test_practice_before_the_term_is_left_out(db):
    [amani] = _class(db, nicknames=("Amani",))
    _practise(db, amani, minutes=12)
    _take(amani, "pre", right=0)  # starts now, after the practice above
    assert _report().json()["learners"][0]["minutes"] == 0


@pytest.mark.parametrize("term", ["term one", "2027-T4"])
def test_the_report_checks_the_term(db, term):
    assert _report(term=term).status_code == 422


def test_the_report_is_for_known_classes():
    assert client.get("/api/classes/99/report", params={"term": TERM}).status_code == 404


@pytest.mark.real_pins
def test_the_report_is_for_grown_ups(db, monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    assert _report().status_code == 401
