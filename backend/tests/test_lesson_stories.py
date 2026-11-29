"""Lessons sometimes give a saved word problem instead of a plain sum."""

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app
from services.problems import Problem, is_story, sum_text
from services.story_store import StoryStore

client = TestClient(app)

STORY = "Amina has 5 mangoes and gets 3 more. How many mangoes does she have?"
FIVE_PLUS_THREE = Problem("add-within-10", "add", "5 + 3 = ?", (5, 3), 8)


@pytest.fixture
def stories(db):
    store = StoryStore(db)
    store.add(FIVE_PLUS_THREE, STORY, "qwen2.5:1.5b")
    return store


def _new_problem(skill_id="add-within-10"):
    res = client.post("/api/lesson/problems", json={"skill_id": skill_id})
    assert res.status_code == 201
    return res.json()


def test_gives_a_saved_story_with_its_sum(stories, monkeypatch):
    monkeypatch.setattr(settings, "STORY_SHARE", 1.0)
    body = _new_problem()
    assert body["question"] == STORY
    assert body["story"] is True
    assert body["kind"] == "add"
    assert body["operands"] == [5, 3]  # the visuals and hints still use the sum


def test_never_gives_a_story_when_share_is_zero(stories, monkeypatch):
    monkeypatch.setattr(settings, "STORY_SHARE", 0.0)
    for _ in range(10):
        body = _new_problem()
        assert body["story"] is False and body["question"].endswith("= ?")


def test_gives_a_plain_sum_when_the_skill_has_no_stories(stories, monkeypatch):
    monkeypatch.setattr(settings, "STORY_SHARE", 1.0)
    body = _new_problem("subtract-within-10")
    assert body["story"] is False and body["question"].endswith("= ?")


def test_a_story_is_checked_against_the_sums_answer(stories, monkeypatch):
    monkeypatch.setattr(settings, "STORY_SHARE", 1.0)
    problem_id = _new_problem()["id"]
    wrong = client.post(f"/api/lesson/problems/{problem_id}/answer", json={"answer": 7})
    assert wrong.json()["correct"] is False
    right = client.post(f"/api/lesson/problems/{problem_id}/answer", json={"answer": 8})
    assert right.json()["correct"] is True


def test_first_hint_for_a_story_turns_it_into_the_sum(stories, monkeypatch):
    monkeypatch.setattr(settings, "STORY_SHARE", 1.0)
    problem_id = _new_problem()["id"]
    hints = client.get(f"/api/lesson/problems/{problem_id}/hints").json()
    assert hints[0]["text"] == "The story is the sum 5 + 3. Start at 5. Count on 3 more."
    assert "8" not in hints[0]["text"]  # never the answer


def test_hint_for_a_plain_sum_is_unchanged(db, monkeypatch):
    monkeypatch.setattr(settings, "STORY_SHARE", 0.0)
    problem_id = _new_problem()["id"]
    hints = client.get(f"/api/lesson/problems/{problem_id}/hints").json()
    assert not hints[0]["text"].startswith("The story")


def test_is_story_and_sum_text():
    assert not is_story(FIVE_PLUS_THREE)
    assert is_story(Problem("add-within-10", "add", STORY, (5, 3), 8))
    assert not is_story(Problem("count-to-20", "count", "Count the objects.", (7,), 7))
    assert sum_text(FIVE_PLUS_THREE) == "5 + 3"
    assert sum_text(Problem("s", "subtract", "9 − 4 = ?", (9, 4), 5)) == "9 − 4"
    assert sum_text(Problem("m", "missing-addend", "4 + ? = 10", (4, 10), 6)) is None
