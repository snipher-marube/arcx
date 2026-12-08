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
from services.messages import msg, names
from services.problems import (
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
    return msg("hint.story", sum=sum_text(p)) if is_story(p) else ""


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
                    return msg("hint.nudge.count-on", big=big, small=small)
                case "make-10":
                    return msg("hint.nudge.make-10", big=big)
                case "tens":
                    return msg("hint.nudge.add-tens", a=a // 10, b=b // 10)
                case "tens-and-ones":
                    return msg("hint.nudge.add-tens-and-ones")
                case _:
                    return msg("hint.nudge.add-regroup")
        case "subtract":
            a, b = p.operands
            match _subtract_strategy(p):
                case "count-back":
                    return msg("hint.nudge.count-back", a=a, b=b)
                case "back-through-10":
                    return msg("hint.nudge.back-through-10", a=a)
                case "tens":
                    return msg("hint.nudge.subtract-tens", a=a // 10, b=b // 10)
                case "tens-and-ones":
                    return msg("hint.nudge.subtract-tens-and-ones")
                case _:
                    return msg("hint.nudge.subtract-regroup")
        case "missing-addend":
            a, target = p.operands
            return msg("hint.nudge.missing-addend", a=a, target=target)
        case "count":
            return msg("hint.nudge.count")
        case "number-after":
            return msg("hint.nudge.number-after", n=p.operands[0])
        case "number-before":
            return msg("hint.nudge.number-before", n=p.operands[0])
        case "count-tens":
            return msg("hint.nudge.count-tens", n=p.operands[0])
        case "count-ones":
            return msg("hint.nudge.count-ones", n=p.operands[0])
        case "compose-number":
            return msg("hint.nudge.compose-number")
        case "name-shape":
            return msg("hint.nudge.name-shape")
        case "count-lines":
            return msg("hint.nudge.count-curved" if p.operands[2] else "hint.nudge.count-straight")
        case "pattern":
            a, b = _known_pair(p)
            return msg(
                "hint.nudge.pattern-down" if p.operands[2] else "hint.nudge.pattern-up", a=a, b=b
            )
        case "name-parts":
            return msg("hint.nudge.name-parts")
        case "fraction-of":
            total, parts = p.operands
            return msg("hint.nudge.half-of" if parts == 2 else "hint.nudge.quarter-of", total=total)
        case "count-sides":
            return msg("hint.nudge.count-sides")
        case "shape-riddle":
            return msg("hint.nudge.shape-riddle")
        case "day-after" | "day-before":
            return msg(f"hint.nudge.{p.kind}", day=names("days")[p.operands[0]])
        case "read-clock":
            return msg(f"hint.nudge.clock.{p.operands[1]}")
        case "duration-hours":
            start, end = p.operands
            return msg("hint.nudge.duration-hours", start=start, end=end)
        case "change":
            price, paid = p.operands
            return msg("hint.nudge.change", price=price, paid=paid)
        case "count-money":
            big = max(p.operands)
            return msg(f"hint.nudge.count-money-{_money_word(big)}", big=big)
    return msg("hint.nudge.fallback")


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
                    return msg("hint.picture.count-on")
                case "make-10":
                    return msg("hint.picture.make-10")
                case "regroup":
                    return msg("hint.picture.add-regroup")
                case _:
                    return msg("hint.picture.add-other")
        case "subtract":
            match _subtract_strategy(p):
                case "count-back":
                    return msg("hint.picture.count-back")
                case "back-through-10":
                    return msg("hint.picture.back-through-10")
                case "regroup":
                    return msg("hint.picture.subtract-regroup")
                case _:
                    return msg("hint.picture.subtract-other")
        case "missing-addend":
            return msg("hint.picture.missing-addend")
        case "count":
            return msg("hint.picture.count")
        case "number-after" | "number-before":
            return msg("hint.picture.number-line")
        case "count-tens":
            return msg("hint.picture.count-tens")
        case "count-ones":
            return msg("hint.picture.count-ones")
        case "compose-number":
            return msg("hint.picture.compose-number")
        case "count-money":
            return msg("hint.picture.count-money")
        case "name-shape":
            if p.operands[0] == 0:
                return msg("hint.picture.round-shape")
            if p.operands[0] == 1:
                return msg("hint.picture.triangle")
            return msg("hint.picture.four-sides")
        case "count-lines":
            return msg(
                "hint.picture.count-curved" if p.operands[2] else "hint.picture.count-straight"
            )
        case "pattern":
            _, step, down, _ = p.operands
            jump = f"−{step}" if down else f"+{step}"
            return msg("hint.picture.pattern", jump=jump)
        case "name-parts":
            return msg("hint.picture.name-parts")
        case "fraction-of":
            total, parts = p.operands
            return msg("hint.picture.fraction-of", total=total, parts=parts)
        case "count-sides":
            if p.operands[0] == 0:
                return msg("hint.picture.round-shape")
            return msg("hint.picture.count-sides")
        case "shape-riddle":
            return msg("hint.picture.shape-riddle")
        case "day-after" | "day-before":
            return msg("hint.picture.week")
        case "read-clock":
            return msg("hint.picture.read-clock")
        case "duration-hours":
            if len(_duration_stops(*p.operands)) == 3:
                return msg("hint.picture.duration-past-12")
            return msg("hint.picture.duration")
        case "change":
            return msg("hint.picture.change")
    return msg("hint.picture.fallback")


# --- Step 3: worked example -------------------------------------------------------


def _worked_example_hint(problem: Problem, skill: Skill, rng: random.Random) -> Hint:
    example = _example_problem(problem, skill, rng)
    return Hint(
        "worked-example",
        msg("hint.example"),
        example=WorkedExample(example, _steps(example)),
    )


# The last step names the shape (checked here for English).
assert all(SHAPES[s] in names(f"hint.steps.name-shape.{s}", "en")[-1] for s in range(4))


def _count_sides_steps(p: Problem) -> tuple[str, ...]:
    shape, _, corners = p.operands
    if shape == 0:
        what = "hint.steps.circle-corners" if corners else "hint.steps.circle-sides"
        return (msg("hint.steps.circle-round"), msg(what))
    counted = ", ".join(str(n) for n in range(1, SIDES[shape] + 1))
    return (
        msg("hint.steps.count-round", counted=counted),
        msg("hint.steps.stop-at-first"),
        msg("hint.steps.has-corners" if corners else "hint.steps.has-sides", n=SIDES[shape]),
    )


assert all(SHAPES[s] in step for s, step in enumerate(names("hint.steps.riddle-names", "en")))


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
                    return (
                        msg("hint.steps.start-at", n=big),
                        msg("hint.steps.count-on", n=small, counted=counted),
                        _equals(p),
                    )
                case "make-10":
                    to_ten = 10 - big
                    return (
                        msg("hint.steps.needs-to-10", big=big, to_ten=to_ten),
                        msg(
                            "hint.steps.take-from", to_ten=to_ten, small=small, left=small - to_ten
                        ),
                        f"10 + {small - to_ten} = {p.answer}.",
                        _equals(p),
                    )
                case "tens":
                    tens = a // 10 + b // 10
                    return (msg("hint.steps.tens-sum", a=a // 10, b=b // 10, tens=tens), _equals(p))
                case "tens-and-ones":
                    tens, ones = a // 10 + b // 10, a % 10 + b % 10
                    return (
                        msg(
                            "hint.steps.tens-line", a=a // 10, b=b // 10, tens=tens, value=tens * 10
                        ),
                        msg("hint.steps.ones-line", a=a % 10, b=b % 10, ones=ones),
                        f"{tens * 10} + {ones} = {p.answer}.",
                        _equals(p),
                    )
                case _:
                    ones = a % 10 + b % 10
                    tens = a // 10 + b // 10
                    return (
                        msg("hint.steps.new-ten", a=a % 10, b=b % 10, ones=ones, left=ones - 10),
                        msg(
                            "hint.steps.tens-plus-new",
                            a=a // 10,
                            b=b // 10,
                            tens=tens,
                            more=tens + 1,
                        ),
                        msg(
                            "hint.steps.tens-and-ones-is",
                            tens=tens + 1,
                            ones=ones - 10,
                            answer=p.answer,
                        ),
                        _equals(p),
                    )
        case "subtract":
            a, b = p.operands
            match _subtract_strategy(p):
                case "count-back":
                    counted = ", ".join(str(n) for n in range(a - 1, a - b - 1, -1))
                    return (
                        msg("hint.steps.start-at", n=a),
                        msg("hint.steps.count-back", n=b, counted=counted),
                        _equals(p),
                    )
                case "back-through-10":
                    to_ten = a - 10
                    rest = b - to_ten
                    return (
                        msg("hint.steps.take-to-10", to_ten=to_ten, a=a),
                        msg("hint.steps.take-in-all", b=b, rest=rest),
                        f"10 − {rest} = {p.answer}.",
                        _equals(p),
                    )
                case "tens":
                    tens = a // 10 - b // 10
                    return (
                        msg("hint.steps.tens-minus", a=a // 10, b=b // 10, tens=tens),
                        _equals(p),
                    )
                case "tens-and-ones":
                    tens, ones = a // 10 - b // 10, a % 10 - b % 10
                    return (
                        msg(
                            "hint.steps.tens-minus-line",
                            a=a // 10,
                            b=b // 10,
                            tens=tens,
                            value=tens * 10,
                        ),
                        msg("hint.steps.ones-minus-line", a=a % 10, b=b % 10, ones=ones),
                        f"{tens * 10} + {ones} = {p.answer}.",
                        _equals(p),
                    )
                case _:
                    tens, ones = a // 10 - 1, a % 10 + 10
                    return (
                        msg("hint.steps.not-enough", have=a % 10, need=b % 10),
                        msg("hint.steps.break-ten", tens=tens, ones=ones),
                        msg("hint.steps.ones-minus-line", a=ones, b=b % 10, ones=ones - b % 10),
                        msg("hint.steps.tens-minus-plain", a=tens, b=b // 10, tens=tens - b // 10),
                        msg(
                            "hint.steps.tens-and-ones-is",
                            tens=tens - b // 10,
                            ones=ones - b % 10,
                            answer=p.answer,
                        ),
                        _equals(p),
                    )
        case "missing-addend":
            a, target = p.operands
            counted = ", ".join(str(n) for n in range(a + 1, target + 1))
            return (
                msg("hint.steps.start-at", n=a),
                msg("hint.steps.count-up-to", target=target, counted=counted),
                msg("hint.steps.jumps-so", answer=p.answer, a=a, target=target),
            )
        case "count":
            n = p.operands[0]
            counted = ", ".join(str(i) for i in range(1, n + 1))
            return (
                msg("hint.steps.touch-count", counted=counted),
                msg("hint.steps.last-number", n=n),
            )
        case "number-after":
            n = p.operands[0]
            return (
                msg("hint.steps.count-up-pair", n=n, next=n + 1),
                msg("hint.steps.comes-after", n=n, next=n + 1),
            )
        case "number-before":
            n = p.operands[0]
            return (
                msg("hint.steps.count-back-pair", n=n, prev=n - 1),
                msg("hint.steps.comes-before", n=n, prev=n - 1),
            )
        case "count-tens":
            n = p.operands[0]
            return (
                msg("hint.steps.left-digit", n=n, digit=n // 10),
                msg("hint.steps.has-tens", n=n, digit=n // 10),
            )
        case "count-ones":
            n = p.operands[0]
            return (
                msg("hint.steps.right-digit", n=n, digit=n % 10),
                msg("hint.steps.has-ones", n=n, digit=n % 10),
            )
        case "compose-number":
            tens, ones = p.operands
            return (
                msg("hint.steps.tens-is", tens=tens, value=tens * 10),
                msg("hint.steps.and-ones-is", value=tens * 10, ones=ones, answer=p.answer),
            )
        case "count-money":
            return _money_steps(p)
        case "read-clock":
            hour, minute = p.operands
            match minute:
                case 0:
                    return (
                        msg("hint.steps.clock.oclock-long"),
                        msg("hint.steps.clock.oclock-short", hour=hour),
                        msg("hint.steps.clock.oclock-so", hour=hour),
                    )
                case 15 | 30:
                    return (
                        msg(f"hint.steps.clock.past-long-{minute}"),
                        msg("hint.steps.clock.past-short", hour=hour),
                        msg(f"hint.steps.clock.past-so-{minute}", hour=hour),
                    )
                case _:
                    return (
                        msg("hint.steps.clock.to-long"),
                        msg("hint.steps.clock.to-short", hour=p.answer),
                        msg("hint.steps.clock.to-so", hour=p.answer),
                    )
        case "change":
            return _change_steps(p)
        case "duration-hours":
            return _duration_steps(p)
        case "name-shape":
            return names(f"hint.steps.name-shape.{p.operands[0]}")
        case "count-lines":
            curved, total, ask = p.operands
            bent = bin(curved).count("1")
            there = "hint.steps.there-curved" if ask else "hint.steps.there-straight"
            return (
                msg("hint.steps.lines-look"),
                msg(
                    "hint.steps.lines-both",
                    bend=msg("hint.steps.lines-bend", count=bent),
                    straight=msg("hint.steps.lines-straight", count=total - bent),
                ),
                msg(there, count=p.answer),
            )
        case "pattern":
            _, step, down, blank = p.operands
            a, b = _known_pair(p)
            before = pattern_terms(p)[blank - 1]
            sign = "−" if down else "+"
            return (
                msg(
                    "hint.steps.pattern-down" if down else "hint.steps.pattern-up",
                    a=a,
                    b=b,
                    step=step,
                ),
                msg("hint.steps.pattern-before", before=before),
                msg(
                    "hint.steps.pattern-missing",
                    sum=f"{before} {sign} {step} = {p.answer}",
                    answer=p.answer,
                ),
            )
        case "name-parts":
            _, parts, equal = p.operands
            count = msg(
                "hint.steps.count-parts", counted=", ".join(str(n) for n in range(1, parts + 1))
            )
            if not equal:
                return (count, msg("hint.steps.parts-bigger"), msg("hint.steps.parts-not-equal"))
            name = "hint.steps.parts-halves" if parts == 2 else "hint.steps.parts-quarters"
            return (count, msg("hint.steps.parts-same"), msg(name))
        case "fraction-of":
            total, parts = p.operands
            half = total // 2
            if parts == 2:
                return (
                    msg("hint.steps.share-2", total=total, half=half),
                    msg("hint.steps.check-half", total=total, half=half),
                    msg("hint.steps.half-is", total=total, half=half),
                )
            return (
                msg("hint.steps.half-is", total=total, half=half),
                msg("hint.steps.half-is", total=half, half=half // 2),
                msg("hint.steps.quarter-is", total=total, quarter=half // 2),
            )
        case "count-sides":
            return _count_sides_steps(p)
        case "shape-riddle":
            shape = p.operands[0]
            return (names("shape-clues")[shape], names("hint.steps.riddle-names")[shape])
        case "day-after" | "day-before":
            day, answer = names("days")[p.operands[0]], answer_text(p)
            first, second = (day, answer) if p.kind == "day-after" else (answer, day)
            return (
                msg("hint.steps.days-order", first=first, second=second),
                msg(f"hint.steps.{p.kind}", answer=answer, day=day),
            )
    return (_equals(p),)


def _money_word(value: int) -> str:
    return "note" if value >= 50 else "coin"


def _money_steps(p: Problem) -> tuple[str, ...]:
    """Start with the biggest, then count on each value in turn: "Count on 2 KSh 1 coins: 16, 17."""
    first, *rest = sorted(p.operands, reverse=True)
    steps, total = [msg(f"hint.steps.money-first-{_money_word(first)}", value=first)], first
    for value in sorted(set(rest), reverse=True):
        n = rest.count(value)
        totals = [total + value * i for i in range(1, n + 1)]
        total = totals[-1]
        if n == 1:
            steps.append(msg("hint.steps.money-on-one", value=value, total=total))
        else:
            counted = ", ".join(str(t) for t in totals)
            key = f"hint.steps.money-on-{_money_word(value)}s"
            steps.append(msg(key, n=n, value=value, counted=counted))
    return (*steps, msg("hint.steps.money-so", answer=p.answer))


def _change_stops(price: int, paid: int) -> list[int]:
    """Count up from the price to the next ten (if it isn't already one), then to the money paid."""
    next_ten = -(-price // 10) * 10
    return [price, next_ten, paid] if price < next_ten < paid else [price, paid]


def _change_steps(p: Problem) -> tuple[str, ...]:
    price, paid = p.operands
    stops = _change_stops(price, paid)
    jumps = [b - a for a, b in zip(stops, stops[1:], strict=False)]
    steps = [msg("hint.steps.price-start", price=price)]
    steps += [
        msg("hint.steps.count-up-ksh", jump=j, to=to)
        for j, to in zip(jumps, stops[1:], strict=True)
    ]
    if len(jumps) > 1:
        steps.append(f"{' + '.join(map(str, jumps))} = {p.answer}.")
    return (*steps, msg("hint.steps.change-so", answer=p.answer))


def _duration_stops(start: int, end: int) -> list[int]:
    """From the start to the end time, stopping at 12 o'clock when the time goes past it."""
    return [start, 12, end] if end < start else [start, end]


def _hours(n: int) -> str:
    return msg("hint.steps.hours", count=n)


def _duration_steps(p: Problem) -> tuple[str, ...]:
    stops = _duration_stops(*p.operands)
    jumps = [(b - a) % 12 for a, b in zip(stops, stops[1:], strict=False)]
    steps = [msg("hint.steps.hours-start", start=stops[0])]
    steps += [
        msg("hint.steps.hours-on", hours=_hours(j), to=to)
        for j, to in zip(jumps, stops[1:], strict=True)
    ]
    if len(jumps) > 1:
        steps.append(f"{' + '.join(map(str, jumps))} = {p.answer}.")
    return (*steps, msg("hint.steps.hours-so", hours=_hours(p.answer)))


def _equals(p: Problem) -> str:
    return msg("hint.steps.so", sum=p.question.replace("?", str(p.answer)))


def _known_pair(p: Problem) -> tuple[int, int]:
    """Two numbers next to each other in a pattern, neither of them the missing one."""
    terms, blank = pattern_terms(p), p.operands[3]
    i = next(i for i in range(len(terms) - 1) if blank not in (i, i + 1))
    return terms[i], terms[i + 1]
