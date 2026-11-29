"""Turn a generated sum into a short Kenyan word problem, using the AI model.

The maths stays in code: the sum and its answer come from the problem generator
(services/problems.py). The model only writes the story around them, and every
story is checked in code before a child sees it (`check_story`). A story that
fails the checks is thrown away; after a few failed tries we give up and the
caller keeps the plain sum. See docs/PEDAGOGY.md ("Maths in code, language in
the model").

Try it on the real model (it is slow, about 20-100 s per story on a laptop):

    uv run python -m services.word_problems              # a few skills
    uv run python -m services.word_problems add-within-10
"""

from __future__ import annotations

import asyncio
import random
import re
import sys

from services import ollama_client
from services.problems import Problem, generate_problem
from services.prompts import load_prompt
from services.skill_map import load_skill_map
from services.topic_guard import NUMBER_WORDS

# Kinds of problem a story can be written for: a sum with two numbers.
STORY_KINDS = {"add": ("+", "joining"), "subtract": ("-", "taking away")}

# Code picks the name and things for each story, so stories vary (left to itself
# the model always picks the first example name) and stay familiar. See
# docs/PEDAGOGY.md: names and things Kenyan children know.
NAMES = [
    "Wanjiru",
    "Otieno",
    "Kiprop",
    "Amina",
    "Achieng",
    "Mutua",
    "Njeri",
    "Baraka",
    "Chebet",
    "Juma",
    "Wairimu",
    "Omondi",
    "Zawadi",
    "Kamau",
    "Akinyi",
    "Hassan",
]
THINGS = [
    "mangoes",
    "mandazi",
    "pencils",
    "oranges",
    "bananas",
    "sweets",
    "eggs",
    "books",
    "chapatis",
    "goats",
    "chickens",
    "marbles",
    "shillings",
    "exercise books",
    "avocados",
]

MAX_STORY_LENGTH = 300  # characters: two short sentences for a 6-9 year old
MAX_TRIES = 3

_DIGITS = re.compile(r"\d+")
_NUMBER_WORD = re.compile(r"\b(?:" + "|".join(NUMBER_WORDS) + r")\b", re.IGNORECASE)
# A take-away story needs a take-away word, or the model may have written an
# adding story for a subtraction sum.
_TAKE_AWAY = re.compile(
    r"\b(?:left|remain\w*|away|ate|eats?|eaten|sold|sells?|spen[dt]s?|lost|los(?:e|es)"
    r"|took|takes?|used?|uses|broke|breaks?|fewer|less)\b",
    re.IGNORECASE,
)
_LEFT = re.compile(r"\b(?:left|remain\w*)\b", re.IGNORECASE)
# Child safety: a story must never ask the child about themselves.
_PERSONAL = re.compile(
    r"\b(?:your name|how old|where do you live|your school|phone|address|https?://|www\.)",
    re.IGNORECASE,
)


def can_write_story(problem: Problem) -> bool:
    return problem.kind in STORY_KINDS and len(problem.operands) == 2


def check_story(story: str, problem: Problem) -> list[str]:
    """Reasons the story can't be shown to a child. An empty list means it passed."""
    reasons = []
    a, b = problem.operands
    if not story:
        return ["The story is empty"]
    if len(story) > MAX_STORY_LENGTH:
        reasons.append(f"Longer than {MAX_STORY_LENGTH} characters")
    numbers = sorted(int(n) for n in _DIGITS.findall(story))
    if numbers != sorted([a, b]):
        reasons.append(f"Uses the numbers {numbers}, not exactly {a} and {b}")
    if _NUMBER_WORD.search(story):
        reasons.append("Has a number written as a word, so the numbers can't be checked")
    if story.count("?") != 1 or not story.endswith("?"):
        reasons.append("Doesn't end with exactly one question")
    if problem.kind == "subtract" and not _TAKE_AWAY.search(story):
        reasons.append("A take-away sum, but the story has no take-away word")
    if problem.kind == "add" and _LEFT.search(_question_sentence(story)):
        reasons.append("An adding sum, but the question asks what is left")
    if _PERSONAL.search(story):
        reasons.append("Asks for personal details or has a link")
    return reasons


def _question_sentence(story: str) -> str:
    sentences = re.split(r"(?<=[.!])\s+", story)
    return sentences[-1]


def _clean(reply: str) -> str:
    """Tidy a model reply: one line, no quotes or 'Word problem:' label around it."""
    text = " ".join(reply.split())
    text = re.sub(
        r"^(?:\*\*)?(?:word problem|problem|story)\s*:\s*(?:\*\*)?\s*", "", text, flags=re.I
    )
    return text.strip().strip('"“”').strip()


def build_prompt(problem: Problem, grade: int, rng: random.Random | None = None) -> str:
    rng = rng or random.Random()
    sign, action = STORY_KINDS[problem.kind]
    a, b = problem.operands
    return load_prompt(
        "word_problem",
        grade=grade,
        sum=f"{a} {sign} {b}",
        a=a,
        b=b,
        action=action,
        child=rng.choice(NAMES),
        things=rng.choice(THINGS),
    )


async def write_word_problem(problem: Problem, grade: int, tries: int = MAX_TRIES) -> str | None:
    """A checked word problem for `problem`, or None if the model never wrote a good one.

    Raises ollama_client.TutorUnavailableError if the model can't be used at all.
    """
    if not can_write_story(problem):
        raise ValueError(f"Can't write a story for a {problem.kind!r} problem")
    prompt = build_prompt(problem, grade)
    for _ in range(tries):
        try:
            reply = await ollama_client.chat(prompt, "Write the word problem.")
        except ollama_client.TutorTimeoutError:
            continue
        story = _clean(reply)
        if not check_story(story, problem):
            return story
    return None


# --- Try it from the command line -----------------------------------------------------

_DEMO_SKILLS = ["add-within-10", "subtract-within-10", "add-within-20", "subtract-within-20"]


async def _demo(skill_ids: list[str]) -> int:
    skill_map = load_skill_map()
    rng = random.Random()
    for skill_id in skill_ids:
        skill = skill_map.get(skill_id)
        problem = generate_problem(skill, rng)
        if not can_write_story(problem):
            print(f"{skill_id}: no stories for {problem.kind!r} problems", file=sys.stderr)
            continue
        prompt = build_prompt(problem, skill.grade)
        print(f"\n{skill_id}  {problem.question}  (answer {problem.answer})")
        try:
            reply = _clean(await ollama_client.chat(prompt, "Write the word problem."))
        except ollama_client.TutorTimeoutError as e:
            print(f"  TIMED OUT: {e}", flush=True)
            continue
        reasons = check_story(reply, problem)
        print(f"  {reply}")
        print("  ok" if not reasons else "  REJECTED: " + "; ".join(reasons), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_demo(sys.argv[1:] or _DEMO_SKILLS)))
