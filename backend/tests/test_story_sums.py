"""Word problems in "Ask a question": the model's sum is used only if code agrees."""

import asyncio

import pytest

from services import story_sums
from services.story_sums import check_model_sum, checkable, story_numbers, story_sign


@pytest.mark.parametrize(
    "story, numbers",
    [
        ("Amina has 3 mangoes and gets 4 more.", [3, 4]),
        ("Wanjiru has nine pencils. She loses two.", [9, 2]),
        ("Otieno has twenty-five shillings and gets 30 more.", [25, 30]),
        ("Ten birds and twelve birds", [10, 12]),
        ("No numbers here", []),
    ],
)
def test_finds_the_numbers_in_digits_or_words(story, numbers):
    assert story_numbers(story) == numbers


@pytest.mark.parametrize(
    "story, sign",
    [
        ("Amina has 3 mangoes and gets 4 more. How many does she have?", "+"),
        ("8 goats and 7 cows. How many animals altogether?", "+"),
        ("Juma had 12 sweets. He ate 5. How many are left?", "-"),
        ("Kip has 15 balls and Ali has 9. How many more balls does Kip have than Ali?", "-"),
        ("A bus had 40 people. 13 got off. How many are on the bus?", "-"),
        ("Find the difference between 9 and 4.", "-"),
        ("Juma found 4 shells, then found 6 more. How many shells?", "+"),
        ("Wanjiru gave Ali 4 sweets.", None),  # giving can be adding or taking away
        ("Ali had 20 shillings. He bought a pen for 15. How much change does he get?", "-"),
        ("Juma had 5 sweets left and got 3 more.", None),  # says both
        ("There are 5 cats and 3 dogs.", None),  # says neither
    ],
)
def test_reads_adding_or_taking_away_from_the_words(story, sign):
    assert story_sign(story) == sign


@pytest.mark.parametrize(
    "story",
    [
        "I have 5 books, 3 pens and 2 rulers. How many things altogether?",  # three numbers
        "Half of 10 is what?",
        "4 children share 12 mangoes. How many each?",
        "Amina has 3 mangoes.",  # no adding or take-away words
    ],
)
def test_stories_code_cant_check_never_reach_the_model(story):
    assert checkable(story) is None


@pytest.mark.parametrize(
    "reply, expected",
    [
        ("3 + 4", "3 + 4"),
        ("4+3", "4 + 3"),
        ("`3 + 4`", "3 + 4"),
        ("7", None),  # the answer, not the sum
        ("3 + 5", None),  # a number not in the story
        ("3 - 4", None),  # the wrong sign
        ("3 + 4 = 7", "3 + 4"),  # the answer is dropped: code works it out
        ("3 + 4 = 8", "3 + 4"),  # even a wrong one, which is never shown
        ("3 + 4 = seven", None),
        ("Sure! The sum is 3 + 4.", None),  # words are never passed through
        ("What is your name? 3 + 4", None),
    ],
)
def test_uses_the_model_reply_only_when_it_is_exactly_the_story_sum(reply, expected):
    assert check_model_sum(reply, [3, 4], "+") == expected


def test_a_take_away_is_always_bigger_minus_smaller():
    assert check_model_sum("5 - 12", [12, 5], "-") == "12 - 5"


def _explain(story, reply):
    async def fake_chat(system, message, max_tokens=None):
        assert message == f"Story: {story}\nSum:"
        assert max_tokens == story_sums.MAX_SUM_TOKENS
        return reply

    story_sums.chat, real = fake_chat, story_sums.chat
    try:
        return asyncio.run(story_sums.explain_story(story))
    finally:
        story_sums.chat = real


def test_explains_a_checked_story_sum_in_code():
    text = _explain("Juma had 12 sweets. He ate 5. How many are left?", "12 - 5")
    assert text.startswith("The story is the sum 12\u00a0-\u00a05.\n")
    assert text.endswith("So 12 - 5 = 7.")


def test_a_model_reply_that_disagrees_gives_none():
    assert _explain("Juma had 12 sweets. He ate 5. How many are left?", "12 + 5") is None
