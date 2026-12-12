"""Knowledge estimate (PR-33): Bayesian knowledge tracing on each skill's first answers.

The chance a learner knows a skill, updated after every first answer: a right answer
raises it (less if guessing is easy), a wrong one lowers it (less if slips are common),
and each problem is also a chance to learn. Off unless ARCX_KNOWLEDGE is set.

The mastery rule (services/mastery.py) stays the gate. The estimate only decides:

- **Pause:** a skill not mastered yet that the estimate is CONFIDENT a learner knows,
  with enough right answers but all on one day (the rule needs a second day), is put
  aside for the day: the lesson moves to another open skill, or says to come back
  tomorrow. So a strong learner doesn't do problem after problem that can't count
  until tomorrow. A learner still short of right answers is never paused.
- **Review sooner:** the estimate fades a little each day a skill isn't practised
  (`forget`). A mastered skill comes back for review on the day its estimate falls
  below REVIEW_SOON, if that is before the review schedule's day. A shaky skill fades
  below it sooner, so a learner who only just got there gets more practice.

Parameters: `Params()` below, overridden by the active content pack's
`knowledge/params.yaml` (see docs/PACKS.md):

    default: {known: 0.2, learn: 0.15, slip: 0.1, guess: 0.2, forget: 0.02}
    skills:
      count-to-20: {guess: 0.3}
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields, replace
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from services.mastery import REQUIRED_CORRECT, REQUIRED_DAYS, FirstAnswer, Status, skill_mastery
from services.review import ReviewPlan

CONFIDENT = 0.95
REVIEW_SOON = 0.8


class KnowledgeError(Exception):
    pass


@dataclass(frozen=True)
class Params:
    known: float = 0.2  # before any answer
    learn: float = 0.15  # chance of learning it from one problem
    slip: float = 0.1  # wrong although known
    guess: float = 0.2  # right although not known
    forget: float = 0.02  # share that fades per day unpractised (chosen by simulation)


def p_known(
    answers: Iterable[FirstAnswer],
    params: Params,
    prior: float | None = None,
    on: date | None = None,
    start: date | None = None,
) -> float:
    """The estimate on day `on` (default: the last answer's day). It fades by `forget`
    for each day between answers, and from the last one to `on`. `start` is the day
    `prior` was known (a placement check)."""
    p = params.known if prior is None else prior
    day = start
    for a in sorted(answers, key=lambda a: a.answered_at):
        p, day = _faded(p, params, day, _date(a.answered_at)), _date(a.answered_at)
        if a.correct:
            seen = p * (1 - params.slip) / (p * (1 - params.slip) + (1 - p) * params.guess)
        else:
            seen = p * params.slip / (p * params.slip + (1 - p) * (1 - params.guess))
        p = seen + (1 - seen) * params.learn
    return _faded(p, params, day, on) if on else p


def _faded(p: float, params: Params, since: date | None, until: date | None) -> float:
    if since is None or until is None or until <= since:
        return p
    return p * (1 - params.forget) ** (until - since).days


def _date(timestamp: str) -> date:
    return datetime.fromisoformat(timestamp).astimezone(UTC).date()


def only_the_day_is_missing(answers: list[FirstAnswer], timezone: str, today: date) -> bool:
    """With one more right answer today, would the skill have enough right answers but
    not on enough days? Then more problems today can't master it; tomorrow's can."""
    tz = ZoneInfo(timezone)
    late = datetime.combine(today, time(23, 59, 59), tz).astimezone(UTC).isoformat()
    after = skill_mastery([*answers, FirstAnswer(True, late)], timezone)
    return after.recent_correct >= REQUIRED_CORRECT and after.correct_days < REQUIRED_DAYS


def paused(
    answers: Mapping[str, list[FirstAnswer]],
    statuses: Mapping[str, Status],
    timezone: str,
    today: date,
    params=None,
) -> set[str]:
    """Skills to put aside for today: known, with enough right answers, but all today.
    A learner who still needs right answers keeps practising, however confident."""
    params = params or skill_params
    return {
        sid
        for sid, done in answers.items()
        if statuses.get(sid) == "practising"
        and p_known(done, params(sid)) >= CONFIDENT
        and only_the_day_is_missing(done, timezone, today)
    }


def sooner(
    plans: list[ReviewPlan],
    answers: Mapping[str, list[FirstAnswer]],
    placed: Mapping[str, str],
    params=None,
) -> list[ReviewPlan]:
    """Review plans, each brought forward to the day the estimate fades below
    REVIEW_SOON, if that comes first (at the soonest the day after last seen). A skill a
    placement check found known starts CONFIDENT, on the day of the check."""
    params = params or skill_params
    out = []
    for plan in plans:
        since = placed.get(plan.skill_id)
        done = [
            a for a in answers.get(plan.skill_id, []) if since is None or a.answered_at >= since
        ]
        p = params(plan.skill_id)
        start = _date(since) if since else None
        estimate = p_known(done, p, CONFIDENT if since else None, plan.last_seen, start)
        fades_on = plan.last_seen + timedelta(days=_days_above(estimate, p.forget))
        out.append(replace(plan, due_on=min(plan.due_on, fades_on)))
    return sorted(out, key=lambda p: p.due_on)


def _days_above(estimate: float, forget: float) -> int:
    """Days until `estimate` fades below REVIEW_SOON; at least 1."""
    if estimate < REVIEW_SOON:
        return 1
    if forget == 0:
        return 10_000
    return max(1, int(math.log(REVIEW_SOON / estimate) / math.log(1 - forget)) + 1)


def skill_params(skill_id: str) -> Params:
    """The parameters for a skill: the active content pack's, else the defaults."""
    from services import packs  # packs imports this module, to check a pack's parameters

    folder = packs.content_dir("knowledge")
    return load_params(folder).get(skill_id, load_params(folder).get("", Params()))


@lru_cache(maxsize=4)
def load_params(folder: Path | None) -> dict[str, Params]:
    """`params.yaml` in `folder`, as {skill id: Params}; "" is the default."""
    path = folder / "params.yaml" if folder else None
    if path is None or not path.exists():
        return {}
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise KnowledgeError(f"knowledge/params.yaml isn't valid YAML: {e}") from None
    if not isinstance(raw, dict) or not set(raw) <= {"default", "skills"}:
        raise KnowledgeError("knowledge/params.yaml: only `default` and `skills`")
    base = _params(Params(), raw.get("default") or {}, "default")
    skills = raw.get("skills") or {}
    if not isinstance(skills, dict):
        raise KnowledgeError("knowledge/params.yaml: `skills` maps skill ids to parameters")
    return {"": base, **{str(s): _params(base, v or {}, str(s)) for s, v in skills.items()}}


def _params(base: Params, raw, where: str) -> Params:
    names = {f.name for f in fields(Params)}
    if not isinstance(raw, dict) or not set(raw) <= names:
        raise KnowledgeError(f"knowledge/params.yaml, {where}: only {', '.join(sorted(names))}")
    for name, value in raw.items():
        number = isinstance(value, int | float) and not isinstance(value, bool)
        low = 0 if name == "forget" else 1e-9  # forget 0: nothing fades
        if not number or not low <= value < 1:
            raise KnowledgeError(f"knowledge/params.yaml, {where}: {name} must be between 0 and 1")
    params = replace(base, **{k: float(v) for k, v in raw.items()})
    if params.slip + params.guess >= 1:
        raise KnowledgeError(f"knowledge/params.yaml, {where}: slip + guess must be under 1")
    return params
