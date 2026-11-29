"""Word problems the AI model wrote ahead of time, saved in the local database.

The background writer (services/background_writer.py) adds stories; lessons take them.
Each story keeps the sum it was written from, so the answer is still the one
computed in code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from services.db import Database, now
from services.problems import Problem


@dataclass(frozen=True)
class Story:
    id: int
    problem: Problem  # `question` is the story; operands and answer are the generated sum's
    model: str
    times_used: int


class StoryStore:
    def __init__(self, db: Database):
        self._db = db

    def add(self, problem: Problem, story: str, model: str) -> int:
        """Save a checked story for `problem`. Returns its id."""
        with self._db.connect() as conn:
            cur = conn.execute(
                """INSERT INTO stories (skill_id, kind, operands, answer, story, model, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    problem.skill_id,
                    problem.kind,
                    json.dumps(list(problem.operands)),
                    problem.answer,
                    story,
                    model,
                    now(),
                ),
            )
            return cur.lastrowid

    def counts(self) -> dict[str, int]:
        """How many stories each skill has. Skills with none are left out."""
        with self._db.connect() as conn:
            rows = conn.execute("SELECT skill_id, COUNT(*) AS n FROM stories GROUP BY skill_id")
            return {r["skill_id"]: r["n"] for r in rows}

    def take(self, skill_id: str) -> Story | None:
        """A story for the skill, least used first (random among equals), or None.

        Counts as one use, so children see every story before any repeats.
        """
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM stories WHERE skill_id = ? ORDER BY times_used, RANDOM() LIMIT 1",
                (skill_id,),
            ).fetchone()
            if row is None:
                return None
            conn.execute(
                "UPDATE stories SET times_used = times_used + 1 WHERE id = ?", (row["id"],)
            )
        problem = Problem(
            skill_id=row["skill_id"],
            kind=row["kind"],
            question=row["story"],
            operands=tuple(json.loads(row["operands"])),
            answer=row["answer"],
        )
        return Story(row["id"], problem, row["model"], row["times_used"] + 1)
