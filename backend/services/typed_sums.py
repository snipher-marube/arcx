"""Explain a sum a child types in "Ask a question", in code: instant and always right.

The lesson hints' worked examples (services/hints.py) explain adding and take-away
the way lessons teach it: count on, make 10, back through 10, tens and ones. Each
method fits the numbers a lesson would ask, so they're used only for sums shaped
like those. Any other adding or take-away sum gets its answer, worked out here.
Anything else (like 3 × 4) isn't a typed sum: None, and the AI model is asked.
"""

from __future__ import annotations

import re

from services.hints import worked_steps
from services.problems import Problem

MAX_NUMBER = 1000  # the biggest numbers in Grades 1-3
_SUM = re.compile(r"^\s*(\d{1,4})\s*([+\-−])\s*(\d{1,4})\s*$")


def explain_typed_sum(expression: str) -> str | None:
    """Steps for "7 + 5" or "20 - 8", or None if it isn't one adding or take-away."""
    match = _SUM.match(expression)
    if match is None:
        return None
    a, sign, b = int(match[1]), match[2], int(match[3])
    if a > MAX_NUMBER or b > MAX_NUMBER:
        return None
    if sign == "+":
        problem = Problem("ask", "add", f"{a} + {b} = ?", (a, b), a + b)
        if _taught_like_a_lesson(problem):
            return "\n".join(worked_steps(problem))
        return f"{a} + {b} = {a + b}."
    if b > a:
        return f"We can't take away {b} from {a}: {b} is more than {a}. Try {b} - {a}!"
    problem = Problem("ask", "subtract", f"{a} - {b} = ?", (a, b), a - b)
    if _taught_like_a_lesson(problem):
        return "\n".join(worked_steps(problem))
    return f"{a} - {b} = {a - b}."


def _taught_like_a_lesson(p: Problem) -> bool:
    """True if the numbers fit a lesson skill, so the lesson's method fits them."""
    a, b = p.operands
    if min(a, b) < 1:
        return False
    if p.kind == "add":
        if a < 10 and b < 10:
            return True  # count on, or make 10
        return 10 <= a < 100 and 10 <= b < 100 and a + b <= 100  # tens and ones
    if a <= 10:
        return True  # count back
    if a < 20 and b < 10:
        return b > a % 10  # back through 10 (13 - 5), not 15 - 3
    return 10 <= b <= a < 100  # tens and ones
