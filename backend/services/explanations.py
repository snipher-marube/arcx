"""Explain it another way: the same problem, taught with a second method.

The first hint teaches one method ("Make 10 first"). A child who is still stuck
gets a different way in, with the problem's own numbers: count on from the
bigger number, count up for a take-away, jump in tens then ones, and so on.

Written in code, not by the AI model. On qwen2.5:1.5b, AI explanations nearly
always worked out the answer, and some had wrong maths (see docs/PEDAGOGY.md).
These only ever show the problem's own numbers and their tens and ones, never a
worked-out result, so they can't give the answer away.
"""

from __future__ import annotations

from services.hints import strategy
from services.problems import Problem, is_story, sum_text


def can_explain(problem: Problem) -> bool:
    """Adding and take-away sums, as plain sums or word problems."""
    return sum_text(problem) is not None


def explanation(problem: Problem) -> str | None:
    """Another way to work out the problem, different from the first hint. None if none."""
    if not can_explain(problem):
        return None
    a, b = problem.operands
    intro = f"The story is the sum {sum_text(problem)}. " if is_story(problem) else ""
    return intro + "Here's another way. " + _another_way(problem.kind, strategy(problem), a, b)


def _another_way(kind: str, method: str | None, a: int, b: int) -> str:
    big, small = max(a, b), min(a, b)
    match kind, method:
        # Adding. Each is a different method from the one the first hint teaches.
        case "add", "count-on":
            return (
                f"Put {a} things in one group and {b} things in another group. "
                "Push them together and count them all, one by one."
            )
        case "add", "make-10":
            return f"Start at {big}. Count on {small} more, one jump at a time."
        case "add", "tens":
            return f"Start at {a}. Jump on in tens, {b // 10} times: one jump for each ten in {b}."
        case "add", "tens-and-ones" | "regroup":
            return _two_jumps("Jump", "jump on", "count on", a, b)
        # Taking away.
        case "subtract", "count-back":
            return (
                f"Put out {a} things. Take {b} of them away, one at a time. "
                "Count the ones that are left."
            )
        case "subtract", "back-through-10":
            return f"Start at {b}. Count up to {a}. How many jumps did you make?"
        case "subtract", "tens":
            return (
                f"Start at {a}. Jump back in tens, {b // 10} times: one jump for each ten in {b}."
            )
        case "subtract", "tens-and-ones" | "regroup":
            return _two_jumps("Jump back", "jump back", "count back", a, b)
    raise ValueError(f"No other way written for a {kind!r} problem using {method!r}")


def _two_jumps(title: str, jump: str, count: str, a: int, b: int) -> str:
    tens, ones = divmod(b, 10)
    tens_text = "1 ten" if tens == 1 else f"{tens} tens"
    if ones == 0:  # 52 − 20: just the tens
        return f"Start at {a} and {jump} {tens_text}, one ten at a time."
    return (
        f"{title} in two steps. Start at {a} and {jump} {tens_text}. "
        f"Then {count} {ones} more, one at a time."
    )
