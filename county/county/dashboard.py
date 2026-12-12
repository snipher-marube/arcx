"""What the dashboards show (PR-26b): each school's classes, week by week, as the hubs
summarised them (backend/services/aggregates.py), and the classes using ARCx too little.

Numbers are shown as the hub sent them. A count the hub left out (null: fewer than
5 learners) shows as "under 5"; for active learners that means low use.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass

from county.store import Store

KIND = "class-week"


@dataclass(frozen=True)
class School:
    id: int
    name: str
    last_import: str | None
    classes: dict[int, list[dict]]  # hub's class id -> its weekly summaries, newest first


@dataclass(frozen=True)
class Alert:
    school: School
    week: dict  # the class's newest summary


def schools(store: Store) -> list[School]:
    with store.connect() as conn:
        hubs = conn.execute(
            """SELECT h.rowid AS id, h.key, h.school,
                      (SELECT MAX(i.imported_at) FROM imports i WHERE i.hub = h.key) AS last
               FROM hubs h ORDER BY h.school, h.rowid"""
        ).fetchall()
        rows = conn.execute("SELECT hub, payload FROM summaries WHERE kind = ?", (KIND,))
        weeks: dict[str, dict[int, list[dict]]] = defaultdict(lambda: defaultdict(list))
        for r in rows:
            p = json.loads(r["payload"])
            weeks[r["hub"]][p["class_id"]].append(p)
    return [
        School(
            h["id"],
            h["school"],
            h["last"],
            {
                c: sorted(ws, key=lambda w: w["week"], reverse=True)
                for c, ws in sorted(weeks[h["key"]].items())
            },
        )
        for h in hubs
    ]


def low_use(week: dict, share: float) -> bool:
    active = week["active_learners"]
    return active is None or active < share * week["learners"]


def alerts(found: list[School], share: float) -> list[Alert]:
    """Classes whose newest week was low use."""
    return [Alert(s, ws[0]) for s in found for ws in s.classes.values() if low_use(ws[0], share)]
