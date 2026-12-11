"""Class summaries per week for the outbox (PR-24): right numbers, and nothing that
names or identifies a learner."""

import json
from datetime import date

import pytest

from services import review
from services.aggregates import MIN_LEARNERS, class_weeks, finished_weeks, refresh
from services.classes import ClassStore
from services.learners import LearnerStore

TZ = "UTC"
SKILLS = ["add-within-10", "add-within-20"]
WEEK = date(2026, 3, 2)  # the last finished week: today is Wednesday 11 March
NAMES = ["Amani", "Baraka", "Chausiku", "Dalila", "Eshe", "Faraji"]


def _problem(conn, learner, pid, at, *answers):
    """A practice problem and its answers: (correct, mistake id or None), a minute apart."""
    conn.execute(
        """INSERT INTO problems (id, learner_id, skill_id, kind, question, operands, answer,
                                 seed, created_at)
           VALUES (?, ?, 'add-within-10', 'add', '3 + 4 = ?', '[3, 4]', 7, 0, ?)""",
        (pid, learner, at),
    )
    for n, (correct, mistake) in enumerate(answers):
        conn.execute(
            """INSERT INTO attempts (problem_id, given, correct, misconception, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (pid, 7 if correct else 34, int(correct), mistake, at.replace(":00+", f":{n:02d}+")),
        )


def _assessment(conn, learner, kind, finished, right):
    """A finished assessment of 4 items, `right` of them correct."""
    cur = conn.execute(
        """INSERT INTO assessments (learner_id, kind, term, grade, bank_version, started_at,
                                    finished_at) VALUES (?, ?, '2026-T1', 2, 1, ?, ?)""",
        (learner, kind, finished, finished),
    )
    for pos in range(4):
        conn.execute(
            """INSERT INTO assessment_items (assessment_id, position, subtask, item_values,
                                             choices, answer, given, correct, answered_at)
               VALUES (?, ?, 'add', '[]', '[]', 1, 1, ?, ?)""",
            (cur.lastrowid, pos + 1, int(pos < right), finished),
        )


@pytest.fixture
def school(db, monkeypatch):
    """Grade 2 East: six learners. Five master add-within-10 in the week of 2 March and
    all five make the same mistake; one learner makes another. Grade 1 has three."""
    monkeypatch.setattr(review, "today", lambda tz: date(2026, 3, 11))
    classes, learners = ClassStore(db), LearnerStore(db)
    east = classes.create("Grade 2 East", grade=2).id
    small = classes.create("Grade 1", grade=1).id
    ids = [learners.create(n, class_id=east).id for n in NAMES]
    for n in ("Gakii", "Hamisi", "Imani"):
        learners.create(n, class_id=small)
    with db.connect() as conn:
        for i in ids[:5]:
            for k, day in enumerate(["02", "02", "03", "03", "03"]):
                at = f"2026-03-{day}T08:{k:02d}:00+00:00"
                # right first time; then a retry shows a mistake without spoiling mastery
                retry = [(False, "forgot-to-regroup")] if k == 0 else []
                _problem(conn, i, f"p{i}-{k}", at, (True, None), *retry)
            _assessment(conn, i, "pre", "2026-03-04T09:00:00+00:00", right=i % 4 + 1)
        for i in ids[:2]:
            _assessment(conn, i, "post", "2026-03-05T09:00:00+00:00", right=4)
        _problem(conn, ids[5], "p-last", "2026-03-04T10:00:00+00:00", (False, "joined-digits"))
    return db, ids, learners


def test_a_class_week_counts_only_what_five_learners_share(school):
    db, ids, _ = school
    weeks = finished_weeks(TZ, 2)
    assert weeks == [WEEK, date(2026, 2, 23)]
    rows = {r["week"]: r for r in class_weeks(db, SKILLS, weeks, TZ)}
    assert len(rows) == 2  # Grade 1 has fewer than MIN_LEARNERS learners: no summary
    week = rows["2026-03-02"]
    assert week["learners"] == 6 and week["active_learners"] == 6
    assert week["sessions"] == 11  # five learners on two days each, and Faraji once
    assert week["mastered"] == {"add-within-10": 5}
    assert week["top_mistakes"] == ["forgot-to-regroup"]  # joined-digits: one learner only
    # pre percents: (i % 4 + 1) / 4 for the five learners
    assert week["pre_average"] == round(sum(25 * (i % 4 + 1) for i in ids[:5]) / 5)
    assert week["post_average"] is None  # only two learners
    quiet = rows["2026-02-23"]
    assert (quiet["active_learners"], quiet["minutes"], quiet["mastered"]) == (None, None, {})


def test_four_learners_are_never_shown(school):
    db, ids, learners = school
    learners.delete(ids[0])  # now four have mastered it, five in the class
    (week,) = [r for r in class_weeks(db, SKILLS, [WEEK], TZ)]
    assert week["mastered"] == {} and week["top_mistakes"] == [] and week["pre_average"] is None
    assert week["active_learners"] == MIN_LEARNERS
    learners.delete(ids[1])
    assert class_weeks(db, SKILLS, [WEEK], TZ) == []


def test_the_outbox_never_holds_who_a_learner_is(school):
    db, ids, learners = school
    assert refresh(db, SKILLS, TZ) > 0
    with db.connect() as conn:
        payloads = [r["payload"] for r in conn.execute("SELECT payload FROM outbox")]
    everyone = learners.list()
    assert len(everyone) == 9
    for payload in payloads:
        text = payload.lower()
        for lr in everyone:
            assert lr.nickname.lower() not in text
            assert lr.public_id.lower() not in text
            assert lr.learner_code.lower() not in text
        assert not {"learner_id", "nickname", "public_id", "learner_code"} & set(
            json.loads(payload)
        )


def test_refresh_rewrites_only_changed_summaries(school):
    db, ids, learners = school
    first = refresh(db, SKILLS, TZ, weeks=2)
    assert first == 2
    assert refresh(db, SKILLS, TZ, weeks=2) == 0  # nothing changed
    with db.connect() as conn:
        conn.execute("UPDATE outbox SET exported_at = '2026-03-11T00:00:00+00:00'")
    learners.delete(ids[5])  # the class changes: last week's summary does too
    assert refresh(db, SKILLS, TZ, weeks=2) == 2
    with db.connect() as conn:
        waiting = conn.execute("SELECT COUNT(*) FROM outbox WHERE exported_at IS NULL")
        assert waiting.fetchone()[0] == 2
