"""Feedback lines: the model writes them, code checks them, lessons use them."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from main import app
from services import ollama_client
from services.feedback_lines import (
    FOCUSES,
    SITUATIONS,
    build_prompt,
    check_line,
    same_line_key,
    write_feedback_line,
)
from services.feedback_store import FeedbackStore
from services.problem_store import ProblemStore
from services.problems import Problem

# --- check_line ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("situation", "line"),
    [
        ("first-try", "Well done! You worked it out."),
        ("first-try", "You thought carefully and found it."),
        ("after-trying", "You tried hard and figured it out. Great job!"),
        ("not-yet", "Keep trying! You're doing great."),
        ("not-yet", "Let's look at a hint together."),
        ("not-yet", "Good try, you're on the right track!"),
        ("first-try", "You worked hard on that one!"),
    ],
)
def test_good_lines_pass(situation, line):
    assert check_line(line, situation) == []


@pytest.mark.parametrize(
    ("situation", "line", "reason"),
    [
        ("first-try", "", "empty"),
        ("first-try", "You're so smart!", "ability"),
        ("first-try", "Good job! You figured it out quickly.", "speed"),
        ("after-trying", "What a clever child you are.", "ability"),
        ("first-try", "You got 8 right!", "number"),
        ("first-try", "You got five right!", "number"),
        ("first-try", "Can you do another one?", "question"),
        ("not-yet", "That was wrong, try again.", "shame"),
        ("not-yet", "This one is easy, look again.", "shame"),
        ("not-yet", "Good job, try again!", "Praises an answer"),
        # Real qwen2.5:1.5b lines for a wrong answer:
        ("not-yet", "You're right! Let's look at the hint together.", "Praises an answer"),
        ("not-yet", "Try again. We can do better next time.", "shame"),
        ("not-yet", "Yes! Let's look again.", "Praises an answer"),
        ("first-try", "Good job! Let's try again.", "isn't right"),
        ("first-try", "Not quite, but well done.", "isn't right"),
        # Real qwen2.5:1.5b lines for a right answer that sound like it isn't right yet:
        ("after-trying", "Keep trying and you'll get it. Good job!", "isn't right"),
        ("after-trying", "Keep trying and you will figure it out.", "isn't right"),
        ("first-try", "Well done! What is your name", "personal"),
        ("first-try", "Well done! " * 10, "Longer"),
    ],
)
def test_bad_lines_are_rejected(situation, line, reason):
    reasons = check_line(line, situation)
    assert any(reason in r for r in reasons), reasons


def test_fixed_fallback_lines_pass_their_own_checks():
    for situation, (_, fallback) in SITUATIONS.items():
        assert check_line(fallback, situation) == []


def test_same_line_key_ignores_case_and_punctuation():
    assert same_line_key("Good job! You figured it out.") == same_line_key(
        "good job, you figured it out!"
    )
    assert same_line_key("You did it.") != same_line_key("You did it again.")


def test_prompt_lists_lines_to_avoid():
    prompt = build_prompt("first-try", ["You did it!", "Great thinking!"], "counting carefully")
    assert "right on the first try" in prompt and "counting carefully" in prompt
    assert "You did it! / Great thinking!" in prompt
    assert "{" not in prompt
    assert "(none yet)" in build_prompt("not-yet", [], "a hint can help")


def test_every_situation_has_focuses():
    assert set(FOCUSES) == set(SITUATIONS)
    assert all(len(f) >= 5 for f in FOCUSES.values())


# --- write_feedback_line -----------------------------------------------------------


def _fake_reply(monkeypatch, reply):
    async def fake_chat(system_prompt, user_message):
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(ollama_client, "chat", fake_chat)


def test_returns_a_tidied_line_that_passes(monkeypatch):
    _fake_reply(monkeypatch, '"You worked hard on that one!"\n')
    assert asyncio.run(write_feedback_line("first-try", [])) == "You worked hard on that one!"


def test_returns_none_for_a_line_that_fails(monkeypatch):
    _fake_reply(monkeypatch, "You're so smart!")
    assert asyncio.run(write_feedback_line("first-try", [])) is None


def test_returns_none_on_timeout(monkeypatch):
    _fake_reply(monkeypatch, ollama_client.TutorTimeoutError("slow"))
    assert asyncio.run(write_feedback_line("first-try", [])) is None


def test_model_not_running_is_not_hidden(monkeypatch):
    _fake_reply(monkeypatch, ollama_client.TutorUnavailableError("Cannot reach Ollama"))
    with pytest.raises(ollama_client.TutorUnavailableError):
        asyncio.run(write_feedback_line("first-try", []))


# --- FeedbackStore -----------------------------------------------------------------


def test_store_falls_back_to_the_fixed_line(db):
    assert FeedbackStore(db).take("first-try") == "Well done! You worked it out."


def test_store_skips_repeats(db):
    store = FeedbackStore(db)
    assert store.add("first-try", "You did it!", "m") is True
    assert store.add("first-try", "you did it.", "m") is False
    assert store.add("after-trying", "You did it!", "m") is True  # another situation is fine
    assert store.counts() == {"first-try": 1, "after-trying": 1}


def test_store_deletes_lines_that_fail_newer_checks(db):
    store = FeedbackStore(db)
    # Saved before the "not yet" check caught it; must never reach a child.
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO feedback_lines (situation, line, model, created_at)
               VALUES ('not-yet', 'You''re right! Look at the hint.', 'm', 'x')"""
        )
    assert store.take("not-yet") == "Not quite yet. Let's look at a hint together."
    assert store.counts() == {}


def test_store_uses_every_line_before_repeating(db):
    store = FeedbackStore(db)
    lines = {f"Great work number {c}!" for c in "abcd"}
    for line in lines:
        store.add("first-try", line, "m")
    assert {store.take("first-try") for _ in lines} == lines
    assert set(store.sample("first-try")) == lines


# --- Lessons use the lines ---------------------------------------------------------

client = TestClient(app)
SEVEN_PLUS_FIVE = Problem("add-within-20", "add", "7 + 5 = ?", (7, 5), 12)


def _answer(db, *answers):
    problem_id = ProblemStore(db).add(SEVEN_PLUS_FIVE).id
    return [
        client.post(f"/api/lesson/problems/{problem_id}/answer", json={"answer": a}).json()
        for a in answers
    ]


def test_lessons_use_saved_lines_for_each_situation(db):
    store = FeedbackStore(db)
    store.add("first-try", "You thought it through!", "m")
    store.add("after-trying", "You kept going and found it!", "m")
    store.add("not-yet", "Let's look at it together.", "m")
    assert _answer(db, 12)[0]["feedback"] == "You thought it through!"
    wrong, right = _answer(db, 1, 12)
    assert wrong["feedback"] == "Let's look at it together."
    assert right["feedback"] == "You kept going and found it!"


def test_a_recognised_mistake_keeps_its_own_feedback(db):
    FeedbackStore(db).add("not-yet", "Let's look at it together.", "m")
    (wrong,) = _answer(db, 75)  # 7 and 5 side by side
    assert wrong["misconception"] is not None
    assert wrong["feedback"] != "Let's look at it together."
