"""Term assessments, stored only on this device. See services/assessment.py."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

from services.assessment import Item
from services.db import Database, now


@dataclass(frozen=True)
class Assessment:
    id: int
    learner_id: int
    kind: str
    term: str
    grade: int
    bank_version: int
    started_at: str
    finished_at: str | None


@dataclass(frozen=True)
class StoredItem:
    position: int
    item: Item
    given: int | None
    correct: bool | None


class AlreadyAnsweredError(Exception):
    pass


class AssessmentStore:
    def __init__(self, db: Database):
        self._db = db

    def start(
        self, learner_id: int, kind: str, term: str, grade: int, version: int, items: list[Item]
    ) -> Assessment:
        started_at = now()
        with self._db.connect() as conn:
            cur = conn.execute(
                """INSERT INTO assessments
                   (learner_id, kind, term, grade, bank_version, started_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (learner_id, kind, term, grade, version, started_at),
            )
            conn.executemany(
                """INSERT INTO assessment_items
                   (assessment_id, position, subtask, item_values, choices, answer)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    (
                        cur.lastrowid,
                        n,
                        i.subtask,
                        json.dumps(i.values),
                        json.dumps(i.choices),
                        i.answer,
                    )
                    for n, i in enumerate(items, 1)
                ],
            )
        return Assessment(cur.lastrowid, learner_id, kind, term, grade, version, started_at, None)

    def get(self, assessment_id: int) -> Assessment | None:
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM assessments WHERE id = ?", (assessment_id,)
            ).fetchone()
        return Assessment(**dict(row)) if row else None

    def open_for(self, learner_id: int) -> Assessment | None:
        """The learner's unfinished assessment, newest first: what their screen shows."""
        with self._db.connect() as conn:
            row = conn.execute(
                """SELECT * FROM assessments WHERE learner_id = ? AND finished_at IS NULL
                   ORDER BY id DESC LIMIT 1""",
                (learner_id,),
            ).fetchone()
        return Assessment(**dict(row)) if row else None

    def started(self, learner_id: int, kind: str, term: str) -> bool:
        with self._db.connect() as conn:
            return (
                conn.execute(
                    "SELECT 1 FROM assessments WHERE learner_id = ? AND kind = ? AND term = ?",
                    (learner_id, kind, term),
                ).fetchone()
                is not None
            )

    def in_term(self, learner_id: int, term: str) -> list[Assessment]:
        """The learner's assessments in a term, oldest first."""
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM assessments WHERE learner_id = ? AND term = ? ORDER BY id",
                (learner_id, term),
            ).fetchall()
        return [Assessment(**dict(r)) for r in rows]

    def items(self, assessment_id: int) -> list[StoredItem]:
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM assessment_items WHERE assessment_id = ? ORDER BY position",
                (assessment_id,),
            ).fetchall()
        return [_stored(r) for r in rows]

    def answer(self, assessment_id: int, position: int, given: int) -> None:
        """Save the child's answer. Each question is answered once."""
        with self._db.connect() as conn:
            cur = conn.execute(
                """UPDATE assessment_items SET given = ?, correct = (answer = ?), answered_at = ?
                   WHERE assessment_id = ? AND position = ? AND given IS NULL""",
                (given, given, now(), assessment_id, position),
            )
        if cur.rowcount == 0:
            raise AlreadyAnsweredError

    def finish(self, assessment_id: int) -> None:
        with self._db.connect() as conn:
            conn.execute(
                "UPDATE assessments SET finished_at = ? WHERE id = ? AND finished_at IS NULL",
                (now(), assessment_id),
            )


def _stored(row: sqlite3.Row) -> StoredItem:
    item = Item(
        row["subtask"],
        tuple(json.loads(row["item_values"])),
        tuple(json.loads(row["choices"])),
        row["answer"],
    )
    correct = None if row["correct"] is None else bool(row["correct"])
    return StoredItem(row["position"], item, row["given"], correct)
