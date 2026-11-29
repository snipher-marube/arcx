"""Explain it another way: the same problem taught a second way, written in code."""

import random
import re

import pytest
from fastapi.testclient import TestClient

from main import app
from services.explanations import can_explain, explanation
from services.hints import hint_ladder
from services.problem_store import ProblemStore
from services.problems import Problem, generate_problem, has_generator
from services.skill_map import load_skill_map

SKILL_MAP = load_skill_map()
NUMBER = re.compile(r"\d+")


def _explainable_problems(per_skill=300):
    rng = random.Random(7)
    for skill in SKILL_MAP:
        if not has_generator(skill.id):
            continue
        for _ in range(per_skill):
            problem = generate_problem(skill, rng)
            if can_explain(problem):
                yield skill, problem


def test_never_shows_a_worked_out_number():
    """Only the problem's own numbers and their tens and ones: never a result, so never
    the answer (unless it happens to be one of those, like 10 − 5)."""
    checked = 0
    for _, p in _explainable_problems():
        text = explanation(p)
        own = set()
        for n in p.operands:
            own |= {n, n // 10, n % 10}
        shown = {int(n) for n in NUMBER.findall(text)}
        assert shown <= own, (p, text)
        if p.answer not in own:
            assert p.answer not in shown, (p, text)
        checked += 1
    assert checked > 2000


def test_is_different_from_the_first_hint():
    for skill, p in _explainable_problems(per_skill=50):
        nudge = hint_ladder(p, skill, random.Random(1))[0].text
        assert explanation(p).removeprefix("Here's another way. ") != nudge


@pytest.mark.parametrize(
    ("problem", "text"),
    [
        (
            Problem("a", "add", "6 + 3 = ?", (6, 3), 9),
            "Put 6 things in one group and 3 things in another group. "
            "Push them together and count them all, one by one.",
        ),
        (
            Problem("a", "add", "9 + 3 = ?", (9, 3), 12),
            "Start at 9. Count on 3 more, one jump at a time.",
        ),
        (
            Problem("a", "add", "30 + 50 = ?", (30, 50), 80),
            "Start at 30. Jump on in tens, 5 times: one jump for each ten in 50.",
        ),
        (
            Problem("a", "add", "16 + 27 = ?", (16, 27), 43),
            "Jump in two steps. Start at 16 and jump on 2 tens. "
            "Then count on 7 more, one at a time.",
        ),
        (
            Problem("s", "subtract", "7 − 4 = ?", (7, 4), 3),
            "Put out 7 things. Take 4 of them away, one at a time. Count the ones that are left.",
        ),
        (
            Problem("s", "subtract", "13 − 9 = ?", (13, 9), 4),
            "Start at 9. Count up to 13. How many jumps did you make?",
        ),
        (
            Problem("s", "subtract", "52 − 17 = ?", (52, 17), 35),
            "Jump back in two steps. Start at 52 and jump back 1 ten. "
            "Then count back 7 more, one at a time.",
        ),
    ],
)
def test_examples(problem, text):
    assert explanation(problem) == "Here's another way. " + text


def test_no_ones_to_count_means_just_the_tens():
    text = explanation(Problem("s", "subtract", "52 − 20 = ?", (52, 20), 32))
    assert text == "Here's another way. Start at 52 and jump back 2 tens, one ten at a time."


def test_a_story_is_first_turned_into_its_sum():
    story = Problem("a", "add", "Amina has 6 eggs and gets 3 more. How many?", (6, 3), 9)
    assert explanation(story).startswith("The story is the sum 6 + 3. Here's another way. ")


def test_only_adding_and_take_away_sums_can_be_explained():
    assert explanation(Problem("make-10", "missing-addend", "4 + ? = 10", (4, 10), 6)) is None
    assert explanation(Problem("count-to-20", "count", "Count", (7,), 7)) is None


# --- The endpoint -----------------------------------------------------------------

client = TestClient(app)


def test_endpoint_explains_the_stored_problem(db):
    problem_id = ProblemStore(db).add(Problem("a", "add", "9 + 3 = ?", (9, 3), 12)).id
    res = client.post(f"/api/lesson/problems/{problem_id}/explain")
    assert res.json() == {
        "text": "Here's another way. Start at 9. Count on 3 more, one jump at a time."
    }


def test_endpoint_returns_null_for_problems_it_cannot_explain(db):
    problem_id = ProblemStore(db).add(Problem("count-to-20", "count", "Count", (7,), 7)).id
    assert client.post(f"/api/lesson/problems/{problem_id}/explain").json() == {"text": None}


def test_endpoint_404_for_unknown_problem():
    assert client.post("/api/lesson/problems/nope/explain").status_code == 404


def test_new_problems_say_whether_they_can_be_explained(db):
    res = client.post("/api/lesson/problems", json={"skill_id": "add-within-10"})
    assert res.json()["can_explain"] is True
    res = client.post("/api/lesson/problems", json={"skill_id": "count-to-20"})
    assert res.json()["can_explain"] is False
