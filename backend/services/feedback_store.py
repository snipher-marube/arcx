"""Feedback lines the AI model wrote ahead of time, saved in the local database.

The background writer (services/background_writer.py) adds lines; lessons take one
after every answer, falling back to the fixed lines in services/feedback_lines.py.
"""

from __future__ import annotations

from services.db import Database, now
from services.feedback_lines import check_line, same_line_key
from services.messages import current_language, msg


class FeedbackStore:
    def __init__(self, db: Database):
        self._db = db

    def add(self, situation: str, line: str, model: str) -> bool:
        """Save a checked line. False if the situation already has it.

        Lines that differ only in capitals or punctuation count as the same.
        """
        with self._db.connect() as conn:
            existing = conn.execute(
                "SELECT line FROM feedback_lines WHERE situation = ?", (situation,)
            )
            if same_line_key(line) in {same_line_key(r["line"]) for r in existing}:
                return False
            cur = conn.execute(
                """INSERT OR IGNORE INTO feedback_lines (situation, line, model, created_at)
                   VALUES (?, ?, ?, ?)""",
                (situation, line, model, now()),
            )
            return cur.rowcount == 1

    def counts(self) -> dict[str, int]:
        """How many lines each situation has. Situations with none are left out."""
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT situation, COUNT(*) AS n FROM feedback_lines GROUP BY situation"
            )
            return {r["situation"]: r["n"] for r in rows}

    def sample(self, situation: str, limit: int = 10) -> list[str]:
        """Some saved lines, at random. Given to the model so it writes new ones."""
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT line FROM feedback_lines WHERE situation = ? ORDER BY RANDOM() LIMIT ?",
                (situation, limit),
            )
            return [r["line"] for r in rows]

    def take(self, situation: str) -> str:
        """A line for the situation, least used first. The fixed line if there are none yet.

        The AI writes its lines in English, so other languages get the fixed line.

        Each line is checked again first, and deleted if it fails: checks get stricter
        over time, and a line saved under older checks must never reach a child.
        """
        if current_language() != "en":
            return msg(f"feedback.{situation}")
        with self._db.connect() as conn:
            while True:
                row = conn.execute(
                    """SELECT id, line FROM feedback_lines WHERE situation = ?
                       ORDER BY times_used, RANDOM() LIMIT 1""",
                    (situation,),
                ).fetchone()
                if row is None:
                    return msg(f"feedback.{situation}")
                if check_line(row["line"], situation):
                    conn.execute("DELETE FROM feedback_lines WHERE id = ?", (row["id"],))
                    continue
                conn.execute(
                    "UPDATE feedback_lines SET times_used = times_used + 1 WHERE id = ?",
                    (row["id"],),
                )
                return row["line"]
