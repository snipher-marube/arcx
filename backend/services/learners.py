"""Learners and their progress, stored only on this device.

A learner is a nickname and an optional animal picture. Never a real full name,
and no other personal details. Teachers and parents can view and reset progress.
See docs/CHILD_SAFETY.md.
"""

from __future__ import annotations

import secrets
import sqlite3
import uuid
from dataclasses import dataclass

from services.db import Database, now
from services.learner_sign_in import random_pictures
from services.mastery import FirstAnswer

# Placement-check problems don't count as practice.
NOT_PLACEMENT = "p.id NOT IN (SELECT problem_id FROM placement_problems)"

# The first answer to each of a learner's practice problems.
FIRST_ANSWERS_SQL = f"""
    SELECT p.skill_id, a.correct, a.created_at
    FROM problems p
    JOIN attempts a ON a.id = (SELECT MIN(id) FROM attempts WHERE problem_id = p.id)
    WHERE p.learner_id = ? AND {NOT_PLACEMENT}
"""

# The mistakes recognised in a learner's latest practice answers. Each problem counts
# once per mistake, so retrying the same problem with the same mistake isn't counted twice.
# skill_id comes from the row with MAX(attempt_id): SQLite takes bare columns from it.
RECENT_MISTAKES_SQL = f"""
    SELECT misconception, COUNT(DISTINCT problem_id) AS problems, skill_id, MAX(attempt_id)
    FROM (SELECT a.id AS attempt_id, a.misconception, a.problem_id, p.skill_id
          FROM attempts a JOIN problems p ON p.id = a.problem_id
          WHERE p.learner_id = ? AND {NOT_PLACEMENT}
          ORDER BY a.id DESC
          LIMIT ?)
    WHERE misconception IS NOT NULL
    GROUP BY misconception
"""

AVATARS = ("lion", "elephant", "giraffe", "zebra", "cheetah", "rhino", "hippo", "monkey")


# Learner codes leave out look-alikes (0/O, 1/I/L), so they're easy to read and type.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_learner_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))


class NicknameTakenError(Exception):
    pass


@dataclass(frozen=True)
class Learner:
    id: int
    nickname: str
    avatar: str | None
    created_at: str
    class_id: int
    public_id: str  # UUID4: the id to use between devices (integer ids are per hub)
    learner_code: str  # shortcut: unique per hub, which is per school while a hub has one
    language: str = "en"  # a catalogue in backend/locales: the words they read and hear
    pictures: str = ""  # their 3 secret pictures, "sun,fish,car" (services/learner_sign_in.py)


@dataclass(frozen=True)
class SkillProgress:
    skill_id: str
    problems: int  # problems started
    attempts: int  # answers given
    correct: int  # correct answers
    last_practised: str


class LearnerStore:
    def __init__(self, db: Database):
        self._db = db

    def create(
        self,
        nickname: str,
        avatar: str | None = None,
        class_id: int | None = None,
        language: str = "en",
    ) -> Learner:
        """Add a learner to the class (the first class when none is given, as before
        classes existed). The caller checks that the class exists."""
        created_at, public_id, pictures = now(), str(uuid.uuid4()), random_pictures()
        with self._db.connect() as conn:
            if class_id is None:
                class_id = conn.execute("SELECT MIN(id) FROM classes").fetchone()[0]
            while True:
                code = new_learner_code()
                try:
                    cur = conn.execute(
                        """INSERT INTO learners
                           (nickname, avatar, created_at, class_id, public_id, learner_code,
                            language, pictures)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            nickname,
                            avatar,
                            created_at,
                            class_id,
                            public_id,
                            code,
                            language,
                            pictures,
                        ),
                    )
                    break
                except sqlite3.IntegrityError as e:
                    if "learner_code" not in str(e):  # a code clash: try another code
                        raise NicknameTakenError(nickname) from e
        return Learner(
            cur.lastrowid,
            nickname,
            avatar,
            created_at,
            class_id,
            public_id,
            code,
            language,
            pictures,
        )

    def new_pictures(self, learner_id: int) -> None:
        """Give the learner new secret pictures (they forgot, or someone saw them)."""
        with self._db.connect() as conn:
            conn.execute(
                "UPDATE learners SET pictures = ? WHERE id = ?", (random_pictures(), learner_id)
            )

    def list(self, class_id: int | None = None) -> list[Learner]:
        """Every learner, or only those in one class."""
        with self._db.connect() as conn:
            rows = conn.execute(
                """SELECT * FROM learners WHERE ? IS NULL OR class_id = ?
                   ORDER BY nickname COLLATE NOCASE""",
                (class_id, class_id),
            )
            return [_learner(r) for r in rows]

    def get(self, learner_id: int | uuid.UUID | str) -> Learner | None:
        """By integer id (deprecated for clients) or public_id."""
        column = "id" if isinstance(learner_id, int) else "public_id"
        with self._db.connect() as conn:
            row = conn.execute(
                f"SELECT * FROM learners WHERE {column} = ?", (str(learner_id),)
            ).fetchone()
        return _learner(row) if row else None

    def delete(self, learner_id: int) -> bool:
        """Remove the learner and all their problems and answers."""
        with self._db.connect() as conn:
            cur = conn.execute("DELETE FROM learners WHERE id = ?", (learner_id,))
        return cur.rowcount > 0

    def reset_progress(self, learner_id: int) -> None:
        """Remove all problems, answers and placement checks, but keep the learner."""
        with self._db.connect() as conn:
            conn.execute("DELETE FROM problems WHERE learner_id = ?", (learner_id,))
            conn.execute("DELETE FROM placements WHERE learner_id = ?", (learner_id,))

    def progress(self, learner_id: int) -> list[SkillProgress]:
        """Per-skill totals for skills the learner has practised (not placement checks)."""
        with self._db.connect() as conn:
            rows = conn.execute(
                f"""SELECT p.skill_id,
                          COUNT(DISTINCT p.id)             AS problems,
                          COUNT(a.id)                      AS attempts,
                          COALESCE(SUM(a.correct), 0)      AS correct,
                          MAX(COALESCE(a.created_at, p.created_at)) AS last_practised
                   FROM problems p LEFT JOIN attempts a ON a.problem_id = p.id
                   WHERE p.learner_id = ? AND {NOT_PLACEMENT}
                     AND (p.home = 0 OR a.id IS NOT NULL)  -- a home batch: once answered
                   GROUP BY p.skill_id
                   ORDER BY last_practised DESC""",
                (learner_id,),
            )
            return [SkillProgress(**dict(r)) for r in rows]

    def first_answers(self, learner_id: int) -> dict[str, list[FirstAnswer]]:
        """The first answer to each of the learner's problems, grouped by skill.

        Problems with no answer yet are left out.
        """
        by_skill: dict[str, list[FirstAnswer]] = {}
        with self._db.connect() as conn:
            for row in conn.execute(FIRST_ANSWERS_SQL, (learner_id,)):
                by_skill.setdefault(row["skill_id"], []).append(
                    FirstAnswer(bool(row["correct"]), row["created_at"])
                )
        return by_skill

    def answer_times(self, learner_id: int, since: str | None = None) -> list[str]:
        """When the learner answered, oldest first: practice and placement checks."""
        with self._db.connect() as conn:
            rows = conn.execute(
                """SELECT a.created_at FROM attempts a JOIN problems p ON p.id = a.problem_id
                   WHERE p.learner_id = ? AND a.created_at >= ? ORDER BY a.created_at""",
                (learner_id, since or ""),
            )
            return [r["created_at"] for r in rows]

    def recent_mistakes(self, learner_id: int, answers: int) -> dict[str, tuple[int, str]]:
        """Mistake id -> (how many problems it was made on, the skill it was last made on),
        in the learner's last `answers` practice answers (not placement checks)."""
        with self._db.connect() as conn:
            rows = conn.execute(RECENT_MISTAKES_SQL, (learner_id, answers))
            return {r["misconception"]: (r["problems"], r["skill_id"]) for r in rows}


def _learner(row: sqlite3.Row) -> Learner:
    return Learner(*(row[k] for k in Learner.__dataclass_fields__))
