"""Check a learner's answer and recognise common mistakes (misconceptions).

A wrong answer tells us *what* the child doesn't understand yet. Each rule below
recognises one common mistake from the answer alone and gives short, kind feedback
plus the hint-ladder step to show next. Everything is computed in code; the words
(feedback, teacher note, class activity) are in backend/misconceptions/*.yaml. See the
misconceptions section of docs/PEDAGOGY.md.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from services import packs
from services.messages import names
from services.misconceptions import MISCONCEPTIONS_DIR, MisconceptionError, Wording, load_wording
from services.problems import SHAPES, SIDES, Problem, generate_problem, has_generator, pattern_terms
from services.skill_map import Skill

HintStep = Literal["nudge", "picture", "worked-example"]


@dataclass(frozen=True)
class Misconception:
    id: str
    hint: HintStep  # which hint-ladder step to show next

    @property
    def feedback(self) -> str:  # said to the child: short, kind, never shaming
        return _wording()[self.id].feedback

    @property
    def teacher_note(self) -> str:  # what the mistake means and what helps, for the class view
        return _wording()[self.id].teacher_note

    @property
    def class_activity(self) -> str:  # something to do with the whole class
        return _wording()[self.id].class_activity


@dataclass(frozen=True)
class CheckResult:
    correct: bool
    misconception: Misconception | None = None  # None when correct, or wrong for an unknown reason


# A rule looks at the problem and the given answer, and says whether the mistake matches.
Rule = tuple[Misconception, Callable[[Problem, int], bool]]


def check_answer(problem: Problem, given: int) -> CheckResult:
    """Mark `given` and, if it's wrong, name the most likely mistake."""
    if given == problem.answer:
        return CheckResult(correct=True)
    for misconception, matches in RULES.get(problem.kind, []):
        if matches(problem, given):
            return CheckResult(correct=False, misconception=misconception)
    return CheckResult(correct=False)


def wrong_answers(problem: Problem) -> list[tuple[Misconception, list[int]]]:
    """Each mistake this problem can show, with the wrong answers that point to it.

    For a worksheet's answer key. Answers above 9999 aren't tried.
    """
    found: dict[Misconception, list[int]] = {}
    for given in range(len(problem.choices) or 10_000):
        m = check_answer(problem, given).misconception
        if m is not None:
            found.setdefault(m, []).append(given)
    return list(found.items())


# --- Helpers ----------------------------------------------------------------------


def _reversed_digits(n: int) -> int | None:
    """37 -> 73. None when reversing changes nothing useful (single digits, 40 -> 04)."""
    if n < 10 or n % 10 == 0:
        return None
    flipped = int(str(n)[::-1])
    return flipped if flipped != n else None


def _is_teen(n: int) -> bool:
    return 11 <= n <= 19


def _both_two_digit(p: Problem) -> bool:
    return all(10 <= n <= 99 for n in p.operands)


def _ones_sum(p: Problem) -> int:
    return sum(n % 10 for n in p.operands)


def _tens_sum(p: Problem) -> int:
    return sum(n // 10 for n in p.operands)


# --- Mistakes ---------------------------------------------------------------------

JOINED_DIGITS = Misconception("joined-digits", "picture")
FORGOT_TO_REGROUP = Misconception("forgot-to-regroup", "picture")
WROTE_ONES_SUM = Misconception("wrote-ones-sum", "picture")
ADDED_ALL_DIGITS = Misconception("added-all-digits", "picture")
REVERSED_DIGITS = Misconception("reversed-digits", "nudge")
COUNTED_START = Misconception("counted-start", "picture")
COUNTED_EXTRA = Misconception("counted-extra", "picture")
MISSING_ADDED_INSTEAD = Misconception("missing-added-instead", "picture")
MISSING_GAVE_TOTAL = Misconception("missing-gave-total", "picture")
MISSING_GAVE_PART = Misconception("missing-gave-part", "picture")
MISCOUNTED = Misconception("miscounted", "picture")
TEEN_REVERSED = Misconception("teen-reversed", "nudge")
WROTE_TEN_AND_ONES = Misconception("wrote-ten-and-ones", "picture")
WRONG_DIRECTION = Misconception("wrong-direction", "picture")
REPEATED_NUMBER = Misconception("repeated-number", "picture")
SWAPPED_TENS_ONES = Misconception("swapped-tens-ones", "picture")
HALF_OR_QUARTER = Misconception("half-or-quarter", "picture")
TOOK_AWAY_PARTS = Misconception("took-away-parts", "picture")
COUNTED_ALL_LINES = Misconception("counted-all-lines", "picture")
STRAIGHT_OR_CURVED = Misconception("straight-or-curved", "picture")
PATTERN_STEP_OF_ONE = Misconception("pattern-step-of-one", "picture")
PATTERN_WRONG_WAY = Misconception("pattern-wrong-way", "picture")
PATTERN_OTHER_STEP = Misconception("pattern-other-step", "picture")
PATTERN_REPEATED = Misconception("pattern-repeated", "picture")
UNEQUAL_PARTS = Misconception("unequal-parts", "picture")
COUNT_THE_PARTS = Misconception("count-the-parts", "picture")
EQUAL_CALLED_UNEQUAL = Misconception("equal-called-unequal", "picture")
MULTIPLIED_INSTEAD = Misconception("multiplied-instead", "picture")
SQUARE_OR_RECTANGLE = Misconception("square-or-rectangle", "picture")
PENTAGON_OR_HEXAGON = Misconception("pentagon-or-hexagon", "picture")
COUNTED_FIRST_TWICE = Misconception("counted-first-twice", "picture")
MISSED_A_SIDE = Misconception("missed-a-side", "picture")
CIRCLE_HAS_CORNERS = Misconception("circle-has-corners", "picture")
SHAPE_TURNED = Misconception("shape-turned", "picture")
SIDES_OFF_BY_ONE = Misconception("sides-off-by-one", "picture")

DAY_WRONG_DIRECTION = Misconception("day-wrong-direction", "picture")
DAY_REPEATED = Misconception("day-repeated", "picture")
DAY_SKIPPED = Misconception("day-skipped", "picture")

CLOCK_NEXT_HOUR = Misconception("clock-next-hour", "picture")

CLOCK_QUARTER_TO_PASSED_HOUR = Misconception("clock-quarter-to-passed-hour", "picture")

CLOCK_SWAPPED_HANDS = Misconception("clock-swapped-hands", "picture")
CLOCK_GAVE_MINUTES = Misconception("clock-gave-minutes", "picture")

DURATION_SUBTRACTED = Misconception("duration-subtracted", "picture")

DURATION_COUNTED_NUMBERS = Misconception("duration-counted-numbers", "picture")
DURATION_GAVE_END = Misconception("duration-gave-end", "nudge")

CHANGE_ADDED = Misconception("change-added", "nudge")

CHANGE_GAVE_PRICE = Misconception("change-gave-price", "nudge")

CHANGE_OFF_BY_TEN = Misconception("change-off-by-ten", "picture")

COUNTED_COINS = Misconception("counted-coins", "picture")

LEFT_OUT_COIN = Misconception("left-out-coin", "picture")
COUNTED_COIN_TWICE = Misconception("counted-coin-twice", "picture")

GAVE_WHOLE_NUMBER = Misconception("gave-whole-number", "picture")
ADDED_TENS_AND_ONES = Misconception("added-tens-and-ones", "picture")
SMALLER_FROM_LARGER = Misconception("smaller-from-larger", "picture")
FORGOT_TO_TAKE_TEN = Misconception("forgot-to-take-ten", "picture")
ADDED_INSTEAD = Misconception("added-instead", "picture")
COUNTED_BACK_START = Misconception("counted-back-start", "picture")
COUNTED_BACK_EXTRA = Misconception("counted-back-extra", "picture")
GAVE_AMOUNT_TAKEN = Misconception("gave-amount-taken", "picture")
TENS_OFF_BY_TEN = Misconception("tens-off-by-ten", "picture")


def _digits(n: int) -> tuple[int, int]:
    """Tens and ones."""
    return divmod(n, 10)


def _smaller_from_larger(p: Problem, g: int) -> bool:
    """52 − 17 = 45: in the ones, takes 2 from 7 instead of 7 from 2."""
    (ta, oa), (tb, ob) = _digits(p.operands[0]), _digits(p.operands[1])
    return p.operands[0] >= 10 and oa < ob and g == (ta - tb) * 10 + (ob - oa)


def _forgot_to_take_ten(p: Problem, g: int) -> bool:
    """53 − 17 = 46: does 13 − 7 in the ones, but keeps all 5 tens."""
    (ta, oa), (tb, ob) = _digits(p.operands[0]), _digits(p.operands[1])
    return p.operands[0] >= 20 and oa < ob and g == (ta - tb) * 10 + (10 + oa - ob)


_FOUR_SIDES = {"square", "rectangle"}
_SHAPE_MIX_UPS = {
    "square": "rectangle",
    "rectangle": "square",
    "pentagon": "hexagon",
    "hexagon": "pentagon",
}


def _chose_mix_up(p: Problem, g: int, shapes: set[str]) -> bool:
    """The shape (one of `shapes`) called by the name of its usual mix-up."""
    shape = SHAPES[p.operands[0]]  # English ids; the choices are in the learner's language
    if shape not in shapes or not 0 <= g < len(p.choices):
        return False
    return p.choices[g] == names("shapes")[SHAPES.index(_SHAPE_MIX_UPS[shape])]


def _chosen_shape(p: Problem, g: int) -> int | None:
    """Which shape (an index into SHAPES) the child tapped, or None."""
    if not 0 <= g < len(p.choices) or p.choices[g] not in names("shapes"):
        return None
    return names("shapes").index(p.choices[g])


def _sides_off_by_one(p: Problem, g: int) -> bool:
    """Tapped a shape with one straight side more or fewer (a triangle called a square)."""
    chosen, shape = _chosen_shape(p, g), p.operands[0]
    if chosen is None or 0 in (chosen, shape):  # a circle has no sides to miscount
        return False
    return abs(SIDES[chosen] - SIDES[shape]) == 1


def _before_blank(p: Problem) -> int:
    """The number just before the missing one in a pattern."""
    return pattern_terms(p)[p.operands[3] - 1]


_STEPS = (2, 3, 4, 5, 10, 50, 100)  # the steps the pattern skills count in


def _pattern_other_step(p: Problem, g: int) -> bool:
    """Counted on from the number before the gap in a different step (5s answered in 2s)."""
    start, step, down, _ = p.operands
    sign = -1 if down else 1
    return g in {_before_blank(p) + sign * s for s in _STEPS if s != step}


def _other_fraction(p: Problem) -> int | None:
    """A quarter given for a half, or a half for a quarter (when it's a whole number)."""
    total, parts = p.operands
    other = 4 if parts == 2 else 2
    return total // other if total % other == 0 else None


def _chose_day(p: Problem, g: int, step: int) -> bool:
    """The child tapped the day `step` days from the one in the question."""
    return 0 <= g < len(p.choices) and p.choices[g] == names("days")[(p.operands[0] + step) % 7]


def _off_by_a_ten(p: Problem, g: int) -> bool:
    """30 + 40 answered 60 or 80: a ten too few or too many when counting in tens.

    Only for sums of whole tens; in 23 + 14, an answer of 47 is a slip, not counting in tens.
    """
    return all(n % 10 == 0 for n in p.operands) and abs(g - p.answer) == 10


def _counting_sized(p: Problem) -> bool:
    """Small enough that the child is likely counting on (single-digit numbers).

    For bigger sums like 58 + 18, an answer one off is a slip, not a counting-on mistake.
    """
    if p.kind == "missing-addend":
        return p.operands[0] < 10
    return all(n < 10 for n in p.operands)


def _off_by_one_under(p: Problem, g: int) -> bool:
    return _counting_sized(p) and g == p.answer - 1


def _off_by_one_over(p: Problem, g: int) -> bool:
    return _counting_sized(p) and g == p.answer + 1


RULES: dict[str, list[Rule]] = {
    "add": [
        (JOINED_DIGITS, lambda p, g: g == int("".join(str(n) for n in p.operands))),
        (
            WROTE_ONES_SUM,
            lambda p, g: (
                _both_two_digit(p)
                and _ones_sum(p) >= 10
                and g == int(f"{_tens_sum(p)}{_ones_sum(p)}")
            ),
        ),
        (
            FORGOT_TO_REGROUP,
            lambda p, g: (
                _both_two_digit(p)
                and _ones_sum(p) >= 10
                and g == _tens_sum(p) * 10 + _ones_sum(p) % 10
            ),
        ),
        (
            ADDED_ALL_DIGITS,
            lambda p, g: _both_two_digit(p) and g == _tens_sum(p) + _ones_sum(p),
        ),
        (REVERSED_DIGITS, lambda p, g: g == _reversed_digits(p.answer)),
        (COUNTED_START, _off_by_one_under),
        (COUNTED_EXTRA, _off_by_one_over),
        (TENS_OFF_BY_TEN, _off_by_a_ten),
    ],
    "subtract": [
        (SMALLER_FROM_LARGER, _smaller_from_larger),
        (FORGOT_TO_TAKE_TEN, _forgot_to_take_ten),
        (ADDED_INSTEAD, lambda p, g: g == sum(p.operands)),
        (REVERSED_DIGITS, lambda p, g: g == _reversed_digits(p.answer)),
        (COUNTED_BACK_START, lambda p, g: p.operands[0] <= 10 and g == p.answer + 1),
        (COUNTED_BACK_EXTRA, lambda p, g: p.operands[0] <= 10 and g == p.answer - 1),
        (GAVE_AMOUNT_TAKEN, lambda p, g: g == p.operands[1]),
        (TENS_OFF_BY_TEN, _off_by_a_ten),
    ],
    "missing-addend": [
        (MISSING_ADDED_INSTEAD, lambda p, g: g == sum(p.operands)),
        (MISSING_GAVE_TOTAL, lambda p, g: g == p.operands[1]),
        (MISSING_GAVE_PART, lambda p, g: g == p.operands[0]),
        (COUNTED_START, _off_by_one_under),
        (COUNTED_EXTRA, _off_by_one_over),
    ],
    "count": [
        (TEEN_REVERSED, lambda p, g: _is_teen(p.answer) and g == _reversed_digits(p.answer)),
        # 17 written as 107: "ten" then "seven", as in Kiswahili "kumi na saba".
        (WROTE_TEN_AND_ONES, lambda p, g: _is_teen(p.answer) and g == 100 + p.answer % 10),
        (MISCOUNTED, lambda p, g: abs(g - p.answer) == 1),
    ],
    "number-after": [
        (WRONG_DIRECTION, lambda p, g: g == p.operands[0] - 1),
        (REPEATED_NUMBER, lambda p, g: g == p.operands[0]),
        (REVERSED_DIGITS, lambda p, g: g == _reversed_digits(p.answer)),
    ],
    "number-before": [
        (WRONG_DIRECTION, lambda p, g: g == p.operands[0] + 1),
        (REPEATED_NUMBER, lambda p, g: g == p.operands[0]),
        (REVERSED_DIGITS, lambda p, g: g == _reversed_digits(p.answer)),
    ],
    "count-tens": [
        (SWAPPED_TENS_ONES, lambda p, g: g == p.operands[0] % 10),
        (GAVE_WHOLE_NUMBER, lambda p, g: g == p.operands[0]),
    ],
    "count-ones": [
        (SWAPPED_TENS_ONES, lambda p, g: g == p.operands[0] // 10),
        (GAVE_WHOLE_NUMBER, lambda p, g: g == p.operands[0]),
    ],
    "name-shape": [
        (SQUARE_OR_RECTANGLE, lambda p, g: _chose_mix_up(p, g, _FOUR_SIDES)),
        # Turned, any other wrong name: children who know only the "standing up" picture.
        (SHAPE_TURNED, lambda p, g: p.operands[1] != 0 and 0 <= g < len(p.choices)),
        (SIDES_OFF_BY_ONE, _sides_off_by_one),
    ],
    "count-sides": [
        (CIRCLE_HAS_CORNERS, lambda p, g: p.answer == 0 and g > 0),
        (COUNTED_FIRST_TWICE, lambda p, g: p.answer > 0 and g == p.answer + 1),
        (MISSED_A_SIDE, lambda p, g: p.answer > 0 and g == p.answer - 1),
    ],
    "shape-riddle": [
        (SQUARE_OR_RECTANGLE, lambda p, g: _chose_mix_up(p, g, _FOUR_SIDES)),
        (PENTAGON_OR_HEXAGON, lambda p, g: _chose_mix_up(p, g, {"pentagon", "hexagon"})),
        (SIDES_OFF_BY_ONE, _sides_off_by_one),
    ],
    "day-after": [
        (DAY_WRONG_DIRECTION, lambda p, g: _chose_day(p, g, -1)),
        (DAY_REPEATED, lambda p, g: _chose_day(p, g, 0)),
        (DAY_SKIPPED, lambda p, g: _chose_day(p, g, +2)),
    ],
    "day-before": [
        (DAY_WRONG_DIRECTION, lambda p, g: _chose_day(p, g, +1)),
        (DAY_REPEATED, lambda p, g: _chose_day(p, g, 0)),
        (DAY_SKIPPED, lambda p, g: _chose_day(p, g, -2)),
    ],
    "count-lines": [
        (COUNTED_ALL_LINES, lambda p, g: g == p.operands[1]),
        (STRAIGHT_OR_CURVED, lambda p, g: g == p.operands[1] - p.answer),
        (MISCOUNTED, lambda p, g: abs(g - p.answer) == 1),
    ],
    "pattern": [
        (
            PATTERN_WRONG_WAY,
            lambda p, g: p.operands[2] == 1 and g == _before_blank(p) + p.operands[1],
        ),
        (PATTERN_STEP_OF_ONE, lambda p, g: p.operands[1] > 1 and abs(g - _before_blank(p)) == 1),
        (PATTERN_REPEATED, lambda p, g: g == _before_blank(p)),
        (PATTERN_OTHER_STEP, _pattern_other_step),
    ],
    "name-parts": [
        (UNEQUAL_PARTS, lambda p, g: p.operands[2] == 0 and g in (0, 1)),
        (COUNT_THE_PARTS, lambda p, g: p.operands[2] == 1 and g in (0, 1)),
        (EQUAL_CALLED_UNEQUAL, lambda p, g: p.operands[2] == 1 and g == 2),
    ],
    "fraction-of": [
        (HALF_OR_QUARTER, lambda p, g: _other_fraction(p) == g),
        (TOOK_AWAY_PARTS, lambda p, g: g == p.operands[0] - p.operands[1]),
        (MULTIPLIED_INSTEAD, lambda p, g: g == p.operands[0] * p.operands[1]),
    ],
    "read-clock": [
        (CLOCK_NEXT_HOUR, lambda p, g: p.operands[1] in (15, 30) and g == p.answer % 12 + 1),
        (CLOCK_QUARTER_TO_PASSED_HOUR, lambda p, g: p.operands[1] == 45 and g == p.operands[0]),
        (CLOCK_SWAPPED_HANDS, lambda p, g: g == (p.operands[1] // 5 or 12)),
        (CLOCK_GAVE_MINUTES, lambda p, g: p.operands[1] > 0 and g == p.operands[1]),
    ],
    "duration-hours": [
        (
            DURATION_SUBTRACTED,
            lambda p, g: p.operands[1] < p.operands[0] and g == p.operands[0] - p.operands[1],
        ),
        (DURATION_COUNTED_NUMBERS, lambda p, g: g == p.answer + 1),
        (DURATION_GAVE_END, lambda p, g: g == p.operands[1]),
    ],
    "change": [
        (CHANGE_ADDED, lambda p, g: g == sum(p.operands)),
        (CHANGE_GAVE_PRICE, lambda p, g: g == p.operands[0]),
        (CHANGE_OFF_BY_TEN, lambda p, g: p.operands[1] >= 50 and abs(g - p.answer) == 10),
    ],
    "count-money": [
        (COUNTED_COINS, lambda p, g: g == len(p.operands)),
        (LEFT_OUT_COIN, lambda p, g: g in {p.answer - coin for coin in p.operands}),
        (COUNTED_COIN_TWICE, lambda p, g: g in {p.answer + coin for coin in p.operands}),
    ],
    "compose-number": [
        (ADDED_TENS_AND_ONES, lambda p, g: g == sum(p.operands)),
        (REVERSED_DIGITS, lambda p, g: g == _reversed_digits(p.answer)),
    ],
}


# Every mistake by id, for looking up stored answers (the class view).
MISCONCEPTIONS: dict[str, Misconception] = {m.id: m for rules in RULES.values() for m, _ in rules}
load_wording(MISCONCEPTIONS)  # fails at start-up if a rule and the bundled files disagree


def _wording() -> dict[str, Wording]:
    """From the active content pack (checked when imported), or the bundled files."""
    return _load_wording(packs.content_dir("misconceptions") or MISCONCEPTIONS_DIR)


@lru_cache(maxsize=4)
def _load_wording(folder: Path) -> dict[str, Wording]:
    try:
        return load_wording(MISCONCEPTIONS, folder)  # cached per folder, like the skills
    except MisconceptionError:  # a pack older than a rule this app added
        return load_wording(MISCONCEPTIONS)


def possible_mistakes(skill: Skill) -> tuple[Misconception, ...]:
    """Each mistake a skill's own problems can show, in rule order.

    Rules are filed by problem kind, so "add" rules include regrouping, which can't happen
    in Add within 10: a rule counts only if some wrong answer to a sample problem matches.
    """
    if not has_generator(skill.id):
        return ()
    # shortcut: 30 sample problems and answers below 10000; widen if a rare mistake is missed.
    rng = random.Random(0)
    found: dict[str, Misconception] = {}
    for p in (generate_problem(skill, rng) for _ in range(30)):
        for m, matches in RULES.get(p.kind, []):
            if m.id not in found and any(g != p.answer and matches(p, g) for g in range(10000)):
                found[m.id] = m
    return tuple(found.values())
