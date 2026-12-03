"""The hint ladder: help a stuck child one step at a time, without giving the answer.

1. nudge:          a short spoken prompt that uses the problem's own numbers
2. picture:        a visual for the frontend to draw (counters, ten-frame, ...)
3. worked-example: a *different* problem of the same kind, solved step by step

The child then solves their own problem. Nudge and picture text never say the
answer, and the worked example always has a different answer. See the hint
ladder section of docs/PEDAGOGY.md.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from services.answer_checker import HintStep
from services.problems import (
    DAYS,
    SHAPE_CLUES,
    SHAPES,
    SIDES,
    Problem,
    answer_text,
    generate_problem,
    is_story,
    pattern_terms,
    sum_text,
)
from services.skill_map import Skill

STEPS: tuple[HintStep, ...] = ("nudge", "picture", "worked-example")


@dataclass(frozen=True)
class Visual:
    """What the frontend should draw. `params` keys depend on `type`.

    - objects:      count, or first and second (two groups to put together), or
                    total and parts (total things dealt out into `parts` equal groups).
                    With take: the last `take` of `count` are crossed out (take away).
    - ten-frame:    filled (dots shown), size (frame size, usually 10).
                    With take: the last `take` dots are crossed out.
    - number-line:  start, end (labels shown), blank (the position left empty for the child)
    - base-ten:     tens, ones, or a_tens, a_ones, b_tens, b_ones for two numbers.
                    With take_tens and take_ones: that many are crossed out.
    - coins:        coins, a list of coin values in shillings, in the order to draw them.
    - week:         day (the day in the question, 0 for Monday) and blank (the day left
                    empty for the child): the seven days in order.
    - lines:        curved (bitmask of the places holding a curved line), total (4 to 6),
                    mark (1: colour the curved lines, 0: the straight ones; absent: none).
    - pattern:      terms (the pattern's numbers without the missing one), blank (its
                    place), step and down (1 when it counts down): boxes with the jumps.
    - cut-shape:    shape (0 circle, 2 square, 3 rectangle), parts (2 or 4), equal (1 or 0),
                    and numbers (1 to number each part).
    - shape:        shape (0 circle, 1 triangle, 2 square, 3 rectangle), turn (steps of
                    15 degrees) and corners (1 to put a dot on each corner).
    - clock:        hour, minute (the time shown). With highlight_hour: the hour hand
                    stands out and the minute hand is faded.
    - jumps:        stops, the amounts to jump between when counting up (price, next ten,
                    money paid). The size of each jump is left for the child to work out.
                    With oclock: the stops are times (o'clock), not shillings.
    """

    type: str
    params: dict[str, int | list[int]] = field(default_factory=dict)


@dataclass(frozen=True)
class WorkedExample:
    problem: Problem
    steps: tuple[str, ...]


@dataclass(frozen=True)
class Hint:
    step: HintStep
    text: str  # said to the child
    visual: Visual | None = None
    example: WorkedExample | None = None


def hint_ladder(
    problem: Problem,
    skill: Skill,
    rng: random.Random | None = None,
    start: HintStep = "nudge",
) -> list[Hint]:
    """The hints for `problem`, in order, beginning at `start`.

    Use the answer checker's suggested step as `start` when a mistake was recognised.
    """
    rng = rng or random.Random()
    builders = {
        "nudge": lambda: Hint("nudge", _story_nudge(problem) + _nudge(problem)),
        "picture": lambda: Hint("picture", _picture_text(problem), visual=_visual(problem)),
        "worked-example": lambda: _worked_example_hint(problem, skill, rng),
    }
    return [builders[step]() for step in STEPS[STEPS.index(start) :]]


def worked_steps(problem: Problem) -> tuple[str, ...]:
    """The worked example's steps for this problem itself, ending with its answer."""
    return _steps(problem)


def strategy(problem: Problem) -> str | None:
    """The method the hints teach for this problem, like "make-10" or "regroup"."""
    return _strategy(problem)


def _story_nudge(p: Problem) -> str:
    """For a word problem, first help the child turn the story into a sum."""
    return f"The story is the sum {sum_text(p)}. " if is_story(p) else ""


# --- Which strategy fits an addition problem --------------------------------------


def _add_strategy(p: Problem) -> str:
    a, b = p.operands
    if a >= 10 and b >= 10:
        if a % 10 == 0 and b % 10 == 0:
            return "tens"
        return "regroup" if a % 10 + b % 10 >= 10 else "tens-and-ones"
    if p.answer > 10:
        return "make-10"
    return "count-on"


def _subtract_strategy(p: Problem) -> str:
    a, b = p.operands
    if a <= 10:
        return "count-back"
    if b < 10:
        return "back-through-10"
    if a % 10 == 0 and b % 10 == 0:
        return "tens"
    return "regroup" if a % 10 < b % 10 else "tens-and-ones"


def _strategy(p: Problem) -> str | None:
    if p.kind == "add":
        return _add_strategy(p)
    if p.kind == "subtract":
        return _subtract_strategy(p)
    if p.kind == "read-clock":
        return {0: "oclock", 15: "quarter-past", 30: "half-past", 45: "quarter-to"}[p.operands[1]]
    if p.kind == "duration-hours":
        return "past-12" if len(_duration_stops(*p.operands)) == 3 else "same-side"
    if p.kind == "pattern":
        return "down" if p.operands[2] else "up"
    if p.kind == "fraction-of":
        return "half" if p.operands[1] == 2 else "quarter"
    if p.kind == "change":
        return "two-jumps" if len(_change_stops(*p.operands)) == 3 else "one-jump"
    return None


# --- Step 1: nudge ----------------------------------------------------------------


def _nudge(p: Problem) -> str:
    match p.kind:
        case "add":
            a, b = p.operands
            big, small = max(a, b), min(a, b)
            match _add_strategy(p):
                case "count-on":
                    return f"Start at {big}. Count on {small} more."
                case "make-10":
                    return f"Make 10 first. How many more does {big} need to make 10?"
                case "tens":
                    return f"Think in tens: {a // 10} tens and {b // 10} tens."
                case "tens-and-ones":
                    return "Add the tens together. Then add the ones together."
                case _:
                    return "Add the ones first. If they make 10 or more, swap 10 ones for 1 ten."
        case "subtract":
            a, b = p.operands
            match _subtract_strategy(p):
                case "count-back":
                    return f"Start at {a}. Count back {b}."
                case "back-through-10":
                    return f"Go back to 10 first. How many do you take from {a} to get to 10?"
                case "tens":
                    return f"Think in tens: {a // 10} tens take away {b // 10} tens."
                case "tens-and-ones":
                    return "Take away the tens. Then take away the ones."
                case _:
                    return "Are there enough ones to take away? If not, break 1 ten into 10 ones."
        case "missing-addend":
            a, target = p.operands
            return f"Start at {a}. Count up to {target}. How many jumps did you make?"
        case "count":
            return "Touch each one as you count. The last number you say is how many."
        case "number-after":
            return f"Say {p.operands[0]}, then count up one more."
        case "number-before":
            return f"Count back one from {p.operands[0]}."
        case "count-tens":
            return f"In {p.operands[0]}, the digit on the left tells you the tens."
        case "count-ones":
            return f"In {p.operands[0]}, the digit on the right tells you the ones."
        case "compose-number":
            return "Count the tens in tens, then count on the ones."
        case "name-shape":
            return "Count its straight sides, then count its corners. How many of each?"
        case "count-lines":
            kind = "curved" if p.operands[2] else "straight"
            return f"A straight line doesn't bend. A curved line bends. Count only the {kind} ones."
        case "pattern":
            a, b = _known_pair(p)
            change = "go down" if p.operands[2] else "grow"
            return f"How much does it {change} each time? Look at {a} and {b}."
        case "name-parts":
            return "Count the parts. Then check: are they all the same size?"
        case "fraction-of":
            total, parts = p.operands
            if parts == 2:
                return (
                    f"Half means 2 equal groups. Share {total} out, one each, until none are left."
                )
            return f"A quarter means 4 equal groups. Find half of {total}, then half again."
        case "count-sides":
            return (
                "Put your finger on one and count round. Stop when you get back to the first one."
            )
        case "shape-riddle":
            return "Read the clue again. Draw the shape in the air as you read it."
        case "day-after" | "day-before":
            when = "after" if p.kind == "day-after" else "just before"
            day = DAYS[p.operands[0]]
            return f"Say the days of the week in order. Which day do you say {when} {day}?"
        case "read-clock":
            return _CLOCK_NUDGES[p.operands[1]]
        case "duration-hours":
            start, end = p.operands
            return f"Start at {start} o'clock. Count on one hour at a time to {end} o'clock."
        case "change":
            price, paid = p.operands
            return f"Start at KSh {price}. Count up to KSh {paid}. How much did you count up?"
        case "count-money":
            big = max(p.operands)
            return (
                f"Start with the biggest {_money_word(big)}, KSh {big}. Then count on the others."
            )
    return "Let's try it together, one small step at a time."


_CLOCK_NUDGES = {
    0: "The long hand is on 12, so it's an o'clock time. Where is the short hand?",
    15: "The long hand is on 3, so it's quarter past. Which number has the short hand passed?",
    30: "The long hand is on 6, so it's half past. Which number has the short hand passed?",
    45: "The long hand is on 9, so it's quarter to. Which number is the short hand nearly at?",
}


# --- Step 2: picture --------------------------------------------------------------


def _visual(p: Problem) -> Visual | None:
    match p.kind:
        case "add":
            a, b = p.operands
            match _add_strategy(p):
                case "count-on":
                    return Visual("objects", {"first": a, "second": b})
                case "make-10":
                    big, small = max(a, b), min(a, b)
                    return Visual("ten-frame", {"filled": big, "size": 10, "extra": small})
                case _:
                    return Visual(
                        "base-ten",
                        {"a_tens": a // 10, "a_ones": a % 10, "b_tens": b // 10, "b_ones": b % 10},
                    )
        case "subtract":
            a, b = p.operands
            match _subtract_strategy(p):
                case "count-back":
                    return Visual("objects", {"count": a, "take": b})
                case "back-through-10":
                    return Visual("ten-frame", {"filled": a, "size": 10, "take": b})
                case _:
                    return _take_away_blocks(a, b)
        case "missing-addend":
            a, target = p.operands
            return Visual("ten-frame", {"filled": a, "size": target})
        case "count":
            return Visual("objects", {"count": p.operands[0]})
        case "number-after":
            n = p.operands[0]
            return Visual("number-line", {"start": max(0, n - 3), "end": n, "blank": n + 1})
        case "number-before":
            n = p.operands[0]
            return Visual("number-line", {"start": n, "end": n + 3, "blank": n - 1})
        case "count-tens" | "count-ones":
            n = p.operands[0]
            return Visual("base-ten", {"tens": n // 10, "ones": n % 10})
        case "compose-number":
            tens, ones = p.operands
            return Visual("base-ten", {"tens": tens, "ones": ones})
        case "count-money":
            return Visual("coins", {"coins": sorted(p.operands, reverse=True)})
        case "name-shape":
            shape, turn = p.operands
            return Visual("shape", {"shape": shape, "turn": turn, "corners": 1})
        case "count-lines":
            curved, total, ask = p.operands
            return Visual("lines", {"curved": curved, "total": total, "mark": ask})
        case "pattern":
            _, step, down, blank = p.operands
            terms = [n for i, n in enumerate(pattern_terms(p)) if i != blank]
            return Visual("pattern", {"terms": terms, "blank": blank, "step": step, "down": down})
        case "name-parts":
            shape, parts, equal = p.operands
            return Visual(
                "cut-shape", {"shape": shape, "parts": parts, "equal": equal, "numbers": 1}
            )
        case "fraction-of":
            total, parts = p.operands
            return Visual("objects", {"total": total, "parts": parts})
        case "count-sides":
            shape, turn, _ = p.operands
            return Visual("shape", {"shape": shape, "turn": turn, "corners": 1})
        case "shape-riddle":
            return Visual("shape", {"shape": p.operands[0], "turn": 0, "corners": 1})
        case "day-after" | "day-before":
            day = p.operands[0]
            step = 1 if p.kind == "day-after" else -1
            return Visual("week", {"day": day, "blank": (day + step) % 7})
        case "read-clock":
            hour, minute = p.operands
            return Visual("clock", {"hour": hour, "minute": minute, "highlight_hour": 1})
        case "change":
            return Visual("jumps", {"stops": _change_stops(*p.operands)})
        case "duration-hours":
            return Visual("jumps", {"stops": _duration_stops(*p.operands), "oclock": 1})
    return None


def _take_away_blocks(a: int, b: int) -> Visual:
    """Base-ten blocks for `a`, with the tens and ones of `b` crossed out."""
    return Visual(
        "base-ten",
        {"tens": a // 10, "ones": a % 10, "take_tens": b // 10, "take_ones": b % 10},
    )


def _picture_text(p: Problem) -> str:
    match p.kind:
        case "add":
            match _add_strategy(p):
                case "count-on":
                    return "Here are both groups. Count them all together."
                case "make-10":
                    return "Fill the ten-frame first. Then count the dots that are left over."
                case "regroup":
                    return "Put the ones together. Can you make a new ten?"
                case _:
                    return "Look at the tens and the ones. Add each kind together."
        case "subtract":
            match _subtract_strategy(p):
                case "count-back":
                    return "Cross out the ones we take away. Count the ones that are left."
                case "back-through-10":
                    return "Take away the dots outside the full ten first. Then take the rest."
                case "regroup":
                    return "There aren't enough cubes. Break one stick into 10 cubes."
                case _:
                    return "Take away the sticks, then the cubes. Count what is left."
        case "missing-addend":
            return "Count the empty boxes. That's how many more you need."
        case "count":
            return "Point to each one and count."
        case "number-after" | "number-before":
            return "Look at the number line. Which number goes in the empty box?"
        case "count-tens":
            return "Count the long sticks. Each stick is one ten."
        case "count-ones":
            return "Count the small cubes. Each cube is one."
        case "compose-number":
            return "Count the long sticks in tens, then count on the small cubes."
        case "count-money":
            return "Here is the money, biggest first. Count on from the first one."
        case "name-shape":
            if p.operands[0] == 0:
                return "Run your finger round the edge. Can you find a corner or a straight side?"
            if p.operands[0] == 1:
                return "Each dot is a corner. Count the corners, then count the sides."
            return "Each dot is a corner. Count them. Are all the sides the same length?"
        case "count-lines":
            kind = "curved" if p.operands[2] else "straight"
            return f"The {kind} lines are coloured in. Count them."
        case "pattern":
            _, step, down, _ = p.operands
            jump = f"−{step}" if down else f"+{step}"
            return f"Each jump is {jump}. Make the same jump from the number before the empty box."
        case "name-parts":
            return "Each part has a number. How many parts? Are they all the same size?"
        case "fraction-of":
            total, parts = p.operands
            return f"Here are {total}, shared into {parts} equal groups. How many in one group?"
        case "count-sides":
            if p.operands[0] == 0:
                return "Run your finger round the edge. Can you find a corner or a straight side?"
            return "Each dot is a corner. Between two dots is one straight side. Count round once."
        case "shape-riddle":
            return "Here is a shape like the clue. Count its sides and corners. What is it called?"
        case "day-after" | "day-before":
            return "Here are the days of the week in order. Which day goes in the empty box?"
        case "read-clock":
            return "Look at the short hand. It shows the hour."
        case "duration-hours":
            if len(_duration_stops(*p.operands)) == 3:
                return "Jump to 12 o'clock first, then on to the end. Add up the hours."
            return "Count the jumps from the start to the end. Each jump is one hour."
        case "change":
            return "Jump up to the next ten, then jump to the money paid. Add up the jumps."
    return "Look at the picture and try again."


# --- Step 3: worked example -------------------------------------------------------


def _worked_example_hint(problem: Problem, skill: Skill, rng: random.Random) -> Hint:
    example = _example_problem(problem, skill, rng)
    return Hint(
        "worked-example",
        "Here's one I solved. Now you try yours the same way.",
        example=WorkedExample(example, _steps(example)),
    )


_SHAPE_STEPS = {
    0: ("This shape has no corners and no straight sides.", "A round shape is a circle."),
    1: ("Count the corners: 1, 2, 3. It has 3 straight sides.", "3 sides: it's a triangle."),
    2: (
        "Count the corners: 1, 2, 3, 4. It has 4 straight sides.",
        "All 4 sides are the same length, so it's a square.",
    ),
    3: (
        "Count the corners: 1, 2, 3, 4. It has 4 straight sides.",
        "2 sides are long and 2 are short, so it's a rectangle.",
    ),
}
assert all(SHAPES[s] in steps[-1] for s, steps in _SHAPE_STEPS.items())


def _count_sides_steps(p: Problem) -> tuple[str, ...]:
    shape, _, corners = p.operands
    what = "corners" if corners else "straight sides"
    if shape == 0:
        return ("A circle is round all the way.", f"It has 0 {what}.")
    counted = ", ".join(str(n) for n in range(1, SIDES[shape] + 1))
    return (
        "Put your finger on one and count round: " + counted + ".",
        "The next one is the first again, so stop.",
        f"It has {SIDES[shape]} {what}.",
    )


_RIDDLE_NAMES = (
    "Round with no corners: a circle.",
    "3 sides: a triangle.",
    "4 sides, all the same length: a square.",
    "4 sides, 2 long and 2 short: a rectangle.",
    "5 sides: a pentagon.",
    "6 sides: a hexagon.",
)
assert all(SHAPES[s] in step for s, step in enumerate(_RIDDLE_NAMES))


def _example_problem(problem: Problem, skill: Skill, rng: random.Random) -> Problem:
    """A different problem of the same kind, with a different answer.

    A different answer matters: showing "8 + 4 = 12" to a child stuck on "7 + 5"
    would give their answer away. A word answer must not even appear in the example
    ("before Thursday" would hand Thursday to a child stuck on "before Friday").
    """
    for _ in range(200):
        candidate = generate_problem(skill, rng)
        if (
            candidate.kind == problem.kind
            and answer_text(candidate) != answer_text(problem)
            and not (problem.choices and answer_text(problem) in " ".join(_steps(candidate)))
            and _strategy(candidate) == _strategy(problem)
        ):
            return candidate
    raise RuntimeError(f"Could not find a worked example for {problem}")


def _steps(p: Problem) -> tuple[str, ...]:
    match p.kind:
        case "add":
            a, b = p.operands
            big, small = max(a, b), min(a, b)
            match _add_strategy(p):
                case "count-on":
                    counted = ", ".join(str(n) for n in range(big + 1, big + small + 1))
                    return (f"Start at {big}.", f"Count on {small}: {counted}.", _equals(p))
                case "make-10":
                    to_ten = 10 - big
                    return (
                        f"{big} needs {to_ten} more to make 10.",
                        f"Take {to_ten} from {small}. That leaves {small - to_ten}.",
                        f"10 + {small - to_ten} = {p.answer}.",
                        _equals(p),
                    )
                case "tens":
                    tens = a // 10 + b // 10
                    return (f"{a // 10} tens + {b // 10} tens = {tens} tens.", _equals(p))
                case "tens-and-ones":
                    tens, ones = a // 10 + b // 10, a % 10 + b % 10
                    return (
                        f"Tens: {a // 10} + {b // 10} = {tens} tens. That's {tens * 10}.",
                        f"Ones: {a % 10} + {b % 10} = {ones}.",
                        f"{tens * 10} + {ones} = {p.answer}.",
                        _equals(p),
                    )
                case _:
                    ones = a % 10 + b % 10
                    tens = a // 10 + b // 10
                    return (
                        f"Ones: {a % 10} + {b % 10} = {ones}. That's 1 ten and {ones - 10} ones.",
                        f"Tens: {a // 10} + {b // 10} = {tens}, plus the new ten is {tens + 1}.",
                        f"{tens + 1} tens and {ones - 10} ones is {p.answer}.",
                        _equals(p),
                    )
        case "subtract":
            a, b = p.operands
            match _subtract_strategy(p):
                case "count-back":
                    counted = ", ".join(str(n) for n in range(a - 1, a - b - 1, -1))
                    return (f"Start at {a}.", f"Count back {b}: {counted}.", _equals(p))
                case "back-through-10":
                    to_ten = a - 10
                    rest = b - to_ten
                    return (
                        f"Take {to_ten} from {a} to get to 10.",
                        f"We need to take {b} in all, so {rest} more to take.",
                        f"10 − {rest} = {p.answer}.",
                        _equals(p),
                    )
                case "tens":
                    tens = a // 10 - b // 10
                    return (f"{a // 10} tens − {b // 10} tens = {tens} tens.", _equals(p))
                case "tens-and-ones":
                    tens, ones = a // 10 - b // 10, a % 10 - b % 10
                    return (
                        f"Tens: {a // 10} − {b // 10} = {tens} tens. That's {tens * 10}.",
                        f"Ones: {a % 10} − {b % 10} = {ones}.",
                        f"{tens * 10} + {ones} = {p.answer}.",
                        _equals(p),
                    )
                case _:
                    tens, ones = a // 10 - 1, a % 10 + 10
                    return (
                        f"Only {a % 10} ones, and we need to take {b % 10}. Not enough!",
                        f"Break 1 ten into 10 ones: {tens} tens and {ones} ones.",
                        f"Ones: {ones} − {b % 10} = {ones - b % 10}.",
                        f"Tens: {tens} − {b // 10} = {tens - b // 10}.",
                        f"{tens - b // 10} tens and {ones - b % 10} ones is {p.answer}.",
                        _equals(p),
                    )
        case "missing-addend":
            a, target = p.operands
            counted = ", ".join(str(n) for n in range(a + 1, target + 1))
            return (
                f"Start at {a}.",
                f"Count up to {target}: {counted}.",
                f"That's {p.answer} jumps, so {a} + {p.answer} = {target}.",
            )
        case "count":
            n = p.operands[0]
            counted = ", ".join(str(i) for i in range(1, n + 1))
            return (f"Touch each one and count: {counted}.", f"The last number is {n}.")
        case "number-after":
            n = p.operands[0]
            return (f"Count up: {n}, {n + 1}.", f"So {n + 1} comes after {n}.")
        case "number-before":
            n = p.operands[0]
            return (f"Count back: {n}, {n - 1}.", f"So {n - 1} comes before {n}.")
        case "count-tens":
            n = p.operands[0]
            return (f"In {n}, the digit on the left is {n // 10}.", f"So {n} has {n // 10} tens.")
        case "count-ones":
            n = p.operands[0]
            return (f"In {n}, the digit on the right is {n % 10}.", f"So {n} has {n % 10} ones.")
        case "compose-number":
            tens, ones = p.operands
            return (f"{tens} tens is {tens * 10}.", f"{tens * 10} and {ones} ones is {p.answer}.")
        case "count-money":
            return _money_steps(p)
        case "read-clock":
            hour, minute = p.operands
            match minute:
                case 0:
                    return (
                        "The long hand points to 12, so it's an o'clock time.",
                        f"The short hand points to {hour}.",
                        f"So it's {hour} o'clock.",
                    )
                case 15 | 30:
                    name = "quarter past" if minute == 15 else "half past"
                    return (
                        f"The long hand points to {minute // 5}, so it's {name}.",
                        f"The short hand has just passed {hour}.",
                        f"So it's {name} {hour}.",
                    )
                case _:
                    return (
                        "The long hand points to 9, so it's quarter to.",
                        f"The short hand is nearly at {p.answer}.",
                        f"So it's quarter to {p.answer}.",
                    )
        case "change":
            return _change_steps(p)
        case "duration-hours":
            return _duration_steps(p)
        case "name-shape":
            return _SHAPE_STEPS[p.operands[0]]
        case "count-lines":
            curved, total, ask = p.operands
            bent = bin(curved).count("1")
            kind = "curved" if ask else "straight"
            straight = total - bent
            return (
                "Look at each line. Does it bend, or is it straight?",
                f"{bent} {'line bends' if bent == 1 else 'lines bend'} and "
                f"{straight} {'is' if straight == 1 else 'are'} straight.",
                f"There {'is 1' if p.answer == 1 else f'are {p.answer}'} {kind} "
                f"line{'' if p.answer == 1 else 's'}.",
            )
        case "pattern":
            _, step, down, blank = p.operands
            a, b = _known_pair(p)
            before = pattern_terms(p)[blank - 1]
            sign, way = ("−", "down") if down else ("+", "up")
            return (
                f"From {a} to {b} it goes {way} by {step}, every time.",
                f"The number before the empty box is {before}.",
                f"{before} {sign} {step} = {p.answer}. The missing number is {p.answer}.",
            )
        case "name-parts":
            _, parts, equal = p.operands
            count = f"Count the parts: {', '.join(str(n) for n in range(1, parts + 1))}."
            if not equal:
                return (count, "Some parts are bigger than others.", "So they are not equal parts.")
            name = "halves" if parts == 2 else "quarters"
            return (count, "They are all the same size.", f"{parts} equal parts are {name}.")
        case "fraction-of":
            total, parts = p.operands
            half = total // 2
            if parts == 2:
                return (
                    f"Share {total} into 2 equal groups: {half} and {half}.",
                    f"Check: {half} + {half} = {total}.",
                    f"Half of {total} is {half}.",
                )
            return (
                f"Half of {total} is {half}.",
                f"Half of {half} is {half // 2}.",
                f"One quarter of {total} is {half // 2}.",
            )
        case "count-sides":
            return _count_sides_steps(p)
        case "shape-riddle":
            shape = p.operands[0]
            return (SHAPE_CLUES[shape], _RIDDLE_NAMES[shape])
        case "day-after" | "day-before":
            day, answer = DAYS[p.operands[0]], answer_text(p)
            if p.kind == "day-after":
                return (
                    f"Say the days in order: {day}, {answer}.",
                    f"So {answer} comes after {day}.",
                )
            return (f"Say the days in order: {answer}, {day}.", f"So {answer} comes before {day}.")
    return (_equals(p),)


def _money_word(value: int) -> str:
    return "note" if value >= 50 else "coin"


def _money_steps(p: Problem) -> tuple[str, ...]:
    """Start with the biggest, then count on each value in turn: "Count on 2 KSh 1 coins: 16, 17."""
    first, *rest = sorted(p.operands, reverse=True)
    steps, total = [f"Start with the biggest {_money_word(first)}: KSh {first}."], first
    for value in sorted(set(rest), reverse=True):
        n = rest.count(value)
        totals = [total + value * i for i in range(1, n + 1)]
        total = totals[-1]
        if n == 1:
            steps.append(f"Count on KSh {value}: that makes KSh {total}.")
        else:
            counted = ", ".join(str(t) for t in totals)
            steps.append(f"Count on {n} KSh {value} {_money_word(value)}s: {counted}.")
    return (*steps, f"So there are {p.answer} shillings altogether.")


def _change_stops(price: int, paid: int) -> list[int]:
    """Count up from the price to the next ten (if it isn't already one), then to the money paid."""
    next_ten = -(-price // 10) * 10
    return [price, next_ten, paid] if price < next_ten < paid else [price, paid]


def _change_steps(p: Problem) -> tuple[str, ...]:
    price, paid = p.operands
    stops = _change_stops(price, paid)
    jumps = [b - a for a, b in zip(stops, stops[1:], strict=False)]
    steps = [f"Start at KSh {price}."]
    steps += [f"Count up {j} to KSh {to}." for j, to in zip(jumps, stops[1:], strict=True)]
    if len(jumps) > 1:
        steps.append(f"{' + '.join(map(str, jumps))} = {p.answer}.")
    return (*steps, f"So the change is KSh {p.answer}.")


def _duration_stops(start: int, end: int) -> list[int]:
    """From the start to the end time, stopping at 12 o'clock when the time goes past it."""
    return [start, 12, end] if end < start else [start, end]


def _hours(n: int) -> str:
    return f"{n} hour" if n == 1 else f"{n} hours"


def _duration_steps(p: Problem) -> tuple[str, ...]:
    stops = _duration_stops(*p.operands)
    jumps = [(b - a) % 12 for a, b in zip(stops, stops[1:], strict=False)]
    steps = [f"Start at {stops[0]} o'clock."]
    steps += [
        f"Count on {_hours(j)} to {to} o'clock." for j, to in zip(jumps, stops[1:], strict=True)
    ]
    if len(jumps) > 1:
        steps.append(f"{' + '.join(map(str, jumps))} = {p.answer}.")
    return (*steps, f"So it's {_hours(p.answer)}.")


def _equals(p: Problem) -> str:
    return f"So {p.question.replace('?', str(p.answer))}."


def _known_pair(p: Problem) -> tuple[int, int]:
    """Two numbers next to each other in a pattern, neither of them the missing one."""
    terms, blank = pattern_terms(p), p.operands[3]
    i = next(i for i in range(len(terms) - 1) if blank not in (i, i + 1))
    return terms[i], terms[i + 1]
