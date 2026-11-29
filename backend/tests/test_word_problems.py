"""Word problems: the model writes the story, code checks it. No real model is called."""

import asyncio
import random

import pytest

import services.word_problems as word_problems
from services import ollama_client
from services.problems import Problem
from services.word_problems import (
    Cast,
    build_prompt,
    can_write_story,
    check_story,
    pick_cast,
    write_word_problem,
)

ADD = Problem("add-within-10", "add", "5 + 3 = ?", (5, 3), 8)
SUBTRACT = Problem("subtract-within-10", "subtract", "9 − 4 = ?", (9, 4), 5)


# --- check_story ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("problem", "story"),
    [
        (
            ADD,
            "Wanjiru has 5 mangoes. Her mother gives her 3 more. How many mangoes does she have?",
        ),
        (ADD, "Otieno has 3 pencils and buys 5 more. How many pencils does he have now?"),
        (SUBTRACT, "Amina has 9 mandazi. She eats 4 of them. How many mandazi are left?"),
        (SUBTRACT, "Kiprop had 9 shillings and spent 4 shillings. How much money does he have?"),
    ],
)
def test_good_stories_pass(problem, story):
    assert check_story(story, problem) == []


@pytest.mark.parametrize(
    ("story", "reason"),
    [
        ("", "empty"),
        ("Wanjiru has 5 mangoes and gets 3 more. She has 8 mangoes. How many?", "numbers"),
        ("Wanjiru has 5 mangoes and gets 4 more. How many does she have?", "numbers"),
        ("Wanjiru has 5 mangoes and gets 3 more on 2 days. How many?", "numbers"),
        ("Wanjiru has 5 mangoes and gets 3 more from two friends. How many?", "word"),
        ("Wanjiru has five mangoes and gets 3 more. How many does she have?", "numbers"),
        ("Wanjiru has 5 mangoes and gets 3 more.", "question"),
        ("How many? Wanjiru has 5 mangoes and gets 3 more.", "question"),
        ("Wanjiru has 5 mangoes. Is that a lot? She gets 3 more. How many?", "question"),
        ("Wanjiru has 5 mangoes and gets 3 more. How many are left?", "difference"),
        # Real qwen2.5:1.5b story for 8 + 6 that is really 8 - 6:
        (
            "Wanjiru needed to make 5 chapatis. She had already made 3 chapatis. "
            "How many more chapatis does Wanjiru need to make?",
            "difference",
        ),
        ("Wanjiru has 5 mangoes and Amina has 3. How many fewer does Amina have?", "difference"),
        ("Wanjiru has 5 mangoes and gets 3 more. What is your name?", "personal"),
        ("Wanjiru has 5 mangoes and gets 3 more. " + "Very nice. " * 30 + "How many?", "Longer"),
    ],
)
def test_bad_adding_stories_are_rejected(story, reason):
    reasons = check_story(story, ADD)
    assert any(reason in r for r in reasons), reasons


def test_take_away_story_needs_a_take_away_word():
    story = "Amina has 9 mandazi and her friend brings 4. How many mandazi does she have?"
    assert any("take-away" in r for r in check_story(story, SUBTRACT))


def test_only_two_number_sums_get_stories():
    assert can_write_story(ADD) and can_write_story(SUBTRACT)
    assert not can_write_story(Problem("make-10", "missing-addend", "4 + ? = 10", (4, 10), 6))
    assert not can_write_story(Problem("count-to-20", "count", "Count", (7,), 7))


def test_prompt_has_the_sum_and_grade():
    prompt = build_prompt(SUBTRACT, grade=1, cast=Cast("Amina", "mandazi"))
    assert "9 - 4" in prompt and "Grade 1" in prompt and "taking away" in prompt
    assert "Amina" in prompt and "she and her" in prompt and "mandazi" in prompt
    assert "{" not in prompt


def test_names_and_things_vary():
    rng = random.Random(1)
    casts = {pick_cast(rng) for _ in range(30)}
    assert len({c.child for c in casts}) > 5 and len({c.things for c in casts}) > 5


def test_every_name_has_pronouns():
    assert {Cast(name, "eggs").pronouns for name in word_problems.NAMES} == {
        "she and her",
        "he and his",
    }


WANJIRU = Cast("Wanjiru", "mangoes")
OTIENO = Cast("Otieno", "mangoes")


def test_story_must_use_the_picked_name():
    story = "Amina has 5 mangoes and gets 3 more. How many mangoes does she have?"
    assert any("name Wanjiru" in r for r in check_story(story, ADD, WANJIRU))


def test_story_must_use_the_right_pronoun():
    girl = "Wanjiru has 5 mangoes and gets 3 more. How many mangoes does she have?"
    boy = "Otieno has 5 mangoes and gets 3 more. How many mangoes does he have?"
    assert check_story(girl, ADD, WANJIRU) == []
    assert check_story(boy, ADD, OTIENO) == []
    wrong = "Wanjiru has 5 mangoes and gets 3 more. How many mangoes does he have?"
    assert any("pronoun" in r for r in check_story(wrong, ADD, WANJIRU))
    assert any("pronoun" in r for r in check_story(girl.replace("Wanjiru", "Otieno"), ADD, OTIENO))


# --- write_word_problem -----------------------------------------------------------


def _fake_replies(monkeypatch, *replies):
    """Make the model return `replies` in order. An exception in the list is raised."""
    calls = []
    queue = list(replies)

    async def fake_chat(system_prompt, user_message):
        calls.append(system_prompt)
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(ollama_client, "chat", fake_chat)
    monkeypatch.setattr(word_problems, "pick_cast", lambda rng=None: WANJIRU)
    return calls


GOOD = "Wanjiru has 5 mangoes and gets 3 more. How many mangoes does she have?"


def test_returns_a_story_that_passes(monkeypatch):
    calls = _fake_replies(monkeypatch, GOOD)
    assert asyncio.run(write_word_problem(ADD, grade=1)) == GOOD
    assert "5 + 3" in calls[0]


def test_tidies_labels_quotes_and_line_breaks(monkeypatch):
    _fake_replies(
        monkeypatch,
        'Word problem: "Wanjiru has 5 mangoes and gets 3 more.\nHow many mangoes does she have?"',
    )
    assert asyncio.run(write_word_problem(ADD, grade=1)) == GOOD


def test_tries_again_after_a_bad_story_or_a_timeout(monkeypatch):
    bad = "Wanjiru has 5 mangoes and gets 3 more, so 8. How many?"
    calls = _fake_replies(monkeypatch, bad, ollama_client.TutorTimeoutError("slow"), GOOD)
    assert asyncio.run(write_word_problem(ADD, grade=1)) == GOOD
    assert len(calls) == 3


def test_gives_up_after_too_many_bad_stories(monkeypatch):
    bad = "Wanjiru has 5 mangoes. She has 8 now?"
    calls = _fake_replies(monkeypatch, *[bad] * word_problems.MAX_TRIES)
    assert asyncio.run(write_word_problem(ADD, grade=1)) is None
    assert len(calls) == word_problems.MAX_TRIES


def test_model_not_running_is_not_hidden(monkeypatch):
    _fake_replies(monkeypatch, ollama_client.TutorUnavailableError("Cannot reach Ollama"))
    with pytest.raises(ollama_client.TutorUnavailableError):
        asyncio.run(write_word_problem(ADD, grade=1))


def test_refuses_problems_without_a_story_kind():
    with pytest.raises(ValueError):
        asyncio.run(write_word_problem(Problem("x", "count", "Count", (7,), 7), grade=1))
