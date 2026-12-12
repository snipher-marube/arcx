"""School usage per class per week (PR-20), against a known fixture dataset."""

from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from services import review
from services.classes import ClassStore
from services.learners import LearnerStore
from services.usage import sessions, week_of

client = TestClient(app)


def _utc(day: str, hhmm: str) -> str:
    return f"{day}T{hhmm}:00+00:00"


def test_a_break_starts_a_new_session():
    times = [_utc("2026-03-09", t) for t in ("08:00", "08:03", "08:07", "08:30", "09:00")]
    found = sessions(times)
    assert [(s.start.strftime("%H:%M"), s.length.seconds // 60) for s in found] == [
        ("08:00", 7),
        ("08:30", 0),  # one answer on its own is a session of no minutes
        ("09:00", 0),
    ]
    assert sessions([]) == []


def test_weeks_start_on_monday_in_local_time():
    # Sunday 22:00 in UTC is already Monday 01:00 in Nairobi.
    sunday_night = datetime.fromisoformat(_utc("2026-03-08", "22:00"))
    assert week_of(sunday_night, "Africa/Nairobi") == date(2026, 3, 9)
    assert week_of(sunday_night, "UTC") == date(2026, 3, 2)


def _answers(db, learner_id, day, start, minutes):
    """One answer a minute for `minutes` minutes, from `start` (UTC)."""
    h, m = map(int, start.split(":"))
    with db.connect() as conn:
        for n in range(minutes + 1):
            pid = f"p{learner_id}-{day}-{start}-{n}"
            at = _utc(day, f"{h + (m + n) // 60:02d}:{(m + n) % 60:02d}")
            conn.execute(
                """INSERT INTO problems (id, learner_id, skill_id, kind, question, operands,
                                         answer, seed, created_at)
                   VALUES (?, ?, 'add-within-10', 'add', '3 + 4 = ?', '[3, 4]', 7, 0, ?)""",
                (pid, learner_id, at),
            )
            conn.execute(
                "INSERT INTO attempts (problem_id, given, correct, created_at) VALUES (?, 7, 1, ?)",
                (pid, at),
            )


@pytest.fixture
def school(db, monkeypatch):
    """Two classes. This week starts Monday 9 March 2026; today is Wednesday 11 March."""
    monkeypatch.setattr(review, "today", lambda tz: date(2026, 3, 11))
    ClassStore(db).create("Grade 2 East", grade=2)
    store = LearnerStore(db)
    amani, baraka = store.create("Amani", "lion").id, store.create("Baraka", "zebra").id
    _answers(db, amani, "2026-03-09", "08:00", 10)  # this week: 10 minutes
    _answers(db, amani, "2026-03-09", "09:00", 4)  # a second session: 4 minutes
    _answers(db, baraka, "2026-03-10", "07:00", 0)  # one answer: a session, no minutes
    _answers(db, amani, "2026-03-03", "08:00", 20)  # last week
    _answers(db, amani, "2026-01-05", "08:00", 30)  # long ago: not in 8 weeks
    return db


def test_usage_matches_the_fixture(school):
    res = client.get("/api/usage")
    assert res.status_code == 200
    body = res.json()
    assert body["break_minutes"] == 5
    mine = next(c for c in body["classes"] if c["name"] == "My class")
    assert mine["learners"] == 2
    assert len(mine["weeks"]) == 8
    assert mine["weeks"][0] == {"week": "2026-03-09", "minutes": 14, "sessions": 3, "learners": 2}
    assert mine["weeks"][1] == {"week": "2026-03-02", "minutes": 20, "sessions": 1, "learners": 1}
    assert all(w["sessions"] == 0 for w in mine["weeks"][2:])
    assert mine["weeks"][-1]["week"] == "2026-01-19"

    east = next(c for c in body["classes"] if c["name"] == "Grade 2 East")
    assert east["learners"] == 0
    assert all(w == {**w, "minutes": 0, "sessions": 0, "learners": 0} for w in east["weeks"])


def test_more_weeks_reach_further_back(school):
    mine = client.get("/api/usage", params={"weeks": 10}).json()["classes"][0]
    assert mine["weeks"][-1] == {"week": "2026-01-05", "minutes": 30, "sessions": 1, "learners": 1}


@pytest.mark.parametrize("weeks", [0, 27])
def test_weeks_are_checked(db, weeks):
    assert client.get("/api/usage", params={"weeks": weeks}).status_code == 422


@pytest.mark.real_pins
def test_usage_is_for_grown_ups(db, monkeypatch):
    monkeypatch.setattr(settings, "ARCX_ADMIN_PIN", "0123")
    assert client.get("/api/usage").status_code == 401
