"""End-of-year deletion (PR-28): learners don't stay on the hub after their school year.

On 1 January, the learners of every class whose school year (`classes.year`) has ended
are deleted, with everything about them (their answers, checks and assessments go with
them). The empty class stays; to keep a class another year, move its year on.

When county export is on, a class waits until its summaries are exported: they hold no
learner ids, so the county keeps the totals. Off with ARCX_RETENTION=false.

Runs at start and every few hours while the app runs (main.py), and by hand:

    uv run python -m services.retention
"""

from __future__ import annotations

import logging
from datetime import date

from config import settings
from services import aggregates, exports, review
from services.classes import ClassStore, SchoolClass
from services.db import Database

log = logging.getLogger(__name__)


def deletes_on(school_class: SchoolClass) -> date | None:
    """When the class's learners are deleted; None if they never are."""
    if not settings.ARCX_RETENTION or school_class.year is None:
        return None
    return date(school_class.year + 1, 1, 1)


def run(db: Database, skill_ids: list[str], timezone: str) -> dict[int, int]:
    """Delete the learners of classes whose year has ended. Returns {class id: learners}."""
    today = review.today(timezone)
    due = [c for c in ClassStore(db).list() if (day := deletes_on(c)) and day <= today]
    if not due:
        return {}
    exporting = exports.why_off() is None
    if exporting:
        aggregates.refresh(db, skill_ids, timezone)  # the summaries, before they can't be made
    deleted = {}
    with db.connect() as conn:
        for c in due:
            if (
                exporting
                and conn.execute(
                    "SELECT 1 FROM outbox WHERE exported_at IS NULL AND kind = ? AND ref LIKE ?",
                    (aggregates.KIND, f"{c.id}/%"),
                ).fetchone()
            ):
                log.info("Retention: %s waits until its summaries are exported", c.name)
                continue
            answers = conn.execute(
                """SELECT COUNT(*) FROM attempts a JOIN problems p ON p.id = a.problem_id
                   JOIN learners l ON l.id = p.learner_id WHERE l.class_id = ?""",
                (c.id,),
            ).fetchone()[0]
            learners = conn.execute("DELETE FROM learners WHERE class_id = ?", (c.id,)).rowcount
            if learners:
                log.warning(
                    "Retention: deleted %d learners and %d answers from %s (school year %d)",
                    learners,
                    answers,
                    c.name,
                    c.year,
                )
                deleted[c.id] = learners
    return deleted


def main() -> int:
    from dependencies import get_db, get_skill_map

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run(get_db(), [s.id for s in get_skill_map()], settings.TIMEZONE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
