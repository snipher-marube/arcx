"""Check a learner's answer and recognise common mistakes (misconceptions).

A wrong answer tells us *what* the child doesn't understand yet. Each rule below
recognises one common mistake from the answer alone and gives short, kind feedback
plus the hint-ladder step to show next. Everything is computed in code. See the
misconceptions section of docs/PEDAGOGY.md.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from services.messages import names
from services.problems import SHAPES, Problem, pattern_terms

HintStep = Literal["nudge", "picture", "worked-example"]


@dataclass(frozen=True)
class Misconception:
    id: str
    feedback: str  # said to the child: short, kind, never shaming
    hint: HintStep  # which hint-ladder step to show next
    teacher_note: str  # what the mistake means and what helps, for the class view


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


def _both_two_digit(p: Problem) -> bool:
    return all(10 <= n <= 99 for n in p.operands)


def _ones_sum(p: Problem) -> int:
    return sum(n % 10 for n in p.operands)


def _tens_sum(p: Problem) -> int:
    return sum(n // 10 for n in p.operands)


# --- Mistakes ---------------------------------------------------------------------

JOINED_DIGITS = Misconception(
    id="joined-digits",
    feedback="You put the numbers side by side. Let's add them by counting them all together.",
    hint="picture",
    teacher_note="Writes the two numbers next to each other (7 + 5 = 75). Revisit what '+' means.",
)
FORGOT_TO_REGROUP = Misconception(
    id="forgot-to-regroup",
    feedback="The ones made a new ten! Let's swap 10 ones for 1 ten and add it to the tens.",
    hint="picture",
    teacher_note=(
        "Drops the ten made by the ones (27 + 15 = 32). Practise regrouping with base-ten blocks."
    ),
)
WROTE_ONES_SUM = Misconception(
    id="wrote-ones-sum",
    feedback="The ones add up to more than 9. Let's swap 10 ones for 1 ten first.",
    hint="picture",
    teacher_note=(
        "Writes the ones total without regrouping (27 + 15 = 312). With base-ten blocks, swap "
        "10 ones for 1 ten."
    ),
)
ADDED_ALL_DIGITS = Misconception(
    id="added-all-digits",
    feedback="Tens and ones are different. Let's add the tens together and the ones together.",
    hint="picture",
    teacher_note=(
        "Adds every digit as ones (23 + 14 = 10). Revisit place value with a tens-and-ones chart."
    ),
)
REVERSED_DIGITS = Misconception(
    id="reversed-digits",
    feedback="You found the right digits! Check which one is the tens and which is the ones.",
    hint="nudge",
    teacher_note=(
        "Writes the digits of the answer backwards (23 + 14 = 73). Common when learning to "
        "write numbers: point to the tens place and the ones place as they write."
    ),
)
COUNTED_START = Misconception(
    id="counted-start",
    feedback="So close! Start on the first number, then count on one jump at a time.",
    hint="picture",
    teacher_note=(
        "One less than the answer: counts the starting number when counting on (6 + 3 = 8). "
        "Use a number line."
    ),
)
COUNTED_EXTRA = Misconception(
    id="counted-extra",
    feedback="So close! Let's count again carefully, touching each one only once.",
    hint="picture",
    teacher_note=(
        "One more than the answer: counts an object or jump twice (6 + 3 = 10). Have them "
        "touch or move each object as they count it."
    ),
)
MISSING_ADDED_INSTEAD = Misconception(
    id="missing-added-instead",
    feedback="We need the number that makes the total. How many more do we need to reach it?",
    hint="picture",
    teacher_note=(
        "Adds the two numbers shown (4 + ? = 10 answered 14). Use a ten-frame to show the gap."
    ),
)
MISSING_GAVE_TOTAL = Misconception(
    id="missing-gave-total",
    feedback="That's the total. We need the missing part. How many more do we need?",
    hint="picture",
    teacher_note=(
        "Gives the total instead of the missing part (4 + ? = 10 answered 10). Use a ten-"
        "frame: fill 4, then count the empty spaces."
    ),
)
MISSING_GAVE_PART = Misconception(
    id="missing-gave-part",
    feedback="That's the number we already have. How many more make the total?",
    hint="picture",
    teacher_note=(
        "Repeats the known part (4 + ? = 10 answered 4). Use a ten-frame: fill 4, then count "
        "the empty spaces."
    ),
)
MISCOUNTED = Misconception(
    id="miscounted",
    feedback="Nearly! Let's count again, touching each one as you say its number.",
    hint="picture",
    teacher_note=(
        "Off by one when counting objects: skips one or counts one twice (7 bottle tops "
        "counted as 6 or 8). Have them move each object aside as they say its number."
    ),
)
WRONG_DIRECTION = Misconception(
    id="wrong-direction",
    feedback="Look again: do we need the number just before, or just after?",
    hint="picture",
    teacher_note=(
        "Confuses 'before' and 'after' (the number after 15 answered 14). On a number line, "
        "show that 'after' is one step to the right."
    ),
)
REPEATED_NUMBER = Misconception(
    id="repeated-number",
    feedback="That's the number we started with. Which number comes next to it?",
    hint="picture",
    teacher_note=(
        "Repeats the given number instead of the one before or after (the number after 15 "
        "answered 15). Count aloud along a number line and stop on the next number."
    ),
)
SWAPPED_TENS_ONES = Misconception(
    id="swapped-tens-ones",
    feedback="Check again: the tens digit is on the left, the ones digit is on the right.",
    hint="picture",
    teacher_note=(
        "Swaps the tens and ones digits when naming place value (tens in 47 answered 7). Use a"
        " tens-and-ones chart: tens on the left, ones on the right."
    ),
)
HALF_OR_QUARTER = Misconception(
    id="half-or-quarter",
    feedback="Close. Half is 2 equal groups and a quarter is 4. Which one does it ask for?",
    hint="picture",
    teacher_note=(
        "Confuses half and quarter (a quarter of 8 given as 4). "
        "Share 8 mangoes between 2 children, then between 4: more children, smaller shares."
    ),
)
TOOK_AWAY_PARTS = Misconception(
    id="took-away-parts",
    feedback="Half means sharing into 2 equal groups, not taking 2 away. Share them out.",
    hint="picture",
    teacher_note=(
        "Takes away instead of sharing (half of 10 given as 8). "
        "Deal real objects into 2 piles, one each, and count one pile."
    ),
)
COUNTED_ALL_LINES = Misconception(
    id="counted-all-lines",
    feedback="That's all the lines. Count only the kind it asks for: does each one bend?",
    hint="picture",
    teacher_note=(
        "Counts every line, not only the kind asked for (5 lines counted when 2 are curved). "
        "Sort lines drawn on cards into a straight pile and a curved pile first."
    ),
)
STRAIGHT_OR_CURVED = Misconception(
    id="straight-or-curved",
    feedback="Those are the other kind. A straight line doesn't bend; a curved line bends.",
    hint="picture",
    teacher_note=(
        "Mixes up straight and curved (3 curved lines counted when it asked for straight). "
        "Run a finger along a ruler's edge, then round a cup: straight, then curved."
    ),
)
PATTERN_STEP_OF_ONE = Misconception(
    id="pattern-step-of-one",
    feedback="Look at how much it changes each time. Is it 1 each time, or more?",
    hint="picture",
    teacher_note=(
        "Counts on 1 from the number before, ignoring the pattern (2, 4, 6, 8, ? answered 9). "
        "Say the pattern aloud and clap on each number, then find the jump between two."
    ),
)
PATTERN_WRONG_WAY = Misconception(
    id="pattern-wrong-way",
    feedback="The numbers are getting smaller. Count back, not on.",
    hint="picture",
    teacher_note=(
        "Counts up in a pattern that counts down (500, 400, 300, ? answered 400). "
        "Ask first whether the numbers are getting bigger or smaller."
    ),
)
UNEQUAL_PARTS = Misconception(
    id="unequal-parts",
    feedback="Look again: are all the parts the same size? Halves and quarters are equal.",
    hint="picture",
    teacher_note=(
        "Calls unequal pieces halves or quarters (2 pieces of different sizes called halves). "
        "Fold a paper shape: halves match exactly when folded over."
    ),
)
COUNT_THE_PARTS = Misconception(
    id="count-the-parts",
    feedback="Count the parts. 2 equal parts are halves, and 4 equal parts are quarters.",
    hint="picture",
    teacher_note=(
        "Mixes up the names halves and quarters for equal parts (4 parts called halves). "
        "Fold paper once for halves, twice for quarters, and count the parts."
    ),
)
SQUARE_OR_RECTANGLE = Misconception(
    id="square-or-rectangle",
    feedback="Close. Look at the sides again: are all 4 sides the same length?",
    hint="picture",
    teacher_note=(
        "Mixes up squares and rectangles (a square with 4 equal sides called a rectangle). "
        "Measure the sides with a strip of paper: a square's 4 sides all match."
    ),
)
PENTAGON_OR_HEXAGON = Misconception(
    id="pentagon-or-hexagon",
    feedback="Close. A pentagon has 5 sides and a hexagon has 6. How many sides does it say?",
    hint="picture",
    teacher_note=(
        "Mixes up pentagons and hexagons (5 sides called a hexagon). "
        "Count the sides of real things: a hexagon has 6, like a honeycomb cell."
    ),
)
COUNTED_FIRST_TWICE = Misconception(
    id="counted-first-twice",
    feedback="Nearly! Did you count the first one again when you got back to it?",
    hint="picture",
    teacher_note=(
        "Counts the first side or corner again on the way round (6 for a pentagon). "
        "Put a mark on the first one and stop when you reach the mark."
    ),
)

DAY_WRONG_DIRECTION = Misconception(
    id="day-wrong-direction",
    feedback="That day is on the other side. Say the days in order and listen again.",
    hint="picture",
    teacher_note=(
        "Mixes up before and after with days (the day after Tuesday answered Monday). Sing "
        "the days song, pointing to day cards in a line; say 'after' with a step forward."
    ),
)

CLOCK_NEXT_HOUR = Misconception(
    id="clock-next-hour",
    feedback="Nearly! The short hand has only just passed the hour.",
    hint="picture",
    teacher_note=(
        "Reads the number the hour hand is going towards at half past or quarter past (half "
        "past 3 read as half past 4). Move a real clock's hands slowly from 3 to 4 o'clock."
    ),
)

CLOCK_QUARTER_TO_PASSED_HOUR = Misconception(
    id="clock-quarter-to-passed-hour",
    feedback="So close! At quarter to, we name the hour the short hand is nearly at.",
    hint="picture",
    teacher_note=(
        "Names the hour just passed at quarter to (3:45 read as quarter to 3). Show that "
        "quarter to 4 means 15 minutes before 4 o'clock: move the long hand on to 12."
    ),
)

CLOCK_SWAPPED_HANDS = Misconception(
    id="clock-swapped-hands",
    feedback="That's where the long hand points. The short hand shows the hour.",
    hint="picture",
    teacher_note=(
        "Reads the minute hand as the hour (7 o'clock read as 12, half past 4 read as 6). "
        "Name the hands: short hand, hour; long hand, minutes. Read the short hand first."
    ),
)

DURATION_SUBTRACTED = Misconception(
    id="duration-subtracted",
    feedback="The time goes past 12 o'clock. Count on to 12 first, then keep going.",
    hint="picture",
    teacher_note=(
        "Takes the smaller time from the bigger one when the time passes 12 (8 o'clock to 1 "
        "o'clock answered 7). Count on round a real clock face: to 12, then on to 1."
    ),
)

DURATION_COUNTED_NUMBERS = Misconception(
    id="duration-counted-numbers",
    feedback="Nearly! Count the jumps from one hour to the next, not the numbers.",
    hint="picture",
    teacher_note=(
        "Counts the hour numbers instead of the hours between them (8 o'clock to 11 "
        "o'clock answered 4: 8, 9, 10, 11). Draw one jump per hour and count the jumps."
    ),
)

CHANGE_ADDED = Misconception(
    id="change-added",
    feedback="That's the price and the money put together. Change is what you get back.",
    hint="nudge",
    teacher_note=(
        "Adds the price and the money paid (KSh 15 paid with KSh 20 answered 35). Play shop "
        "with real coins: hand over the coin, then count the change back from the price."
    ),
)

CHANGE_GAVE_PRICE = Misconception(
    id="change-gave-price",
    feedback="That's what it costs. How much do you get back?",
    hint="nudge",
    teacher_note=(
        "Gives the price instead of the change (KSh 37 paid with KSh 100 answered 37). "
        "Ask what the shopkeeper keeps and what comes back to the buyer."
    ),
)

CHANGE_OFF_BY_TEN = Misconception(
    id="change-off-by-ten",
    feedback="Nearly! Count up to the next ten first, then check the tens.",
    hint="picture",
    teacher_note=(
        "Ten too many or too few when finding change from KSh 50 or KSh 100 (KSh 100 − 37 "
        "answered 73 or 53). Count up in two jumps: to the next ten, then in tens."
    ),
)

COUNTED_COINS = Misconception(
    id="counted-coins",
    feedback="That's how many there are. Now let's count the shillings each one is worth.",
    hint="picture",
    teacher_note=(
        "Counts the coins instead of their value (a KSh 10 and a KSh 5 coin answered 2). "
        "Use real coins: say each coin's value aloud, then count on from the biggest."
    ),
)

LEFT_OUT_COIN = Misconception(
    id="left-out-coin",
    feedback="Nearly! Did you count every one? Start with the biggest.",
    hint="picture",
    teacher_note=(
        "Leaves out one coin when adding up money (KSh 10, KSh 5 and KSh 1 counted as 11). "
        "Line the coins up, biggest first, and push each one aside as it is counted on."
    ),
)

GAVE_WHOLE_NUMBER = Misconception(
    id="gave-whole-number",
    feedback="That's the whole number. Let's find just the tens or just the ones.",
    hint="picture",
    teacher_note=(
        "Gives the whole number when asked for one digit's value (tens in 47 answered 47). "
        "Build it with bundles of ten sticks and loose sticks, then count only the bundles."
    ),
)
ADDED_TENS_AND_ONES = Misconception(
    id="added-tens-and-ones",
    feedback="Each ten is worth 10. Let's count the tens in tens: 10, 20, 30...",
    hint="picture",
    teacher_note=(
        "Adds the number of tens and ones (3 tens and 4 ones = 7). Revisit that a ten is worth 10."
    ),
)
SMALLER_FROM_LARGER = Misconception(
    id="smaller-from-larger",
    feedback="There aren't enough ones to take away. Let's break 1 ten into 10 ones first.",
    hint="picture",
    teacher_note=(
        "Takes the smaller ones digit from the bigger one (52 − 17 = 45). "
        "Practise breaking a ten with base-ten blocks."
    ),
)
FORGOT_TO_TAKE_TEN = Misconception(
    id="forgot-to-take-ten",
    feedback="You broke a ten into ones. Now there is one ten less. Let's fix the tens.",
    hint="picture",
    teacher_note=(
        "Regroups the ones but doesn't take the ten from the tens (53 − 17 = 46). "
        "Show the broken ten leaving the tens column."
    ),
)
ADDED_INSTEAD = Misconception(
    id="added-instead",
    feedback="That's what we get when we add. This time we take away. Let's look again.",
    hint="picture",
    teacher_note="Adds instead of subtracting (9 − 4 = 13). Revisit what '−' means.",
)
COUNTED_BACK_START = Misconception(
    id="counted-back-start",
    feedback="So close! Start on the first number, then count back one jump at a time.",
    hint="picture",
    teacher_note=(
        "One more than the answer: counts the starting number when counting back "
        "(7 − 3 = 5 from '7, 6, 5'). Use a number line."
    ),
)
COUNTED_BACK_EXTRA = Misconception(
    id="counted-back-extra",
    feedback="So close! Let's count back again carefully, one jump for each one we take.",
    hint="picture",
    teacher_note=(
        "One less than the answer: takes away one too many when counting back (7 − 3 = 3). On "
        "a number line, count the jumps, not the numbers."
    ),
)
GAVE_AMOUNT_TAKEN = Misconception(
    id="gave-amount-taken",
    feedback="That's how many we took away. How many are left?",
    hint="picture",
    teacher_note=(
        "Gives the number taken away instead of what is left (8 − 3 answered 3). Cross out the"
        " 3 taken away, then count the ones left."
    ),
)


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


def _before_blank(p: Problem) -> int:
    """The number just before the missing one in a pattern."""
    return pattern_terms(p)[p.operands[3] - 1]


def _other_fraction(p: Problem) -> int | None:
    """A quarter given for a half, or a half for a quarter (when it's a whole number)."""
    total, parts = p.operands
    other = 4 if parts == 2 else 2
    return total // other if total % other == 0 else None


def _chose_day(p: Problem, g: int, step: int) -> bool:
    """The child tapped the day `step` days from the one in the question."""
    return 0 <= g < len(p.choices) and p.choices[g] == names("days")[(p.operands[0] + step) % 7]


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
    ],
    "subtract": [
        (SMALLER_FROM_LARGER, _smaller_from_larger),
        (FORGOT_TO_TAKE_TEN, _forgot_to_take_ten),
        (ADDED_INSTEAD, lambda p, g: g == sum(p.operands)),
        (REVERSED_DIGITS, lambda p, g: g == _reversed_digits(p.answer)),
        (COUNTED_BACK_START, lambda p, g: p.operands[0] <= 10 and g == p.answer + 1),
        (COUNTED_BACK_EXTRA, lambda p, g: p.operands[0] <= 10 and g == p.answer - 1),
        (GAVE_AMOUNT_TAKEN, lambda p, g: g == p.operands[1]),
    ],
    "missing-addend": [
        (MISSING_ADDED_INSTEAD, lambda p, g: g == sum(p.operands)),
        (MISSING_GAVE_TOTAL, lambda p, g: g == p.operands[1]),
        (MISSING_GAVE_PART, lambda p, g: g == p.operands[0]),
        (COUNTED_START, _off_by_one_under),
        (COUNTED_EXTRA, _off_by_one_over),
    ],
    "count": [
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
    "name-shape": [(SQUARE_OR_RECTANGLE, lambda p, g: _chose_mix_up(p, g, _FOUR_SIDES))],
    "count-sides": [(COUNTED_FIRST_TWICE, lambda p, g: p.answer > 0 and g == p.answer + 1)],
    "shape-riddle": [
        (SQUARE_OR_RECTANGLE, lambda p, g: _chose_mix_up(p, g, _FOUR_SIDES)),
        (PENTAGON_OR_HEXAGON, lambda p, g: _chose_mix_up(p, g, {"pentagon", "hexagon"})),
    ],
    "day-after": [(DAY_WRONG_DIRECTION, lambda p, g: _chose_day(p, g, -1))],
    "day-before": [(DAY_WRONG_DIRECTION, lambda p, g: _chose_day(p, g, +1))],
    "count-lines": [
        (COUNTED_ALL_LINES, lambda p, g: g == p.operands[1]),
        (STRAIGHT_OR_CURVED, lambda p, g: g == p.operands[1] - p.answer),
    ],
    "pattern": [
        (
            PATTERN_WRONG_WAY,
            lambda p, g: p.operands[2] == 1 and g == _before_blank(p) + p.operands[1],
        ),
        (PATTERN_STEP_OF_ONE, lambda p, g: p.operands[1] > 1 and abs(g - _before_blank(p)) == 1),
    ],
    "name-parts": [
        (UNEQUAL_PARTS, lambda p, g: p.operands[2] == 0 and g in (0, 1)),
        (COUNT_THE_PARTS, lambda p, g: p.operands[2] == 1 and g in (0, 1)),
    ],
    "fraction-of": [
        (HALF_OR_QUARTER, lambda p, g: _other_fraction(p) == g),
        (TOOK_AWAY_PARTS, lambda p, g: g == p.operands[0] - p.operands[1]),
    ],
    "read-clock": [
        (CLOCK_NEXT_HOUR, lambda p, g: p.operands[1] in (15, 30) and g == p.answer % 12 + 1),
        (CLOCK_QUARTER_TO_PASSED_HOUR, lambda p, g: p.operands[1] == 45 and g == p.operands[0]),
        (CLOCK_SWAPPED_HANDS, lambda p, g: g == (p.operands[1] // 5 or 12)),
    ],
    "duration-hours": [
        (
            DURATION_SUBTRACTED,
            lambda p, g: p.operands[1] < p.operands[0] and g == p.operands[0] - p.operands[1],
        ),
        (DURATION_COUNTED_NUMBERS, lambda p, g: g == p.answer + 1),
    ],
    "change": [
        (CHANGE_ADDED, lambda p, g: g == sum(p.operands)),
        (CHANGE_GAVE_PRICE, lambda p, g: g == p.operands[0]),
        (CHANGE_OFF_BY_TEN, lambda p, g: p.operands[1] >= 50 and abs(g - p.answer) == 10),
    ],
    "count-money": [
        (COUNTED_COINS, lambda p, g: g == len(p.operands)),
        (LEFT_OUT_COIN, lambda p, g: g in {p.answer - coin for coin in p.operands}),
    ],
    "compose-number": [
        (ADDED_TENS_AND_ONES, lambda p, g: g == sum(p.operands)),
        (REVERSED_DIGITS, lambda p, g: g == _reversed_digits(p.answer)),
    ],
}


# Every mistake by id, for looking up stored answers (the class view).
MISCONCEPTIONS: dict[str, Misconception] = {m.id: m for rules in RULES.values() for m, _ in rules}
