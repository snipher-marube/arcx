"""Saved word problems: add, count, and take the least-used one."""

from services.problems import Problem
from services.story_store import StoryStore

ADD = Problem("add-within-10", "add", "5 + 3 = ?", (5, 3), 8)
STORY = "Amina has 5 mangoes and gets 3 more. How many mangoes does she have?"


def test_take_returns_the_story_with_the_sums_answer(db):
    store = StoryStore(db)
    store.add(ADD, STORY, "qwen2.5:1.5b")
    story = store.take("add-within-10")
    assert story.problem == Problem("add-within-10", "add", STORY, (5, 3), 8)
    assert story.model == "qwen2.5:1.5b"
    assert story.times_used == 1


def test_take_returns_none_when_a_skill_has_no_stories(db):
    assert StoryStore(db).take("add-within-10") is None


def test_counts_per_skill(db):
    store = StoryStore(db)
    store.add(ADD, STORY, "m")
    store.add(ADD, STORY, "m")
    store.add(Problem("subtract-within-10", "subtract", "9 − 4 = ?", (9, 4), 5), "x?", "m")
    assert store.counts() == {"add-within-10": 2, "subtract-within-10": 1}


def test_every_story_is_used_before_any_repeats(db):
    store = StoryStore(db)
    ids = {store.add(ADD, f"Story {i}?", "m") for i in range(5)}
    first_round = {store.take("add-within-10").id for _ in range(5)}
    assert first_round == ids
    assert store.take("add-within-10").times_used == 2


def test_stories_survive_a_restart(db):
    StoryStore(db).add(ADD, STORY, "m")
    assert StoryStore(db).counts() == {"add-within-10": 1}
