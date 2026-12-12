"""How hard a problem is within its skill (PR-34), so practice can step up.

Every problem is tagged from what it is, so every generator in services/problems.py
is covered without each one saying it:

- `size`: its biggest number against the skill's range (small, medium, large), or
  None when its numbers aren't amounts (shapes, days, clocks, lines, parts).
- `regrouping`: an adding sum whose ones make 10 or more, or a take-away sum with
  too few ones (carrying, borrowing, or bridging through 10).
- `form`: what the child reads: a `picture`, plain `symbols` ("7 + 5 = ?") or `words`.

`level` (1 easy, 2, 3 hard) steps with size. Within a skill, regrouping and form
mostly don't change (each skill is about one of them), so size is what steps.
A lesson aims at the level the learner's latest first tries earn (`target_level`):
a right answer steps up, a wrong one goes back to easy. The mastery rule is unchanged.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Literal

from services.mastery import FirstAnswer
from services.problems import Problem, generate_problem, pattern_terms
from services.skill_map import Skill

Size = Literal["small", "medium", "large"]
Form = Literal["picture", "symbols", "words"]

# Kinds whose problem shows a picture to read (ProblemVisual.vue draws them).
PICTURE_KINDS = frozenset(
    {"count", "count-money", "name-shape", "count-sides", "name-parts", "count-lines",
     "read-clock"}
)  # fmt: skip
# Kinds whose numbers name things, not amounts: a shape, a day, a clock hand, a place.
NOT_AMOUNTS = frozenset(
    {"name-shape", "count-sides", "shape-riddle", "name-parts", "count-lines", "day-after",
     "day-before", "read-clock", "duration-hours"}
)  # fmt: skip
CANDIDATES = 20  # problems drawn to find one at the level aimed for (each takes microseconds)


@dataclass(frozen=True)
class Difficulty:
    size: Size | None
    regrouping: bool
    form: Form

    @property
    def level(self) -> int:
        return {"small": 1, "medium": 2, "large": 3, None: 2}[self.size]


def _numbers(p: Problem) -> list[int]:
    if p.kind == "pattern":
        return pattern_terms(p)
    if p.kind == "count-money":
        return [p.answer]  # the total, not each coin
    if p.kind == "missing-addend":
        return [p.operands[0], p.answer]  # not the total, which is the same every time
    return [*p.operands, p.answer]


def _regrouping(p: Problem) -> bool:
    """Sums and word problems alike. Within 10, 7 + 3 is making ten and 10 − 3 is
    taking from ten, not regrouping: that needs a ten to cross."""
    if p.kind not in ("add", "subtract") or len(p.operands) != 2:
        return False
    a, b = p.operands
    if p.kind == "add":
        return a % 10 + b % 10 >= 10 and a + b > 10
    return a % 10 < b % 10 and a > 10


def difficulty(p: Problem, skill: Skill) -> Difficulty:
    size: Size | None = None
    if p.kind not in NOT_AMOUNTS:
        lo, hi = skill.numbers.min, skill.numbers.max
        share = (max(_numbers(p)) - lo) / max(1, hi - lo)
        size = "small" if share <= 1 / 3 else "medium" if share <= 2 / 3 else "large"
    if p.kind in PICTURE_KINDS:
        form: Form = "picture"
    else:
        form = "words" if any(c.isalpha() for c in p.question) else "symbols"
    return Difficulty(size, _regrouping(p), form)


def target_level(first_answers: list[FirstAnswer]) -> int:
    """1 after a wrong first try (or none yet), 2 after one or two right in a row,
    3 after three or more."""
    streak = 0
    for answer in sorted(first_answers, key=lambda a: a.answered_at, reverse=True):
        if not answer.correct:
            break
        streak += 1
    return 1 if streak == 0 else 2 if streak < 3 else 3


def problem_at(skill: Skill, level: int, rng: random.Random | None = None) -> Problem:
    """A new problem for `skill` as near `level` as a few draws allow."""
    rng = rng or random.Random()
    best = None
    for _ in range(CANDIDATES):
        p = generate_problem(skill, rng)
        gap = abs(difficulty(p, skill).level - level)
        if best is None or gap < best[0]:
            best = (gap, p)
        if gap == 0:
            break
    return best[1]
