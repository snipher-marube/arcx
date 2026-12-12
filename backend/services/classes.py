"""Classes: groups of learners in one school, so a hub can serve several classes.

There is one school per hub for now (the default one, made by migration 0007).
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass

from config import settings
from services import review
from services.db import Database

SCHOOL_ID = 1  # shortcut: one school per hub; add a school id when a hub serves several.


class ClassNameTakenError(Exception):
    pass


class ClassInUseError(Exception):
    """The class still has learners, or it is the only class."""


@dataclass(frozen=True)
class SchoolClass:
    id: int
    code: str
    name: str
    grade: int | None
    year: int | None


def code_for(name: str) -> str:
    """A short code from the name: "Grade 2 East" -> "grade-2-east"."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "class"


class ClassStore:
    def __init__(self, db: Database):
        self._db = db

    def list(self) -> list[SchoolClass]:
        with self._db.connect() as conn:
            rows = conn.execute("SELECT * FROM classes ORDER BY grade, name COLLATE NOCASE")
            return [_class(r) for r in rows]

    def get(self, class_id: int) -> SchoolClass | None:
        with self._db.connect() as conn:
            row = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
        return _class(row) if row else None

    def create(self, name: str, grade: int | None = None, year: int | None = None) -> SchoolClass:
        """`year` is the school year, this one by default: its learners are deleted when
        it ends (services/retention.py)."""
        code = code_for(name)
        year = year if year is not None else review.today(settings.TIMEZONE).year
        try:
            with self._db.connect() as conn:
                cur = conn.execute(
                    """INSERT INTO classes (school_id, code, name, grade, year)
                       VALUES (?, ?, ?, ?, ?)""",
                    (SCHOOL_ID, code, name, grade, year),
                )
        except sqlite3.IntegrityError as e:
            raise ClassNameTakenError(name) from e
        return SchoolClass(cur.lastrowid, code, name, grade, year)

    def update(
        self, class_id: int, name: str, grade: int | None, year: int | None
    ) -> SchoolClass | None:
        code = code_for(name)
        try:
            with self._db.connect() as conn:
                cur = conn.execute(
                    "UPDATE classes SET code = ?, name = ?, grade = ?, year = ? WHERE id = ?",
                    (code, name, grade, year, class_id),
                )
        except sqlite3.IntegrityError as e:
            raise ClassNameTakenError(name) from e
        return SchoolClass(class_id, code, name, grade, year) if cur.rowcount else None

    def delete(self, class_id: int) -> bool:
        """Delete an empty class. Never the last one: new learners need a class."""
        with self._db.connect() as conn:
            if conn.execute("SELECT COUNT(*) FROM classes").fetchone()[0] <= 1:
                raise ClassInUseError("This is the only class.")
            try:
                cur = conn.execute("DELETE FROM classes WHERE id = ?", (class_id,))
            except sqlite3.IntegrityError as e:
                raise ClassInUseError("This class still has learners.") from e
        return cur.rowcount > 0


def _class(row: sqlite3.Row) -> SchoolClass:
    return SchoolClass(row["id"], row["code"], row["name"], row["grade"], row["year"])
