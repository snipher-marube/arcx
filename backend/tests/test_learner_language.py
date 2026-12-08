"""Each learner's language: stored, validated, and used for every word they read."""

import json
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient

from main import app
from services import messages, migrations
from services.db import Database

client = TestClient(app)
XX_DAYS = ["Mon-xx", "Tue-xx", "Wed-xx", "Thu-xx", "Fri-xx", "Sat-xx", "Sun-xx"]


@pytest.fixture
def xx(tmp_path, monkeypatch):
    """A second language, "xx", with a few words of its own; the rest falls back."""
    locales = tmp_path / "locales"
    locales.mkdir()
    shutil.copy(messages.LOCALES_DIR / "en.json", locales / "en.json")
    (locales / "xx.json").write_text(
        json.dumps(
            {
                "days": XX_DAYS,
                "problem": {"day-after": "xx after {day}?", "day-before": "xx before {day}?"},
                "feedback": {"not-yet": "xx not yet", "first-try": "xx well done"},
                "hint": {"nudge": {"day-after": "xx after {day}", "day-before": "xx before {day}"}},
                "next-skill": {"start-here": "xx start here"},
                "placement": {"thanks": "xx thank you"},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(messages, "LOCALES_DIR", locales)
    messages._catalogue.cache_clear()
    yield
    messages._catalogue.cache_clear()


def _learner(nickname="Simba", **extra):
    return client.post("/api/learners", json={"nickname": nickname, **extra})


def _problem(skill_id, learner=None):
    body = {"skill_id": skill_id, "learner_id": learner}
    return client.post("/api/lesson/problems", json=body).json()


def test_upgrading_gives_existing_learners_english(tmp_path):
    path = tmp_path / "arcx.db"
    migrations.upgrade(path, migrations.MIGRATIONS[:3])  # version 9, before this change
    with sqlite3.connect(path) as conn:
        conn.execute(
            "INSERT INTO learners (nickname, created_at, class_id, public_id, learner_code) "
            "VALUES ('Simba', 'x', 1, 'p', 'ABCDEF')"
        )
    Database(path).init()
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT language FROM learners").fetchone() == ("en",)


def test_new_learners_are_english_unless_another_known_language_is_given(xx):
    assert _learner().json()["language"] == "en"
    assert _learner("Amina", language="xx").json()["language"] == "xx"
    res = _learner("Juma", language="zz")
    assert res.status_code == 422
    assert "known: en, xx" in res.text


def test_a_learner_reads_problems_feedback_and_hints_in_their_language(xx):
    me = _learner(language="xx").json()["public_id"]
    p = _problem("days-of-week", me)
    assert p["question"].startswith("xx ")
    assert set(p["choices"]) <= set(XX_DAYS)
    # The day on the other side: a recognised mistake, checked in their language too.
    day = next(d for d in XX_DAYS if d in p["question"])
    i = XX_DAYS.index(day)
    other = XX_DAYS[(i - 1) % 7] if "after" in p["question"] else XX_DAYS[(i + 1) % 7]
    url = f"/api/lesson/problems/{p['id']}/answer"
    wrong = client.post(url, json={"answer": p["choices"].index(other)}).json()
    assert wrong["misconception"] == "day-wrong-direction"
    hints = client.get(f"/api/lesson/problems/{p['id']}/hints").json()
    assert hints[0]["text"] == p["question"].rstrip("?")  # same words as the question here
    assert client.get(f"/api/learners/{me}/next-skill").json()["reason"] == "xx start here"


def test_feedback_lines_the_ai_wrote_in_english_are_only_for_english(xx, db):
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO feedback_lines (situation, line, model, created_at) "
            "VALUES ('first-try', 'You counted so carefully!', 'test', 'x')"
        )
    english = _learner("Amina").json()["public_id"]
    other = _learner("Juma", language="xx").json()["public_id"]
    for learner, line in [(other, "xx well done"), (english, "You counted so carefully!")]:
        p = _problem("add-within-10", learner)
        right = sum(p["operands"])
        res = client.post(f"/api/lesson/problems/{p['id']}/answer", json={"answer": right})
        assert res.json()["feedback"] == line


def test_teach_mode_and_other_learners_stay_in_english(xx):
    _learner("Juma", language="xx")
    assert not _problem("days-of-week")["question"].startswith("xx")  # no learner
    english = _learner("Amina").json()["public_id"]
    assert not _problem("days-of-week", english)["question"].startswith("xx")


def test_the_placement_check_thanks_in_their_language(xx):
    me = _learner(language="xx").json()["public_id"]
    step = client.post(f"/api/learners/{me}/placement").json()
    body = {"problem_id": step["problem"]["id"], "answer": 0}
    res = client.post(f"/api/placement/{step['placement_id']}/answer", json=body).json()
    assert res["message"] == "xx thank you"
