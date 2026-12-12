"""Each learner signs in with 3 secret pictures (services/learner_sign_in.py). Learners
from before get theirs here; the teacher sees and prints them from their screens."""

import sqlite3

from services.learner_sign_in import random_pictures


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute("ALTER TABLE learners ADD COLUMN pictures TEXT NOT NULL DEFAULT ''")
    for (learner_id,) in conn.execute("SELECT id FROM learners").fetchall():
        conn.execute(
            "UPDATE learners SET pictures = ? WHERE id = ?", (random_pictures(), learner_id)
        )
