"""Class summaries per week, for the county (PR-24), put in the `outbox` table.

For each class and each finished week: learners who practised, minutes and sessions
(services/usage.py), how many learners have mastered each skill by the week's end
(services/mastery.py), the mistakes most learners made that week, and the average
pre and post assessment score of those finished that week.

Privacy: no names, nicknames or learner ids, ever. A class with fewer than
MIN_LEARNERS learners has no summary, and any number that counts fewer than
MIN_LEARNERS learners is left out (null, or missing from its list).

Write the last weeks' summaries to the outbox and print them:

    uv run python -m services.aggregates
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from services import review
from services.classes import ClassStore
from services.db import Database, now
from services.learners import NOT_PLACEMENT, LearnerStore
from services.mastery import FirstAnswer, skill_mastery
from services.usage import weekly

MIN_LEARNERS = 5
TOP_MISTAKES = 3
KIND = "class-week"


def finished_weeks(timezone: str, count: int) -> list[date]:
    """The Mondays of the last `count` whole weeks, newest first."""
    day = review.today(timezone)
    this_monday = day - timedelta(days=day.weekday())
    return [this_monday - timedelta(weeks=n) for n in range(1, count + 1)]


def class_weeks(db: Database, skill_ids: list[str], weeks: list[date], timezone: str) -> list[dict]:
    """A summary for each class with enough learners, and each week."""
    tz = ZoneInfo(timezone)

    def start(monday: date) -> datetime:
        return datetime.combine(monday, time(), tz)

    since = start(min(weeks)).astimezone(UTC).isoformat(timespec="seconds")
    learners = LearnerStore(db)
    out = []
    for school_class in ClassStore(db).list():
        members = learners.list(school_class.id)
        if len(members) < MIN_LEARNERS:
            continue
        ids = [lr.id for lr in members]
        usage = weekly({i: learners.answer_times(i, since) for i in ids}, weeks, timezone)
        firsts = {i: learners.first_answers(i) for i in ids}
        mistakes = _mistakes(db, ids, since, tz)
        scores = _assessment_scores(db, ids, since, tz)
        for week in usage:
            end = start(week.week + timedelta(weeks=1))
            mastered = Counter(
                skill
                for answers in firsts.values()
                for skill, firsts_for_skill in answers.items()
                if skill in skill_ids
                and skill_mastery(_before(firsts_for_skill, end), timezone).status == "mastered"
            )
            made = Counter(
                mid for (_, wk), mids in mistakes.items() if wk == week.week for mid in mids
            )
            enough = week.learners >= MIN_LEARNERS
            out.append(
                {
                    "class_id": school_class.id,  # this hub's number for the class, not its name
                    "grade": school_class.grade,
                    "week": week.week.isoformat(),
                    "learners": len(members),
                    "active_learners": week.learners if enough else None,
                    "minutes": week.minutes if enough else None,
                    "sessions": week.sessions if enough else None,
                    "mastered": {s: n for s, n in sorted(mastered.items()) if n >= MIN_LEARNERS},
                    "top_mistakes": [
                        mid
                        for mid, n in sorted(made.items(), key=lambda kv: (-kv[1], kv[0]))
                        if n >= MIN_LEARNERS
                    ][:TOP_MISTAKES],
                    "pre_average": _average(scores.get(("pre", week.week), {})),
                    "post_average": _average(scores.get(("post", week.week), {})),
                }
            )
    return out


def refresh(db: Database, skill_ids: list[str], timezone: str, weeks: int = 8) -> int:
    """Put the last `weeks` finished weeks' summaries in the outbox. A summary that
    changed replaces its row and waits to be exported again. Returns rows written."""
    rows = class_weeks(db, skill_ids, finished_weeks(timezone, weeks), timezone)
    with db.connect() as conn:
        written = 0
        for row in rows:
            cur = conn.execute(
                """INSERT INTO outbox (kind, ref, payload, created_at) VALUES (?, ?, ?, ?)
                   ON CONFLICT (kind, ref) DO UPDATE SET payload = excluded.payload,
                       created_at = excluded.created_at, exported_at = NULL
                   WHERE payload != excluded.payload""",
                (KIND, f"{row['class_id']}/{row['week']}", json.dumps(row, sort_keys=True), now()),
            )
            written += cur.rowcount
    return written


# --- Helpers ----------------------------------------------------------------------------


def _before(answers: list[FirstAnswer], end: datetime) -> list[FirstAnswer]:
    return [a for a in answers if datetime.fromisoformat(a.answered_at) < end]


def _week(moment: str, tz: ZoneInfo) -> date:
    day = datetime.fromisoformat(moment).astimezone(tz).date()
    return day - timedelta(days=day.weekday())


def _mistakes(
    db: Database, ids: list[int], since: str, tz: ZoneInfo
) -> dict[tuple[int, date], set[str]]:
    """(learner, week) -> the mistakes they made in practice that week."""
    found: dict[tuple[int, date], set[str]] = defaultdict(set)
    with db.connect() as conn:
        rows = conn.execute(
            f"""SELECT p.learner_id, a.misconception, a.created_at
                FROM attempts a JOIN problems p ON p.id = a.problem_id
                WHERE p.learner_id IN ({",".join("?" * len(ids))}) AND {NOT_PLACEMENT}
                  AND a.misconception IS NOT NULL AND a.created_at >= ?""",
            (*ids, since),
        )
        for r in rows:
            found[(r["learner_id"], _week(r["created_at"], tz))].add(r["misconception"])
    return found


def _assessment_scores(
    db: Database, ids: list[int], since: str, tz: ZoneInfo
) -> dict[tuple[str, date], dict[int, float]]:
    """(pre or post, week) -> learner -> percent correct, for assessments finished that
    week (a learner's last one, if more)."""
    found: dict[tuple[str, date], dict[int, float]] = defaultdict(dict)
    with db.connect() as conn:
        rows = conn.execute(
            f"""SELECT s.learner_id, s.kind, s.finished_at,
                       100.0 * SUM(COALESCE(i.correct, 0)) / COUNT(*) AS percent
                FROM assessments s JOIN assessment_items i ON i.assessment_id = s.id
                WHERE s.learner_id IN ({",".join("?" * len(ids))})
                  AND s.finished_at IS NOT NULL AND s.finished_at >= ?
                GROUP BY s.id ORDER BY s.finished_at""",
            (*ids, since),
        )
        for r in rows:
            found[(r["kind"], _week(r["finished_at"], tz))][r["learner_id"]] = r["percent"]
    return found


def _average(percents: dict[int, float]) -> int | None:
    if len(percents) < MIN_LEARNERS:
        return None
    return round(sum(percents.values()) / len(percents))


def main() -> int:
    from config import settings
    from dependencies import get_db, get_skill_map

    skill_ids = [s.id for s in get_skill_map()]
    written = refresh(get_db(), skill_ids, settings.TIMEZONE)
    print(f"{written} summaries written to the outbox")
    with get_db().connect() as conn:
        for r in conn.execute("SELECT ref, payload, exported_at FROM outbox ORDER BY ref"):
            print(r["ref"], "exported" if r["exported_at"] else "waiting", r["payload"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
