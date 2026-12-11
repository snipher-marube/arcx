"""How much the hub is used: practice sessions and minutes, per class per week.

Computed on the hub from answer times; nothing leaves it. A **session** is a learner's
run of answers with no break longer than BREAK, and its minutes are the time between
its first and last answer: the same rule as the term report's minutes.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

# A longer gap between two answers is a break, not practice.
BREAK = timedelta(minutes=5)


@dataclass(frozen=True)
class Session:
    start: datetime
    length: timedelta


@dataclass(frozen=True)
class WeekUsage:
    week: date  # the Monday it starts on, local time
    minutes: int
    sessions: int
    learners: int  # learners who answered at least once


def sessions(answer_times: Iterable[str]) -> list[Session]:
    """A learner's answers, split into sessions at every break."""
    found: list[Session] = []
    start = last = None
    for t in sorted(datetime.fromisoformat(t) for t in answer_times):
        if last is None or t - last > BREAK:
            if start is not None:
                found.append(Session(start, last - start))
            start = t
        last = t
    if start is not None:
        found.append(Session(start, last - start))
    return found


def week_of(moment: datetime, timezone: str) -> date:
    """The Monday of the local week the moment falls in."""
    day = moment.astimezone(ZoneInfo(timezone)).date()
    return day - timedelta(days=day.weekday())


def weekly(by_learner: dict[int, list[str]], weeks: list[date], timezone: str) -> list[WeekUsage]:
    """Each week's minutes, sessions and active learners. A session counts in the week
    it started in."""
    length = {w: timedelta() for w in weeks}
    count = dict.fromkeys(weeks, 0)
    active: dict[date, set[int]] = {w: set() for w in weeks}
    for learner_id, times in by_learner.items():
        for s in sessions(times):
            week = week_of(s.start, timezone)
            if week in length:
                length[week] += s.length
                count[week] += 1
                active[week].add(learner_id)
    return [
        WeekUsage(w, round(length[w] / timedelta(minutes=1)), count[w], len(active[w]))
        for w in weeks
    ]
