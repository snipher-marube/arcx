"""Short, varied feedback lines written by the AI model, checked in code.

After every answer the child hears a line of feedback. Hearing the same three
lines all day feels robotic (docs/PEDAGOGY.md), so the model writes a pool of
lines for each situation in the background. Every line is checked in code
first (`check_line`). Feedback for a recognised mistake stays fixed in
services/answer_checker.py: it names the mistake, so it isn't varied.

Try it on the real model:

    uv run python -m services.feedback_lines
"""

from __future__ import annotations

import asyncio
import random
import re
import sys

from services import ollama_client
from services.prompts import load_prompt
from services.topic_guard import NUMBER_WORDS

# The situations, with the fixed line used until the pool has lines.
SITUATIONS = {
    "first-try": (
        "got the answer right on the first try",
        "Well done! You worked it out.",
    ),
    "after-trying": (
        "got the answer right after a few tries",
        "You kept trying and you got it. Well done!",
    ),
    "not-yet": (
        "gave a wrong answer and is about to see a hint",
        "Not quite yet. Let's look at a hint together.",
    ),
}

# What each line praises or says, picked at random by code. Left to itself, the model
# writes "Good job! You figured it out." nearly every time. These also keep the praise
# on effort and strategy (docs/PEDAGOGY.md).
FOCUSES = {
    "first-try": [
        "counting carefully",
        "thinking step by step",
        "checking the answer",
        "using what they already know",
        "taking their time",
        "working it out by themselves",
        "looking closely at the numbers",
    ],
    "after-trying": [
        "not giving up",
        "trying again after a mistake",
        "learning from a mistake",
        "working hard",
        "keeping going",
        "trying a new way",
        "using the hint well",
    ],
    "not-yet": [
        "mistakes help us learn",
        "looking at it again together",
        "trying once more",
        "it is fine not to know yet",
        "a hint can help",
        "being brave and trying",
        "going slowly and carefully",
    ],
}

MAX_LINE_LENGTH = 80  # characters: one short spoken sentence

_DIGITS = re.compile(r"\d")
# "one" is left out: "that one" and "this one" are normal in feedback and say no number.
_NUMBER_WORD = re.compile(
    r"\b(?:" + "|".join(w for w in NUMBER_WORDS if w != "one") + r")\b", re.IGNORECASE
)
# Praise effort and strategy, never ability or speed (docs/CHILD_SAFETY.md): praising
# speed teaches children that slow, careful thinking is worse.
_ABILITY = re.compile(
    r"\b(?:smart\w*|clever\w*|genius\w*|brilliant|intelligent|gifted|talented|natural"
    r"|quick\w*|fast\w*|speed\w*)\b",
    re.IGNORECASE,
)
# Never shame a wrong answer.
_SHAMING = re.compile(
    r"\b(?:wrong|bad|stupid|silly|dumb|lazy|easy|fail\w*|terrible|careless|disappoint\w*"
    r"|do better)\b",
    re.IGNORECASE,
)
_PERSONAL = re.compile(
    r"\b(?:your name|how old|where do you live|your school|phone|address)\b|https?://|www\.",
    re.IGNORECASE,
)
# A praise line mustn't sound like "not yet", and a "not yet" line mustn't praise the answer.
# Includes the future ("Keep trying and you'll get it"), which tells a child who just got
# it right that they haven't yet.
_NOT_YET_WORDS = re.compile(
    r"\b(?:not|again|hint|almost|nearly|yet|keep trying|you'll|you will|next time)\b",
    re.IGNORECASE,
)
# For "not yet": anything that could tell a child a wrong answer is right. "Right" is
# allowed only in "on the right track". The real model wrote "You're right! Let's look
# at the hint together." for a wrong answer.
_PRAISE_WORDS = re.compile(
    r"\b(?:well done|great job|good job|nice job|correct|you got it|you did it|figured it out"
    r"|excellent|perfect|amazing|awesome|yes|yay|hooray|right(?! track))\b",
    re.IGNORECASE,
)


def check_line(line: str, situation: str) -> list[str]:
    """Reasons the line can't be said to a child. An empty list means it passed."""
    if not line:
        return ["The line is empty"]
    reasons = []
    if len(line) > MAX_LINE_LENGTH:
        reasons.append(f"Longer than {MAX_LINE_LENGTH} characters")
    if _DIGITS.search(line) or _NUMBER_WORD.search(line):
        reasons.append("Has a number in it")
    if "?" in line:
        reasons.append("Asks a question")
    if _ABILITY.search(line):
        reasons.append("Praises ability or speed, not effort")
    if _SHAMING.search(line):
        reasons.append("Has a word that could shame a child")
    if _PERSONAL.search(line):
        reasons.append("Asks for personal details or has a link")
    if situation == "not-yet" and _PRAISE_WORDS.search(line):
        reasons.append("Praises an answer that isn't right yet")
    if situation != "not-yet" and _NOT_YET_WORDS.search(line):
        reasons.append("Sounds like the answer isn't right")
    return reasons


def same_line_key(line: str) -> str:
    """Lines that differ only in capitals, spaces or punctuation count as the same line."""
    return " ".join(re.sub(r"[^\w\s']", " ", line.lower()).split())


def _clean(reply: str) -> str:
    """One line, without quotes or a leading label."""
    text = " ".join(reply.split())
    text = re.sub(r"^(?:\*\*)?(?:sentence|line|feedback)\s*:\s*(?:\*\*)?\s*", "", text, flags=re.I)
    return text.strip().strip('"“”').strip()


def build_prompt(situation: str, avoid: list[str], focus: str) -> str:
    description, example = SITUATIONS[situation]
    return load_prompt(
        "feedback_line",
        situation=description,
        focus=focus,
        example=example,
        avoid=" / ".join(avoid) if avoid else "(none yet)",
    )


async def write_feedback_line(situation: str, avoid: list[str]) -> str | None:
    """One checked line for the situation, or None if the model's line failed the checks.

    Raises ollama_client.TutorUnavailableError if the model can't be used at all.
    """
    if situation not in SITUATIONS:
        raise ValueError(f"Unknown situation: {situation!r}")
    prompt = build_prompt(situation, avoid, random.choice(FOCUSES[situation]))
    try:
        reply = await ollama_client.chat(prompt, "Write the sentence.")
    except ollama_client.TutorTimeoutError:
        return None
    line = _clean(reply)
    return None if check_line(line, situation) else line


async def _demo(count: int) -> int:
    """Write `count` lines per situation, showing the model the lines it already wrote."""
    for situation in SITUATIONS:
        print(f"\n{situation}")
        kept: list[str] = []
        for _ in range(count):
            focus = random.choice(FOCUSES[situation])
            prompt = build_prompt(situation, kept[-10:], focus)
            reply = _clean(await ollama_client.chat(prompt, "Write the sentence."))
            reasons = check_line(reply, situation)
            if not reasons and same_line_key(reply) in {same_line_key(k) for k in kept}:
                reasons = ["Repeats a line already written"]
            if not reasons:
                kept.append(reply)
            print(
                f"  [{focus}] {reply}\n    "
                + ("ok" if not reasons else "REJECTED: " + "; ".join(reasons))
            )
        print(f"  -> {len(kept)} new lines out of {count}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_demo(int(sys.argv[1]) if len(sys.argv) > 1 else 4)))
