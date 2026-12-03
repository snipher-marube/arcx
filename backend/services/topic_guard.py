"""Keep free questions on maths, in code, before the AI model is called.

Small models don't reliably follow "only talk about maths" in a prompt (see
docs/CHILD_SAFETY.md), so the app checks first: a question with no numbers in it
gets a fixed, friendly reply and never reaches the model.

This is a coarse first gate. A question with a number can still be off topic
("I am 7, what is your name?"); the prompt and the short reply cap handle those.
"""

from __future__ import annotations

import re

from services.prompts import load_prompt

# Number words a Grade 1-3 child might type instead of digits ("five plus three").
NUMBER_WORDS = (
    "zero one two three four five six seven eight nine ten "
    "eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen "
    "twenty thirty forty fifty sixty seventy eighty ninety hundred thousand "
    "half halves double"
).split()

_HAS_NUMBER = re.compile(r"\d|\b(?:" + "|".join(NUMBER_WORDS) + r")\b", re.IGNORECASE)


def has_numbers(question: str) -> bool:
    """True if the question has a digit or an English number word in it."""
    return _HAS_NUMBER.search(question) is not None


def not_sure_reply() -> str:
    """The fixed reply when the answer can't be checked. Editable in backend/prompts/."""
    return load_prompt("not_sure_reply")


def off_topic_reply() -> str:
    """The fixed reply for questions with no numbers. Editable in backend/prompts/."""
    return load_prompt("off_topic_reply")
