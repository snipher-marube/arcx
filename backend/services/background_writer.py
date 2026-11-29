"""Write word problems and feedback lines in the background, so lessons never wait for the AI.

While the app runs, this takes turns between two jobs, saving one item at a time:
- a story for the skill with the fewest, until every story skill has
  STORY_TARGET_PER_SKILL of them
- a feedback line for the situation with the fewest, until each has
  FEEDBACK_TARGET_PER_SITUATION of them
Then it rests and checks again later. If Ollama isn't running, it waits and tries
again: the app works fully without a model.

See how many stories and feedback lines there are:

    uv run python -m services.background_writer
"""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable

from config import settings
from services import ollama_client
from services.feedback_lines import SITUATIONS, write_feedback_line
from services.feedback_store import FeedbackStore
from services.problems import generate_problem, has_generator
from services.skill_map import Skill, SkillMap
from services.story_store import StoryStore
from services.word_problems import can_write_story, write_word_problem

# uvicorn's logger, so these lines show next to the server's own output.
log = logging.getLogger("uvicorn.error")

REST_WHEN_FULL = 600.0  # seconds before checking again once every skill is full
RETRY_AFTER_ERROR = 300.0  # seconds to wait when the model can't be used
MAX_MISSES = 10  # rounds in a row that save nothing new (bad or repeated lines) before resting


def story_skills(skill_map: SkillMap) -> list[Skill]:
    """Skills whose problems are adding or take-away sums, in teaching order."""
    rng = random.Random(0)
    return [
        s for s in skill_map if has_generator(s.id) and can_write_story(generate_problem(s, rng))
    ]


def next_skill(skills: list[Skill], counts: dict[str, int], target: int) -> Skill | None:
    """The skill with the fewest stories, earliest in teaching order. None when all are full."""
    hungry = [s for s in skills if counts.get(s.id, 0) < target]
    return min(hungry, key=lambda s: counts.get(s.id, 0), default=None)


async def write_one(
    store: StoryStore, skills: list[Skill], target: int, rng: random.Random | None = None
) -> Skill | None:
    """Try to write and save one story. Returns the skill it was for, or None if all are full.

    Raises ollama_client.TutorUnavailableError when the model can't be used.
    """
    skill = next_skill(skills, store.counts(), target)
    if skill is None:
        return None
    problem = generate_problem(skill, rng or random.Random())
    story = await write_word_problem(problem, skill.grade)
    if story is not None:
        store.add(problem, story, settings.OLLAMA_MODEL)
    return skill


async def write_feedback_one(store: FeedbackStore, target: int) -> str | None:
    """Try to write and save one feedback line. Returns the situation, or None if all are full.

    Raises ollama_client.TutorUnavailableError when the model can't be used.
    """
    counts = store.counts()
    hungry = [s for s in SITUATIONS if counts.get(s, 0) < target]
    situation = min(hungry, key=lambda s: counts.get(s, 0), default=None)
    if situation is None:
        return None
    line = await write_feedback_line(situation, store.sample(situation))
    if line is not None:
        store.add(situation, line, settings.OLLAMA_MODEL)  # False for a repeat; that's fine
    return situation


async def run(
    stories: StoryStore,
    feedback: FeedbackStore,
    skill_map: SkillMap,
    story_target: int,
    feedback_target: int,
) -> None:
    """Keep stories and feedback lines topped up to their targets. Runs until cancelled.

    Takes turns between the two jobs, so one that keeps failing doesn't block the other.
    """
    skills = story_skills(skill_map)
    jobs: list[Callable[[], Awaitable[object | None]]] = []
    if feedback_target > 0:
        jobs.append(lambda: write_feedback_one(feedback, feedback_target))
    if story_target > 0:
        jobs.append(lambda: write_one(stories, skills, story_target))
    log.info(
        "Background writer started: %d feedback lines per situation, %d stories per skill",
        feedback_target,
        story_target,
    )

    def saved() -> int:
        return sum(stories.counts().values()) + sum(feedback.counts().values())

    turn = 0
    misses = 0  # rounds in a row that saved nothing new
    while jobs:
        before = saved()
        try:
            worked = None
            for i in range(len(jobs)):  # this turn's job first, then the others if it's full
                worked = await jobs[(turn + i) % len(jobs)]()
                if worked is not None:
                    break
            turn += 1
        except ollama_client.TutorUnavailableError as e:
            log.info("Background writer waiting for the model: %s", e)
            await asyncio.sleep(RETRY_AFTER_ERROR)
            continue
        except Exception:
            # Never let one bad reply stop the writer, or crash the app.
            log.exception("Background writer hit an error; trying again later")
            await asyncio.sleep(RETRY_AFTER_ERROR)
            continue
        if worked is None:  # everything is full
            await asyncio.sleep(REST_WHEN_FULL)
            continue
        misses = 0 if saved() > before else misses + 1
        if misses >= MAX_MISSES:
            log.info("Background writer saved nothing new %d times in a row; resting", misses)
            misses = 0
            await asyncio.sleep(REST_WHEN_FULL)


def main() -> int:
    from dependencies import get_db, get_skill_map

    counts = StoryStore(get_db()).counts()
    target = settings.STORY_TARGET_PER_SKILL
    print("Stories")
    for skill in story_skills(get_skill_map()):
        print(f"  {skill.id:<40} {counts.get(skill.id, 0):>4} / {target}")
    counts = FeedbackStore(get_db()).counts()
    target = settings.FEEDBACK_TARGET_PER_SITUATION
    print("Feedback lines")
    for situation in SITUATIONS:
        print(f"  {situation:<40} {counts.get(situation, 0):>4} / {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
