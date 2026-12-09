"""Term assessments (PR-17): a fixed set of questions before and after a term.

Their items and answers have their own table, apart from `problems` and `attempts`,
so they never count towards mastery or practice. Deleting a learner removes them.
"""

import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE assessments (
               id            INTEGER PRIMARY KEY,
               learner_id    INTEGER NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
               kind          TEXT NOT NULL CHECK (kind IN ('pre', 'post')),
               term          TEXT NOT NULL,     -- e.g. 2027-T1
               grade         INTEGER NOT NULL,  -- which grade's items
               bank_version  INTEGER NOT NULL,  -- scores compare only within a version
               started_at    TEXT NOT NULL,
               finished_at   TEXT               -- NULL while it is still running
           )"""
    )
    conn.execute("CREATE INDEX assessments_learner ON assessments(learner_id)")
    conn.execute(
        """CREATE TABLE assessment_items (
               assessment_id  INTEGER NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
               position       INTEGER NOT NULL,  -- 1 for the first question
               subtask        TEXT NOT NULL,
               item_values    TEXT NOT NULL,     -- JSON: what the screen shows
               choices        TEXT NOT NULL,     -- JSON: numbers to tap, or []
               answer         INTEGER NOT NULL,
               given          INTEGER,           -- NULL until answered
               correct        INTEGER,
               answered_at    TEXT,
               PRIMARY KEY (assessment_id, position)
           )"""
    )
