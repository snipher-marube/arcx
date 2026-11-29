"""Write word problems in the background, so lessons never wait for the AI model.

While the app runs, this writes one story at a time and saves it, always for the
skill with the fewest stories, until every skill that can have stories has
STORY_TARGET_PER_SKILL of them. Then it rests and checks again later. If Ollama
isn't running, it waits and tries again: the app works fully without a model.

See how many stories each skill has:

    uv run python -m services.story_writer
"""

from __future__ import annotations

import asyncio
import logging
import random

from config import settings
from services import ollama_client
from services.problems import generate_problem, has_generator
from services.skill_map import Skill, SkillMap
from services.story_store import StoryStore
from services.word_problems import can_write_story, write_word_problem

# uvicorn's logger, so these lines show next to the server's own output.
log = logging.getLogger("uvicorn.error")

REST_WHEN_FULL = 600.0  # seconds before checking again once every skill is full
RETRY_AFTER_ERROR = 300.0  # seconds to wait when the model can't be used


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


async def run(store: StoryStore, skill_map: SkillMap, target: int) -> None:
    """Keep every story skill topped up to `target` stories. Runs until cancelled."""
    skills = story_skills(skill_map)
    log.info("Story writer started: %d stories each for %d skills", target, len(skills))
    while True:
        try:
            skill = await write_one(store, skills, target)
        except ollama_client.TutorUnavailableError as e:
            log.info("Story writer waiting for the model: %s", e)
            await asyncio.sleep(RETRY_AFTER_ERROR)
            continue
        except Exception:
            # Never let one bad reply stop the writer, or crash the app.
            log.exception("Story writer hit an error; trying again later")
            await asyncio.sleep(RETRY_AFTER_ERROR)
            continue
        if skill is None:
            await asyncio.sleep(REST_WHEN_FULL)


def main() -> int:
    from dependencies import get_db, get_skill_map

    counts = StoryStore(get_db()).counts()
    target = settings.STORY_TARGET_PER_SKILL
    for skill in story_skills(get_skill_map()):
        print(f"  {skill.id:<40} {counts.get(skill.id, 0):>4} / {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
