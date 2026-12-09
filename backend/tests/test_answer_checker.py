"""Tests for the answer checker and its misconception rules."""

import random
import re

import pytest

from services.answer_checker import MISCONCEPTIONS, RULES, check_answer, wrong_answers
from services.problems import Problem, generate_problem
from services.skill_map import load_skill_map

SKILL_MAP = load_skill_map()


def _p(kind: str, operands: tuple[int, ...], answer: int) -> Problem:
    return Problem("test-skill", kind, "?", operands, answer)


PARTS = ("halves", "quarters", "not equal parts")


def _mistake(problem: Problem, given: int) -> str | None:
    result = check_answer(problem, given)
    assert not result.correct
    return result.misconception.id if result.misconception else None


# --- Each mistake is recognised from a real example -----------------------------


EXAMPLES = [
    # Addition
    (_p("add", (7, 5), 12), 75, "joined-digits"),
    (_p("add", (27, 15), 42), 32, "forgot-to-regroup"),
    (_p("add", (27, 15), 42), 312, "wrote-ones-sum"),
    (_p("add", (23, 14), 37), 10, "added-all-digits"),
    (_p("add", (23, 14), 37), 73, "reversed-digits"),
    (_p("add", (6, 3), 9), 8, "counted-start"),
    (_p("add", (6, 3), 9), 10, "counted-extra"),
    (_p("add", (30, 40), 70), 7, "added-all-digits"),  # tens treated as ones
    # Subtraction
    (_p("subtract", (52, 17), 35), 45, "smaller-from-larger"),
    (_p("subtract", (13, 5), 8), 12, "smaller-from-larger"),
    (_p("subtract", (53, 17), 36), 46, "forgot-to-take-ten"),
    (_p("subtract", (9, 4), 5), 13, "added-instead"),
    (_p("subtract", (58, 23), 35), 53, "reversed-digits"),
    (_p("subtract", (7, 3), 4), 5, "counted-back-start"),
    (_p("subtract", (7, 3), 4), 3, "counted-back-extra"),
    (_p("subtract", (8, 3), 5), 3, "gave-amount-taken"),
    (_p("subtract", (70, 30), 40), 100, "added-instead"),
    (_p("subtract", (70, 30), 40), 50, "tens-off-by-ten"),
    (_p("add", (30, 40), 70), 60, "tens-off-by-ten"),
    (_p("add", (30, 40), 70), 80, "tens-off-by-ten"),
    # Make 10 (missing addend)
    (_p("missing-addend", (4, 10), 6), 14, "missing-added-instead"),
    (_p("missing-addend", (4, 10), 6), 10, "missing-gave-total"),
    (_p("missing-addend", (4, 10), 6), 4, "missing-gave-part"),
    (_p("missing-addend", (4, 10), 6), 5, "counted-start"),
    # Counting
    (_p("count", (7,), 7), 8, "miscounted"),
    (_p("count", (7,), 7), 6, "miscounted"),
    (_p("count", (17,), 17), 71, "teen-reversed"),
    (_p("count", (13,), 13), 31, "teen-reversed"),
    (_p("count", (17,), 17), 107, "wrote-ten-and-ones"),
    (_p("count", (11,), 11), 101, "wrote-ten-and-ones"),
    (_p("number-after", (39,), 40), 38, "wrong-direction"),
    (_p("number-after", (39,), 40), 39, "repeated-number"),
    (_p("number-before", (24,), 23), 25, "wrong-direction"),
    (_p("number-before", (24,), 23), 32, "reversed-digits"),
    # Place value
    (_p("count-tens", (47,), 4), 7, "swapped-tens-ones"),
    (_p("count-tens", (47,), 4), 47, "gave-whole-number"),
    (_p("count-ones", (47,), 7), 4, "swapped-tens-ones"),
    (_p("compose-number", (3, 4), 34), 7, "added-tens-and-ones"),
    (_p("compose-number", (3, 4), 34), 43, "reversed-digits"),
    # Money
    (_p("count-money", (10, 5, 1), 16), 3, "counted-coins"),
    (_p("count-money", (10, 5, 1), 16), 6, "left-out-coin"),
    (_p("count-money", (10, 5, 1), 16), 15, "left-out-coin"),
    (_p("count-money", (10, 5, 1), 16), 26, "counted-coin-twice"),
    (_p("count-money", (50, 20, 1), 71), 91, "counted-coin-twice"),
    (
        Problem("t", "name-shape", "?", (2, 3), 1, ("rectangle", "square", "circle")),
        0,
        "square-or-rectangle",
    ),
    (Problem("t", "count-sides", "?", (4, 0, 1), 5), 6, "counted-first-twice"),
    (Problem("t", "count-sides", "?", (4, 0, 1), 5), 4, "missed-a-side"),
    (Problem("t", "count-sides", "?", (0, 0, 0), 0), 1, "circle-has-corners"),
    (
        Problem("t", "name-shape", "?", (1, 7), 0, ("triangle", "circle", "square")),
        1,
        "shape-turned",
    ),
    (
        Problem("t", "name-shape", "?", (1, 0), 0, ("triangle", "circle", "square")),
        2,
        "sides-off-by-one",
    ),
    (
        Problem("t", "shape-riddle", "?", (1,), 0, ("triangle", "hexagon", "rectangle")),
        2,
        "sides-off-by-one",
    ),
    (Problem("t", "count-lines", "?", (0b00101, 5, 1), 2), 1, "miscounted"),
    (Problem("t", "fraction-of", "?", (8, 4), 2), 4, "half-or-quarter"),
    (Problem("t", "name-parts", "?", (0, 2, 0), 2, PARTS), 0, "unequal-parts"),
    (Problem("t", "count-lines", "?", (0b00101, 5, 1), 2), 5, "counted-all-lines"),
    (Problem("t", "count-lines", "?", (0b00101, 5, 1), 2), 3, "straight-or-curved"),
    (Problem("t", "pattern", "?", (2, 2, 0, 4), 10), 9, "pattern-step-of-one"),
    (Problem("t", "pattern", "?", (700, 100, 1, 4), 300), 500, "pattern-wrong-way"),
    (Problem("t", "pattern", "?", (5, 5, 0, 4), 25), 22, "pattern-other-step"),
    (Problem("t", "pattern", "?", (500, 100, 1, 4), 100), 150, "pattern-other-step"),
    (Problem("t", "pattern", "?", (2, 2, 0, 4), 10), 8, "pattern-repeated"),
    (Problem("t", "name-parts", "?", (2, 4, 1), 1, PARTS), 0, "count-the-parts"),
    (Problem("t", "fraction-of", "?", (12, 2), 6), 3, "half-or-quarter"),
    (Problem("t", "fraction-of", "?", (10, 2), 5), 8, "took-away-parts"),
    (Problem("t", "fraction-of", "?", (6, 2), 3), 12, "multiplied-instead"),
    (Problem("t", "fraction-of", "?", (8, 4), 2), 32, "multiplied-instead"),
    (Problem("t", "name-parts", "?", (2, 2, 1), 0, PARTS), 2, "equal-called-unequal"),
    (
        Problem("t", "shape-riddle", "?", (5,), 2, ("square", "pentagon", "hexagon")),
        1,
        "pentagon-or-hexagon",
    ),
    (
        Problem("t", "shape-riddle", "?", (3,), 0, ("rectangle", "square", "circle")),
        1,
        "square-or-rectangle",
    ),
    (
        Problem("t", "day-after", "?", (1,), 2, ("Monday", "Friday", "Wednesday")),
        0,
        "day-wrong-direction",
    ),
    (
        Problem("t", "day-before", "?", (6,), 0, ("Saturday", "Monday", "Thursday")),
        1,
        "day-wrong-direction",
    ),
    (_p("read-clock", (3, 30), 3), 4, "clock-next-hour"),
    (_p("read-clock", (12, 30), 12), 1, "clock-next-hour"),
    (_p("read-clock", (7, 0), 7), 12, "clock-swapped-hands"),
    (_p("read-clock", (4, 30), 4), 6, "clock-swapped-hands"),
    (_p("read-clock", (2, 15), 2), 3, "clock-next-hour"),
    (_p("read-clock", (3, 45), 4), 3, "clock-quarter-to-passed-hour"),
    (_p("read-clock", (3, 45), 4), 9, "clock-swapped-hands"),
    (_p("read-clock", (6, 15), 6), 3, "clock-swapped-hands"),
    (_p("duration-hours", (8, 1), 5), 7, "duration-subtracted"),
    (_p("duration-hours", (8, 11), 3), 4, "duration-counted-numbers"),
    (_p("duration-hours", (8, 11), 3), 11, "duration-gave-end"),
    (_p("read-clock", (3, 30), 3), 30, "clock-gave-minutes"),
    (_p("read-clock", (2, 15), 2), 15, "clock-gave-minutes"),
    (
        Problem("t", "day-after", "?", (1,), 0, ("Wednesday", "Monday", "Tuesday")),
        2,
        "day-repeated",
    ),
    (
        Problem("t", "day-after", "?", (1,), 0, ("Wednesday", "Monday", "Thursday")),
        2,
        "day-skipped",
    ),
    (
        Problem("t", "day-before", "?", (1,), 0, ("Monday", "Wednesday", "Sunday")),
        2,
        "day-skipped",
    ),
    (_p("change", (15, 20), 5), 35, "change-added"),
    (_p("change", (37, 100), 63), 37, "change-gave-price"),
    (_p("change", (37, 100), 63), 73, "change-off-by-ten"),
    (_p("change", (37, 100), 63), 53, "change-off-by-ten"),
]


@pytest.mark.parametrize(("problem", "given", "expected"), EXAMPLES)
def test_recognises_mistake(problem, given, expected):
    assert _mistake(problem, given) == expected


def test_every_rule_has_an_example():
    assert {expected for _, _, expected in EXAMPLES} == MISCONCEPTIONS.keys()


# --- Wrong for an unknown reason ------------------------------------------------


@pytest.mark.parametrize(
    ("problem", "given"),
    [
        (_p("add", (7, 5), 12), 40),
        (_p("add", (58, 18), 76), 75),  # a slip in a big sum, not counting on
        (_p("add", (40, 10), 50), 51),
        (_p("missing-addend", (4, 10), 6), 9),
        (_p("subtract", (58, 23), 35), 34),  # a slip in a big number, not counting back
        (_p("subtract", (54, 14), 40), 4),
        (_p("add", (23, 14), 37), 47),  # a slip in the tens, not counting in tens
        (_p("count", (20,), 20), 2),  # 20 isn't a teen: 02 is not a reversal
        (_p("count", (7,), 7), 107),  # 7 isn't a teen
    ],
)
def test_unknown_mistakes_have_no_misconception(problem, given):
    assert _mistake(problem, given) is None


def test_reversed_digits_ignores_single_digits_and_round_tens():
    assert _mistake(_p("add", (2, 3), 5), 50) is None  # 5 can't be reversed
    assert _mistake(_p("number-after", (39,), 40), 4) is None  # 40 -> 04 is not a reversal


def test_unknown_kind_is_still_marked():
    assert check_answer(_p("not-a-kind", (1,), 1), 1).correct
    assert check_answer(_p("not-a-kind", (1,), 1), 2).misconception is None


# --- Safety properties over every generated problem -----------------------------


@pytest.mark.parametrize("skill", list(SKILL_MAP), ids=lambda s: s.id)
def test_correct_answers_are_always_correct(skill):
    rng = random.Random(3)
    for _ in range(1000):
        problem = generate_problem(skill, rng)
        result = check_answer(problem, problem.answer)
        assert result.correct and result.misconception is None


@pytest.mark.parametrize("skill", list(SKILL_MAP), ids=lambda s: s.id)
def test_wrong_answers_are_always_wrong(skill):
    rng = random.Random(4)
    for _ in range(100):
        problem = generate_problem(skill, rng)
        for given in range(0, 120):
            if given != problem.answer:
                assert not check_answer(problem, given).correct


def test_every_problem_kind_has_rules():
    rng = random.Random(5)
    kinds = {generate_problem(s, rng).kind for s in SKILL_MAP for _ in range(50)}
    assert kinds <= RULES.keys(), f"no rules for: {kinds - RULES.keys()}"


# --- Feedback quality -----------------------------------------------------------

ALL_MISCONCEPTIONS = {m.id: m for rules in RULES.values() for m, _ in rules}


@pytest.mark.parametrize("m", ALL_MISCONCEPTIONS.values(), ids=lambda m: m.id)
def test_feedback_is_short_and_kind(m):
    words = m.feedback.split()
    assert len(words) <= 20, "a 6-9 year old should hear one or two short sentences"
    for harsh in ("wrong", "no!", "bad", "silly", "careless"):
        assert harsh not in m.feedback.lower()


@pytest.mark.parametrize("m", ALL_MISCONCEPTIONS.values(), ids=lambda m: m.id)
def test_teacher_note_shows_the_mistake_and_what_helps(m):
    """The class view shows this note: an example in brackets, then what to do about it."""
    # A number for sums, a day for days of the week, and so on.
    example = re.search(r"\(([^)]*)\)", m.teacher_note)
    assert example and re.search(r"\d|day", example[1]), "give an example, like (7 + 5 = 75)"
    after_example = m.teacher_note.rsplit(")", 1)[1]
    assert re.search(r"[A-Z][^.]*\.$", after_example), "end with a sentence saying what helps"


def test_wrong_answers_name_the_mistake_behind_each_answer():
    found = {m.id: answers for m, answers in wrong_answers(_p("add", (7, 5), 12))}
    assert found["joined-digits"] == [75]
    assert found["reversed-digits"] == [21]
    assert all(12 not in answers for answers in found.values())
