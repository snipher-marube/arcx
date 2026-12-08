"""Word problems in "Ask a question": the AI writes the sum, code checks and explains it.

A child types "Amina has 3 mangoes and gets 4 more. How many does she have?". The
model is asked only for the sum ("3 + 4"). Its reply is never shown: code uses it
only when all of these agree, otherwise the child gets the not-sure reply.

- The story has exactly two numbers (digits or words), and the sum uses both.
- The story's words say adding ("more", "altogether") or taking away ("ate",
  "left"), not both and not neither, and the model's sign is the same.

Then code works out the answer and explains it (services/typed_sums.py). A
take-away story is always the bigger number take away the smaller.
"""

from __future__ import annotations

import re

from services.messages import msg
from services.ollama_client import chat
from services.prompts import load_prompt
from services.typed_sums import explain_typed_sum
from services.word_problems import _NOT_ADDING, _TAKE_AWAY

_ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_WORD_VALUE = {w: i for i, w in enumerate(_ONES)} | {w: 20 + 10 * i for i, w in enumerate(_TENS)}
_NUMBER = re.compile(
    r"\d+|\b(?:" + "|".join(_TENS) + r")(?:[\s-](?:" + "|".join(_ONES[1:10]) + r"))?\b"
    r"|\b(?:" + "|".join(_ONES) + r")\b",
    re.IGNORECASE,
)
# Numbers that aren't adding or taking away: leave those stories to a teacher.
_OTHER_MATHS = re.compile(r"\b(?:half|halves|double|times|each|share\w*|hundred|thousand)\b", re.I)
_ADDING = re.compile(
    r"\b(?:more|altogether|in all|total|together|plus|another|buys?|bought|gets?|got"
    r"|finds?|found|picks?|picked|joins?|joined|adds?|added|comes?|came)\b",
    re.IGNORECASE,
)
# "How much change" is taking away; only here, since story writing doesn't use it.
_CHANGE = re.compile(r"\bchange\b", re.IGNORECASE)
# "3 + 4 = 7" counts as "3 + 4": the answer after "=" is never shown, code works it out.
_MODEL_SUM = re.compile(r"^\s*(\d+)\s*([+\-−])\s*(\d+)\s*(?:=\s*\d+\s*)?\.?\s*$")
MAX_SUM_TOKENS = 12  # "12 + 7" is a few tokens: a short cap keeps the model quick


def story_numbers(story: str) -> list[int]:
    """The numbers in a story, in order: digits, and words like "five" or "twenty-one"."""
    out = []
    for match in _NUMBER.finditer(story):
        text = match[0].lower()
        if text.isdigit():
            out.append(int(text))
        else:
            parts = re.split(r"[\s-]", text)
            out.append(sum(_WORD_VALUE[p] for p in parts))
    return out


def story_sign(story: str) -> str | None:
    """ "+" or "-" from the story's words, or None if they say both or neither."""
    getting_off = re.compile(r"\b(?:got|gets?|getting) (?:off|out)\b", re.I)
    taking = (
        _TAKE_AWAY.search(story)
        or _NOT_ADDING.search(story)
        or getting_off.search(story)
        or _CHANGE.search(story)
    )
    # These words aren't adding here: "How many more ... than" asks for a difference,
    # "got off the bus" is taking away, "Find the difference" is an instruction, and
    # in "bought a pen ... how much change does he get" neither word adds.
    not_adding = [r"how many more", getting_off.pattern, r"(?:^|[.?!]\s*)find\b"]
    if _CHANGE.search(story):
        not_adding.append(r"\b(?:buys?|bought|gets?)\b")
    adding = _ADDING.search(re.sub("|".join(not_adding), " ", story, flags=re.I))
    if bool(taking) == bool(adding):
        return None
    return "-" if taking else "+"


def checkable(story: str) -> tuple[list[int], str] | None:
    """The story's two numbers and sign, if code can check a sum for it."""
    if _OTHER_MATHS.search(story):
        return None
    numbers, sign = story_numbers(story), story_sign(story)
    if len(numbers) != 2 or sign is None:
        return None
    return numbers, sign


def check_model_sum(reply: str, numbers: list[int], sign: str) -> str | None:
    """The sum to explain, like "7 - 3", if the model's reply agrees with the story."""
    match = _MODEL_SUM.match(reply.strip().strip("`"))
    if match is None:
        return None
    a, model_sign, b = int(match[1]), match[2].replace("−", "-"), int(match[3])
    if sorted((a, b)) != sorted(numbers) or model_sign != sign:
        return None
    if sign == "-":
        a, b = max(numbers), min(numbers)
    return f"{a} {sign} {b}"


async def ask_for_sum(story: str) -> str:
    """The model's reply when asked for the story's sum, unchecked."""
    return await chat(
        load_prompt("story_to_sum"), f"Story: {story}\nSum:", max_tokens=MAX_SUM_TOKENS
    )


async def explain_story(story: str) -> str | None:
    """Steps for a word problem, starting with its sum; None if it can't be checked.

    The model is only asked when code can check its reply, so a story with three
    numbers, or no adding or take-away words, gets None without waiting for it.
    """
    found = checkable(story)
    if found is None:
        return None
    numbers, sign = found
    total = check_model_sum(await ask_for_sum(story), numbers, sign)
    if total is None:
        return None
    steps = explain_typed_sum(total)
    # No-break spaces, so "12 - 5" never splits across two lines.
    if not steps:
        return None
    return f"{msg('ask.story-is-sum', sum=total.replace(' ', '\u00a0'))}\n{steps}"
