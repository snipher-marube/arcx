"""The term assessment's item bank (backend/assessment/items.yaml) and its scoring.

The bank is fixed and versioned, so a learner's pre and post scores in a term are on
the same questions. Answers are worked out here from each item, never typed into the
file. Loading fails if any item is malformed, so a bad edit stops the app at start-up
instead of marking children wrong.

Assessment answers never count towards mastery or practice: they live in their own
tables (services/assessment_store.py), which the mastery rule never reads.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import yaml

BANK_PATH = Path(__file__).resolve().parent.parent / "assessment" / "items.yaml"
SUBTASKS = (
    "number-identification",
    "quantity-discrimination",
    "missing-number",
    "addition",
    "subtraction",
)


@dataclass(frozen=True)
class Item:
    subtask: str
    values: tuple[int | None, ...]  # what the screen shows; None is the gap in a pattern
    choices: tuple[int, ...]  # numbers to tap; empty when the child types the answer
    answer: int


@dataclass(frozen=True)
class Bank:
    version: int
    grades: dict[int, tuple[Item, ...]]  # each grade's items, in the order they are asked


@dataclass(frozen=True)
class SubtaskScore:
    subtask: str
    correct: int
    answered: int
    total: int


class BankError(Exception):
    pass


def _item(subtask: str, raw: object) -> Item:
    if subtask == "number-identification":
        if not isinstance(raw, dict) or set(raw) != {"number", "choices"}:
            raise BankError("needs {number, choices}")
        number, choices = raw["number"], tuple(raw["choices"])
        if number not in choices or len(set(choices)) != len(choices) or len(choices) < 2:
            raise BankError("the choices must be different and include the number")
        return Item(subtask, (number,), choices, number)

    values = tuple(raw) if isinstance(raw, list) else ()
    if any(v is not None and (not isinstance(v, int) or v < 0) for v in values):
        raise BankError("numbers must be whole numbers, 0 or more")
    if subtask == "missing-number":
        if len(values) < 3 or values.count(None) != 1:
            raise BankError("needs 3 or more numbers with one gap (null)")
        gap = values.index(None)
        known = [(i, v) for i, v in enumerate(values) if v is not None]
        (i0, v0), (i1, v1) = known[0], known[1]
        step, rest = divmod(v1 - v0, i1 - i0)
        if rest or step == 0 or any(v != v0 + (i - i0) * step for i, v in known):
            raise BankError("must count on or back by the same step")
        answer = v0 + (gap - i0) * step
        if answer < 0:
            raise BankError("the gap can't be below 0")
        return Item(subtask, values, (), answer)

    if len(values) != 2 or None in values:
        raise BankError("needs two numbers")
    a, b = values
    if subtask == "quantity-discrimination":
        if a == b:
            raise BankError("the two numbers must be different")
        return Item(subtask, values, values, max(a, b))
    if subtask == "addition":
        return Item(subtask, values, (), a + b)
    if a < b:
        raise BankError("can't take away more than there is")
    return Item(subtask, values, (), a - b)


def load_bank(path: Path = BANK_PATH) -> Bank:
    data = yaml.safe_load(path.read_text())
    version = data.get("version")
    if not isinstance(version, int) or version < 1:
        raise BankError(f"{path.name}: needs a version number")
    grades = {}
    for grade, subtasks in (data.get("grades") or {}).items():
        if set(subtasks) != set(SUBTASKS):
            raise BankError(f"{path.name}: grade {grade} needs exactly the subtasks {SUBTASKS}")
        items = []
        for subtask in SUBTASKS:
            if not subtasks[subtask]:
                raise BankError(f"{path.name}: grade {grade} {subtask} has no items")
            for n, raw in enumerate(subtasks[subtask], 1):
                try:
                    items.append(_item(subtask, raw))
                except BankError as e:
                    raise BankError(f"{path.name}: grade {grade} {subtask} item {n}: {e}") from None
        grades[int(grade)] = tuple(items)
    if not grades:
        raise BankError(f"{path.name}: has no grades")
    return Bank(version, grades)


BANK = load_bank()  # fails at start-up if the file is malformed


def score(items: Iterable[tuple[str, bool | None]]) -> list[SubtaskScore]:
    """Per-subtask scores from (subtask, correct) pairs; None is not answered (wrong)."""
    items = list(items)
    return [
        SubtaskScore(
            subtask,
            correct=sum(1 for s, c in items if s == subtask and c),
            answered=sum(1 for s, c in items if s == subtask and c is not None),
            total=sum(1 for s, _ in items if s == subtask),
        )
        for subtask in SUBTASKS
        if any(s == subtask for s, _ in items)
    ]
