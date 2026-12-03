"""Generate practice problems for each skill in the skill map.

Every problem is built from the skill's rules, so its answer is computed in code
and always correct. The AI model is never involved. See docs/PEDAGOGY.md.

Print sample problems for every skill from the command line:

    uv run python -m services.problems
"""

from __future__ import annotations

import random
import sys
from collections.abc import Callable
from dataclasses import dataclass

from services.skill_map import Skill, SkillMap, load_skill_map


@dataclass(frozen=True)
class Problem:
    skill_id: str
    kind: str  # what type of problem this is, e.g. "add", "subtract" or "missing-addend"
    question: str  # short, read-aloud friendly text
    # the numbers in the problem, for visuals and mistake checks (coin values for money)
    operands: tuple[int, ...]
    answer: int  # for a choice problem: the position of the right choice in `choices`
    choices: tuple[str, ...] = ()  # words to tap instead of typing a number; () for numbers


Generator = Callable[[Skill, random.Random], Problem]
_GENERATORS: dict[str, Generator] = {}


def generator(skill_id: str) -> Callable[[Generator], Generator]:
    """Register a function as the problem generator for a skill."""

    def register(fn: Generator) -> Generator:
        if skill_id in _GENERATORS:
            raise ValueError(f"Two generators registered for skill {skill_id!r}")
        _GENERATORS[skill_id] = fn
        return fn

    return register


def has_generator(skill_id: str) -> bool:
    return skill_id in _GENERATORS


def answered_by_tapping(skill: Skill) -> bool:
    """True if the skill's problems are answered by tapping a word (one of three),
    so a single right answer could be a guess."""
    return bool(generate_problem(skill, random.Random(0)).choices)


def generate_problem(skill: Skill, rng: random.Random | None = None) -> Problem:
    """Make one new problem for `skill`. Pass a seeded `rng` for repeatable problems."""
    try:
        make = _GENERATORS[skill.id]
    except KeyError:
        raise KeyError(f"No problem generator for skill {skill.id!r}") from None
    return make(skill, rng or random.Random())


def skills_without_generators(skill_map: SkillMap) -> list[str]:
    return [s.id for s in skill_map if not has_generator(s.id)]


# "−" is the real minus sign; read-aloud says "minus".
_SIGNS = {"add": "+", "subtract": "−"}


def sum_text(problem: Problem) -> str | None:
    """An adding or take-away problem written as a sum, like "5 + 3". None for other kinds."""
    sign = _SIGNS.get(problem.kind)
    if sign is None or len(problem.operands) != 2:
        return None
    a, b = problem.operands
    return f"{a} {sign} {b}"


def answer_text(problem: Problem) -> str:
    """The right answer as the child would say it: the chosen word, or the number."""
    return problem.choices[problem.answer] if problem.choices else str(problem.answer)


def is_story(problem: Problem) -> bool:
    """True for a word problem: an adding or take-away sum told as a story.

    Plain sums ("5 + 3 = ?") never have letters in them; stories always do.
    """
    return sum_text(problem) is not None and any(c.isalpha() for c in problem.question)


def _add(skill: Skill, a: int, b: int) -> Problem:
    return Problem(skill.id, "add", f"{a} + {b} = ?", (a, b), a + b)


def _subtract(skill: Skill, a: int, b: int) -> Problem:
    return Problem(skill.id, "subtract", f"{a} − {b} = ?", (a, b), a - b)


# --- Whole numbers --------------------------------------------------------------


@generator("count-to-20")
def _count_to_20(skill: Skill, rng: random.Random) -> Problem:
    n = rng.randint(max(1, skill.numbers.min), skill.numbers.max)
    return Problem(skill.id, "count", "Count the objects. How many are there?", (n,), n)


@generator("count-to-100")
def _count_to_100(skill: Skill, rng: random.Random) -> Problem:
    lo, hi = skill.numbers.min, skill.numbers.max
    if rng.random() < 0.5:
        n = rng.randint(lo, hi - 1)
        return Problem(skill.id, "number-after", f"What number comes after {n}?", (n,), n + 1)
    n = rng.randint(lo + 1, hi)
    return Problem(skill.id, "number-before", f"What number comes before {n}?", (n,), n - 1)


@generator("place-value-tens-ones")
def _place_value(skill: Skill, rng: random.Random) -> Problem:
    n = rng.randint(max(10, skill.numbers.min), min(99, skill.numbers.max))
    tens, ones = divmod(n, 10)
    match rng.choice(["tens", "ones", "compose"]):
        case "tens":
            return Problem(skill.id, "count-tens", f"How many tens are in {n}?", (n,), tens)
        case "ones":
            return Problem(skill.id, "count-ones", f"How many ones are in {n}?", (n,), ones)
        case _:
            return Problem(
                skill.id,
                "compose-number",
                f"{tens} tens and {ones} ones make what number?",
                (tens, ones),
                n,
            )


# --- Money --------------------------------------------------------------------


@generator("count-coins")
def _count_coins(skill: Skill, rng: random.Random) -> Problem:
    # KSh 10, 5 and 1 coins: at least one KSh 10 or KSh 5 (only KSh 1 coins is plain
    # counting), at least two coins, and no more than the skill's biggest amount.
    tens = rng.randint(0, 1)
    fives = rng.randint(0 if tens else 1, 2)
    room = skill.numbers.max - 10 * tens - 5 * fives
    ones = rng.randint(1 if tens + fives == 1 else 0, min(4, room))
    coins = [10] * tens + [5] * fives + [1] * ones
    return _count_money(skill, coins, rng)


@generator("count-money-to-100")
def _count_money_to_100(skill: Skill, rng: random.Random) -> Problem:
    # A KSh 50 note and KSh 20, 10, 5 and 1 coins: at least one KSh 50 or KSh 20, more
    # than KSh 20 in all (less is the Grade 1 skill), and no more than the skill's biggest.
    fifties = rng.randint(0, 1)
    twenties = rng.randint(0 if fifties else 1, 2)
    room = skill.numbers.max - 50 * fifties - 20 * twenties
    tens = rng.randint(0, min(2, room // 10))
    room -= 10 * tens
    fives = rng.randint(0, min(1, room // 5))
    room -= 5 * fives
    so_far = [50] * fifties + [20] * twenties + [10] * tens + [5] * fives
    ones = rng.randint(1 if sum(so_far) <= 20 or len(so_far) < 2 else 0, min(4, room))
    return _count_money(skill, so_far + [1] * ones, rng)


# What you can buy with each coin or note, so the price makes sense for the item.
_SHOP = {
    20: ("mandazi", "mango", "pencil", "rubber"),
    50: ("exercise book", "ruler", "bunch of sukuma wiki", "packet of milk"),
    100: ("loaf of bread", "box of crayons", "skipping rope", "pair of socks"),
}


@generator("give-change")
def _give_change(skill: Skill, rng: random.Random) -> Problem:
    # One coin or note pays for one thing. The price is more than half of what is paid,
    # so the child counts up a little, and never a whole number of tens (that's too easy).
    paid = rng.choice([p for p in _SHOP if p <= skill.numbers.max])
    price = rng.choice([n for n in range(paid // 2 + 1, paid) if n % 10])
    item = rng.choice(_SHOP[paid])
    money = "note" if paid >= 50 else "coin"
    article = "An" if item[0] in "aeiou" else "A"
    question = (
        f"{article} {item} costs KSh {price}. You pay with a KSh {paid} {money}. "
        "How much change do you get?"
    )
    return Problem(skill.id, "change", question, (price, paid), paid - price)


def _count_money(skill: Skill, money: list[int], rng: random.Random) -> Problem:
    rng.shuffle(money)  # the hint picture puts them biggest first
    question = "How many shillings are there altogether?"
    return Problem(skill.id, "count-money", question, tuple(money), sum(money))


# --- Shapes -------------------------------------------------------------------

SHAPES = ("circle", "triangle", "square", "rectangle", "pentagon", "hexagon")
NAMED_IN_GRADE_1 = 4  # circle to rectangle; pentagons and hexagons come in Grade 3
SIDES = (0, 3, 4, 4, 5, 6)  # straight sides, and so corners, of each shape
_MIX_UP = {2: 3, 3: 2, 4: 5, 5: 4}  # square and rectangle; pentagon and hexagon


def _turn(shape: int, rng: random.Random) -> int:
    # Turned more often than not: children who only know the "standing up"
    # picture of a shape don't know the shape yet. A circle has no turn to show.
    return 0 if shape == 0 or rng.random() < 0.3 else rng.randint(1, 23)


def _shape_choices(shape: int, count: int, rng: random.Random) -> list[int]:
    """The shape, its usual mix-up and one more, shuffled."""
    others = [s for s in range(count) if s != shape]
    first = _MIX_UP.get(shape, rng.choice(others))
    second = rng.choice([s for s in others if s != first])
    choices = [shape, first, second]
    rng.shuffle(choices)
    return choices


@generator("name-shapes")
def _name_shapes(skill: Skill, rng: random.Random) -> Problem:
    shape = rng.randrange(NAMED_IN_GRADE_1)
    choices = _shape_choices(shape, NAMED_IN_GRADE_1, rng)
    words = tuple(SHAPES[s] for s in choices)
    return Problem(
        skill.id,
        "name-shape",
        "Which shape is this?",
        (shape, _turn(shape, rng)),
        choices.index(shape),
        words,
    )


@generator("count-sides-corners")
def _count_sides_corners(skill: Skill, rng: random.Random) -> Problem:
    # A circle now and then: "no corners" is an answer too.
    shape = 0 if rng.random() < 0.1 else rng.randint(1, len(SHAPES) - 1)
    corners = rng.randint(0, 1)  # 1: count corners; 0: count straight sides
    what = "corners" if corners else "straight sides"
    question = f"How many {what} does this shape have?"
    return Problem(
        skill.id, "count-sides", question, (shape, _turn(shape, rng), corners), SIDES[shape]
    )


# What a shape says about itself in a riddle: its sides and corners, never its name.
SHAPE_CLUES = (
    "I am round. I have no corners and no straight sides.",
    "I have 3 straight sides and 3 corners.",
    "I have 4 straight sides, and they are all the same length.",
    "I have 4 straight sides: 2 long sides and 2 short sides.",
    "I have 5 straight sides and 5 corners.",
    "I have 6 straight sides and 6 corners.",
)
assert len(SHAPE_CLUES) == len(SHAPES)


@generator("describe-shapes")
def _describe_shapes(skill: Skill, rng: random.Random) -> Problem:
    shape = rng.randrange(len(SHAPES))
    choices = _shape_choices(shape, len(SHAPES), rng)
    question = f"{SHAPE_CLUES[shape]} What shape am I?"
    words = tuple(SHAPES[s] for s in choices)
    return Problem(skill.id, "shape-riddle", question, (shape,), choices.index(shape), words)


# --- Fractions ------------------------------------------------------------------

FRACTION_WORDS = {2: "half of", 4: "one quarter of"}


def _fraction_of(skill: Skill, total: int, parts: int) -> Problem:
    question = f"What is {FRACTION_WORDS[parts]} {total}?"
    return Problem(skill.id, "fraction-of", question, (total, parts), total // parts)


@generator("halves")
def _halves(skill: Skill, rng: random.Random) -> Problem:
    return _fraction_of(skill, 2 * rng.randint(1, skill.numbers.max // 2), 2)


@generator("halves-and-quarters")
def _halves_and_quarters(skill: Skill, rng: random.Random) -> Problem:
    # Mostly quarters, the new idea, with halves mixed in so the two are told apart.
    parts = 4 if rng.random() < 0.6 else 2
    return _fraction_of(skill, parts * rng.randint(1, skill.numbers.max // parts), parts)


PART_NAMES = ("halves", "quarters", "not equal parts")
CUT_SHAPES = (0, 2, 3)  # circle, square, rectangle: shapes with an easy straight cut


@generator("equal-parts")
def _equal_parts(skill: Skill, rng: random.Random) -> Problem:
    # About a third are cut unequally: two pieces aren't halves unless they're equal.
    shape, parts, equal = rng.choice(CUT_SHAPES), rng.choice((2, 4)), int(rng.random() < 0.65)
    answer = (0 if parts == 2 else 1) if equal else 2
    question = "This shape is cut into parts. What are the parts?"
    return Problem(skill.id, "name-parts", question, (shape, parts, equal), answer, PART_NAMES)


# --- Lines --------------------------------------------------------------------


@generator("lines")
def _lines(skill: Skill, rng: random.Random) -> Problem:
    # 4 to 6 lines in a grid, some straight and some curved. `curved` is a bitmask
    # of which places hold a curved line, so the picture is the same every time.
    total = rng.randint(4, 6)
    places = rng.sample(range(total), rng.randint(1, total - 1))
    curved = sum(1 << i for i in places)
    ask = rng.randint(0, 1)  # 1: count the curved lines; 0: the straight ones
    kind = "curved" if ask else "straight"
    answer = len(places) if ask else total - len(places)
    question = f"How many {kind} lines are there?"
    return Problem(skill.id, "count-lines", question, (curved, total, ask), answer)


# --- Number patterns -----------------------------------------------------------

PATTERN_LENGTH = 5


def pattern_terms(p: Problem) -> list[int]:
    """Every number in a pattern problem, the missing one included."""
    start, step, down, _ = p.operands
    return [start - i * step if down else start + i * step for i in range(PATTERN_LENGTH)]


def _pattern(skill: Skill, rng: random.Random, steps: tuple[int, ...], down: int) -> Problem:
    step = rng.choice(steps)
    span = step * (PATTERN_LENGTH - 1)
    # Counting in 2s, 5s, 10s, 50s and 100s starts on a multiple, as children say them.
    multiple = step if step in (2, 5, 10, 50, 100) else 1
    start = multiple * rng.randint(0, (skill.numbers.max - span) // multiple)
    if down:
        start += span
    # The missing number is usually the next one, sometimes one in the middle.
    blank = PATTERN_LENGTH - 1 if rng.random() < 0.6 else rng.randint(1, PATTERN_LENGTH - 2)
    p = Problem(skill.id, "pattern", "", (start, step, down, blank), 0)
    terms = pattern_terms(p)
    shown = ", ".join("?" if i == blank else str(n) for i, n in enumerate(terms))
    return Problem(
        skill.id, "pattern", f"What number is missing? {shown}", p.operands, terms[blank]
    )


@generator("number-patterns")
def _number_patterns(skill: Skill, rng: random.Random) -> Problem:
    return _pattern(skill, rng, (2, 5, 10), down=0)


@generator("number-patterns-up-and-down")
def _number_patterns_up_and_down(skill: Skill, rng: random.Random) -> Problem:
    return _pattern(skill, rng, (2, 3, 4, 5, 10, 50, 100), down=int(rng.random() < 0.4))


# --- Time ---------------------------------------------------------------------

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@generator("days-of-week")
def _days_of_week(skill: Skill, rng: random.Random) -> Problem:
    day = rng.randint(0, 6)
    after = rng.random() < 0.5
    right, other_side = (day + 1) % 7, (day - 1) % 7
    if not after:
        right, other_side = other_side, right
    # Three days to tap: the right one, the one on the other side (the usual mix-up),
    # and one more that isn't the day in the question.
    spare = rng.choice([d for d in range(7) if d not in (day, right, other_side)])
    choices = [right, other_side, spare]
    rng.shuffle(choices)
    question = f"Which day comes {'after' if after else 'before'} {DAYS[day]}?"
    kind = "day-after" if after else "day-before"
    words = tuple(DAYS[d] for d in choices)
    return Problem(skill.id, kind, question, (day,), choices.index(right), words)


@generator("tell-time-hour-half")
def _tell_time_hour_half(skill: Skill, rng: random.Random) -> Problem:
    return _read_clock(skill, rng.randint(1, 12), rng.choice([0, 30]))


@generator("tell-time-quarters")
def _tell_time_quarters(skill: Skill, rng: random.Random) -> Problem:
    return _read_clock(skill, rng.randint(1, 12), rng.choice([15, 45]))


# Things a child knows that start and end on the hour, with times that make sense:
# (start wording, end wording, first and last start hour, fewest and most hours).
_EVENTS = (
    ("School starts", "ends", (7, 8), (5, 8)),
    ("The market opens", "closes", (6, 9), (3, 8)),
    ("The shop opens", "closes", (7, 10), (2, 6)),
    ("The football match starts", "ends", (9, 11), (1, 2)),
)


@generator("time-durations")
def _time_durations(skill: Skill, rng: random.Random) -> Problem:
    # Morning starts, so many go past 12 o'clock (8 o'clock to 1 o'clock is 5 hours).
    begins, finishes, (first, last), (fewest, most) = rng.choice(_EVENTS)
    start, hours = rng.randint(first, last), rng.randint(fewest, most)
    end = (start + hours - 1) % 12 + 1
    question = (
        f"{begins} at {start} o'clock and {finishes} at {end} o'clock. How many hours is that?"
    )
    return Problem(skill.id, "duration-hours", question, (start, end), hours)


_CLOCK_QUESTIONS = {
    0: "What time is it? It's ? o'clock.",
    15: "What time is it? It's quarter past ?.",
    30: "What time is it? It's half past ?.",
    45: "What time is it? It's quarter to ?.",
}


def _read_clock(skill: Skill, hour: int, minute: int) -> Problem:
    """The clock shows `hour`:`minute`. The answer is the hour in the spoken time,
    which for quarter to is the next hour (3:45 is quarter to 4)."""
    answer = hour % 12 + 1 if minute == 45 else hour
    return Problem(skill.id, "read-clock", _CLOCK_QUESTIONS[minute], (hour, minute), answer)


# --- Addition -------------------------------------------------------------------


@generator("add-within-10")
def _add_within_10(skill: Skill, rng: random.Random) -> Problem:
    total = rng.randint(2, skill.numbers.max)
    a = rng.randint(1, total - 1)
    return _add(skill, a, total - a)


@generator("make-10")
def _make_10(skill: Skill, rng: random.Random) -> Problem:
    target = skill.numbers.max
    a = rng.randint(1, target - 1)
    return Problem(skill.id, "missing-addend", f"{a} + ? = {target}", (a, target), target - a)


@generator("add-within-20")
def _add_within_20(skill: Skill, rng: random.Random) -> Problem:
    # Totals above 10, so the child practises the new idea: bridging through 10.
    # Both numbers are single digits, so the biggest total is 9 + 9 = 18.
    total = rng.randint(11, min(18, skill.numbers.max))
    a = rng.randint(total - 9, 9)
    return _add(skill, a, total - a)


@generator("add-tens")
def _add_tens(skill: Skill, rng: random.Random) -> Problem:
    total_tens = rng.randint(2, skill.numbers.max // 10)
    a_tens = rng.randint(1, total_tens - 1)
    return _add(skill, a_tens * 10, (total_tens - a_tens) * 10)


@generator("add-within-100-no-regrouping")
def _add_within_100_no_regrouping(skill: Skill, rng: random.Random) -> Problem:
    # Two 2-digit numbers. Ones add to 9 or less, tens add to 9 or less.
    a_tens = rng.randint(1, 8)
    b_tens = rng.randint(1, 9 - a_tens)
    a_ones = rng.randint(0, 9)
    b_ones = rng.randint(0, 9 - a_ones)
    if a_ones == b_ones == 0:  # that would be the "add tens" skill
        a_ones = rng.randint(1, 9)
    return _add(skill, a_tens * 10 + a_ones, b_tens * 10 + b_ones)


@generator("add-within-100-with-regrouping")
def _add_within_100_with_regrouping(skill: Skill, rng: random.Random) -> Problem:
    # Two 2-digit numbers whose ones add to 10 or more, with a total of 100 or less.
    a_ones = rng.randint(1, 9)
    b_ones = rng.randint(10 - a_ones, 9)
    max_tens = (skill.numbers.max - (a_ones + b_ones)) // 10  # tens left after regrouping
    a_tens = rng.randint(1, max_tens - 1)
    b_tens = rng.randint(1, max_tens - a_tens)
    return _add(skill, a_tens * 10 + a_ones, b_tens * 10 + b_ones)


# --- Subtraction ----------------------------------------------------------------


@generator("subtract-within-10")
def _subtract_within_10(skill: Skill, rng: random.Random) -> Problem:
    a = rng.randint(2, skill.numbers.max)
    b = rng.randint(1, a - 1)  # something is left, so the answer is never 0
    return _subtract(skill, a, b)


@generator("subtract-within-20")
def _subtract_within_20(skill: Skill, rng: random.Random) -> Problem:
    # A teen number take away a single digit, going back through 10 (13 − 5 = 8):
    # the number taken away is more than the teen number's ones.
    a = rng.randint(11, min(18, skill.numbers.max))
    b = rng.randint(a % 10 + 1, 9)
    return _subtract(skill, a, b)


@generator("subtract-tens")
def _subtract_tens(skill: Skill, rng: random.Random) -> Problem:
    a_tens = rng.randint(2, min(9, skill.numbers.max // 10))
    b_tens = rng.randint(1, a_tens - 1)
    return _subtract(skill, a_tens * 10, b_tens * 10)


@generator("subtract-within-100-no-regrouping")
def _subtract_within_100_no_regrouping(skill: Skill, rng: random.Random) -> Problem:
    # Two 2-digit numbers with enough ones to take away (58 − 23).
    a_tens = rng.randint(2, 9)
    b_tens = rng.randint(1, a_tens - 1)
    a_ones = rng.randint(1, 9)  # at least 1, or it would be the "subtract tens" skill
    b_ones = rng.randint(0, a_ones)
    return _subtract(skill, a_tens * 10 + a_ones, b_tens * 10 + b_ones)


@generator("subtract-within-100-with-regrouping")
def _subtract_within_100_with_regrouping(skill: Skill, rng: random.Random) -> Problem:
    # Not enough ones (52 − 17), so 1 ten must be broken into 10 ones.
    a_tens = rng.randint(2, 9)
    b_tens = rng.randint(1, a_tens - 1)
    a_ones = rng.randint(0, 8)
    b_ones = rng.randint(a_ones + 1, 9)
    return _subtract(skill, a_tens * 10 + a_ones, b_tens * 10 + b_ones)


def main() -> int:
    skill_map = load_skill_map()
    missing = skills_without_generators(skill_map)
    rng = random.Random(1)

    for skill in skill_map:
        print(f"\n{skill.id}  (Grade {skill.grade}, {skill.name})")
        if not has_generator(skill.id):
            print("  ! no problem generator yet")
            continue
        for _ in range(3):
            p = generate_problem(skill, rng)
            print(f"  {p.question:<45} answer: {p.answer}")

    if missing:
        print(f"\nSkills without a generator: {', '.join(missing)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
