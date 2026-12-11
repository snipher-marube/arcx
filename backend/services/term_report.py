"""The numbers in a class's term report: time practised and the pre/post change.

The router (routers/classes.py) puts them together with mastery and mistakes from the
class overview, so the report always matches what teachers see elsewhere.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from services.assessment import SUBTASKS, SubtaskScore

# A longer gap between two answers is a break, not practice, and isn't counted.
BREAK = timedelta(minutes=5)


@dataclass(frozen=True)
class SubtaskChange:
    subtask: str
    learners: int  # learners with a finished pre and post on the same questions
    pre_percent: int
    post_percent: int


def practice_minutes(answer_times: Iterable[str]) -> int:
    """Minutes spent answering: the time between answers, leaving out breaks."""
    times = sorted(datetime.fromisoformat(t) for t in answer_times)
    spent = sum(
        (b - a for a, b in zip(times, times[1:], strict=False) if b - a <= BREAK),
        timedelta(),
    )
    return round(spent / timedelta(minutes=1))


def subtask_change(
    pairs: list[tuple[list[SubtaskScore], list[SubtaskScore]]],
) -> list[SubtaskChange]:
    """Each subtask's percent correct before and after, over learners who did both."""
    changes = []
    for subtask in SUBTASKS:
        pre = [s for p, _ in pairs for s in p if s.subtask == subtask]
        post = [s for _, q in pairs for s in q if s.subtask == subtask]
        if not pre or not post:
            continue
        changes.append(SubtaskChange(subtask, len(pre), _percent(pre), _percent(post)))
    return changes


def _percent(scores: list[SubtaskScore]) -> int:
    total = sum(s.total for s in scores)
    return round(100 * sum(s.correct for s in scores) / total) if total else 0
