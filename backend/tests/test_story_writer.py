"""The background story writer. The model is faked."""

import asyncio

import pytest

import services.story_writer as story_writer
from config import settings
from services import ollama_client
from services.skill_map import load_skill_map
from services.story_store import StoryStore
from services.story_writer import next_skill, story_skills, write_one

SKILLS = story_skills(load_skill_map())


def test_story_skills_are_the_adding_and_take_away_skills():
    ids = [s.id for s in SKILLS]
    assert "add-within-10" in ids and "subtract-within-100-with-regrouping" in ids
    assert "make-10" not in ids  # missing number, not a two-number sum
    assert "count-to-20" not in ids
    assert ids == [s.id for s in load_skill_map() if s.id in ids]  # teaching order


def test_next_skill_fills_the_emptiest_first_in_teaching_order():
    a, b, c = SKILLS[:3]
    assert next_skill(SKILLS[:3], {}, 2) == a
    assert next_skill(SKILLS[:3], {a.id: 1}, 2) == b
    assert next_skill(SKILLS[:3], {a.id: 1, b.id: 1, c.id: 0}, 2) == c
    assert next_skill(SKILLS[:3], {a.id: 2, b.id: 2, c.id: 2}, 2) is None


@pytest.fixture
def fake_story(monkeypatch):
    """The model 'writes' a story that echoes the sum; returns the problems it got."""
    problems = []

    async def fake_write(problem, grade):
        problems.append(problem)
        return f"Story for {problem.operands}?"

    monkeypatch.setattr(story_writer, "write_word_problem", fake_write)
    return problems


def test_write_one_saves_a_story_with_the_generated_sum(db, fake_story):
    store = StoryStore(db)
    skill = asyncio.run(write_one(store, SKILLS, target=1))
    assert skill == SKILLS[0]
    story = store.take(skill.id)
    assert story.problem.operands == fake_story[0].operands
    assert story.problem.answer == fake_story[0].answer
    assert story.model == settings.OLLAMA_MODEL


def test_write_one_fills_every_skill_then_stops(db, fake_story):
    store = StoryStore(db)
    for _ in range(len(SKILLS) * 2):
        assert asyncio.run(write_one(store, SKILLS, target=2)) is not None
    assert store.counts() == {s.id: 2 for s in SKILLS}
    assert asyncio.run(write_one(store, SKILLS, target=2)) is None


def test_nothing_is_saved_when_the_model_gives_up(db, monkeypatch):
    async def gives_up(problem, grade):
        return None

    monkeypatch.setattr(story_writer, "write_word_problem", gives_up)
    store = StoryStore(db)
    assert asyncio.run(write_one(store, SKILLS, target=1)) == SKILLS[0]
    assert store.counts() == {}


def _run_briefly(db, monkeypatch, write):
    """Run the writer until it has slept twice, and return what it slept for."""
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr(story_writer, "write_word_problem", write)
    monkeypatch.setattr(story_writer.asyncio, "sleep", fake_sleep)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(story_writer.run(StoryStore(db), load_skill_map(), target=1))
    return sleeps


def test_run_waits_and_retries_when_the_model_is_not_running(db, monkeypatch):
    async def unavailable(problem, grade):
        raise ollama_client.TutorUnavailableError("Cannot reach Ollama")

    sleeps = _run_briefly(db, monkeypatch, unavailable)
    assert sleeps == [story_writer.RETRY_AFTER_ERROR] * 2


def test_run_survives_unexpected_errors(db, monkeypatch):
    async def broken(problem, grade):
        raise RuntimeError("model runner has unexpectedly stopped")

    sleeps = _run_briefly(db, monkeypatch, broken)
    assert sleeps == [story_writer.RETRY_AFTER_ERROR] * 2


def test_run_rests_when_every_skill_is_full(db, monkeypatch, fake_story):
    store = StoryStore(db)
    for _ in SKILLS:
        asyncio.run(write_one(store, SKILLS, target=1))
    sleeps = _run_briefly(db, monkeypatch, story_writer.write_word_problem)
    assert sleeps == [story_writer.REST_WHEN_FULL] * 2
