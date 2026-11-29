"""The background writer: stories and feedback lines. The model is faked."""

import asyncio

import pytest

import services.background_writer as background_writer
from config import settings
from services import ollama_client
from services.background_writer import next_skill, story_skills, write_one
from services.feedback_lines import SITUATIONS
from services.feedback_store import FeedbackStore
from services.skill_map import load_skill_map
from services.story_store import StoryStore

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

    monkeypatch.setattr(background_writer, "write_word_problem", fake_write)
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

    monkeypatch.setattr(background_writer, "write_word_problem", gives_up)
    store = StoryStore(db)
    assert asyncio.run(write_one(store, SKILLS, target=1)) == SKILLS[0]
    assert store.counts() == {}


def _run_briefly(db, monkeypatch, write, story_target=1, feedback_target=0):
    """Run the writer until it has slept twice, and return what it slept for."""
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr(background_writer, "write_word_problem", write)
    monkeypatch.setattr(background_writer.asyncio, "sleep", fake_sleep)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(
            background_writer.run(
                StoryStore(db), FeedbackStore(db), load_skill_map(), story_target, feedback_target
            )
        )
    return sleeps


def test_run_waits_and_retries_when_the_model_is_not_running(db, monkeypatch):
    async def unavailable(problem, grade):
        raise ollama_client.TutorUnavailableError("Cannot reach Ollama")

    sleeps = _run_briefly(db, monkeypatch, unavailable)
    assert sleeps == [background_writer.RETRY_AFTER_ERROR] * 2


def test_run_survives_unexpected_errors(db, monkeypatch):
    async def broken(problem, grade):
        raise RuntimeError("model runner has unexpectedly stopped")

    sleeps = _run_briefly(db, monkeypatch, broken)
    assert sleeps == [background_writer.RETRY_AFTER_ERROR] * 2


def test_run_rests_when_every_skill_is_full(db, monkeypatch, fake_story):
    store = StoryStore(db)
    for _ in SKILLS:
        asyncio.run(write_one(store, SKILLS, target=1))
    sleeps = _run_briefly(db, monkeypatch, background_writer.write_word_problem)
    assert sleeps == [background_writer.REST_WHEN_FULL] * 2


# --- Feedback lines ----------------------------------------------------------------


@pytest.fixture
def fake_lines(monkeypatch):
    """The model 'writes' a new line each time; returns what it was asked to avoid."""
    avoided = []

    async def fake_write(situation, avoid):
        avoided.append(list(avoid))
        return f"Line {len(avoided)} for {situation}."

    monkeypatch.setattr(background_writer, "write_feedback_line", fake_write)
    return avoided


def test_write_feedback_one_fills_every_situation_then_stops(db, fake_lines):
    store = FeedbackStore(db)
    for _ in range(len(SITUATIONS) * 2):
        assert asyncio.run(background_writer.write_feedback_one(store, target=2)) is not None
    assert store.counts() == {s: 2 for s in SITUATIONS}
    assert asyncio.run(background_writer.write_feedback_one(store, target=2)) is None


def test_the_model_is_shown_lines_it_already_wrote(db, fake_lines):
    store = FeedbackStore(db)
    for _ in range(len(SITUATIONS) + 1):
        asyncio.run(background_writer.write_feedback_one(store, target=5))
    assert fake_lines[0] == []
    assert len(fake_lines[-1]) == 1  # the second round for a situation sees the first line


def test_run_takes_turns_between_feedback_and_stories(db, monkeypatch, fake_story, fake_lines):
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        raise asyncio.CancelledError

    monkeypatch.setattr(background_writer.asyncio, "sleep", fake_sleep)
    stories, feedback = StoryStore(db), FeedbackStore(db)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(background_writer.run(stories, feedback, load_skill_map(), 1, 1))
    # Everything filled, alternating jobs, then a rest.
    assert stories.counts() == {s.id: 1 for s in SKILLS}
    assert feedback.counts() == {s: 1 for s in SITUATIONS}
    assert sleeps == [background_writer.REST_WHEN_FULL]


def test_run_rests_when_the_model_keeps_repeating_itself(db, monkeypatch):
    async def same_line(situation, avoid):
        return "Well done!"

    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        raise asyncio.CancelledError

    monkeypatch.setattr(background_writer, "write_feedback_line", same_line)
    monkeypatch.setattr(background_writer.asyncio, "sleep", fake_sleep)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(
            background_writer.run(StoryStore(db), FeedbackStore(db), load_skill_map(), 0, 50)
        )
    assert sleeps == [background_writer.REST_WHEN_FULL]
