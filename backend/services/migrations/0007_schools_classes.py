"""Schools and classes (PR-04). Every existing learner joins one default class."""

import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE schools (
               id    INTEGER PRIMARY KEY,
               code  TEXT NOT NULL UNIQUE,
               name  TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE classes (
               id         INTEGER PRIMARY KEY,
               school_id  INTEGER NOT NULL REFERENCES schools(id),
               code       TEXT NOT NULL,
               grade      INTEGER,       -- 1-3, or NULL for a mixed class
               year       INTEGER,       -- school year, e.g. 2027
               name       TEXT NOT NULL,
               UNIQUE (school_id, code)
           )"""
    )
    conn.execute("INSERT INTO schools (id, code, name) VALUES (1, 'default', 'My school')")
    conn.execute(
        "INSERT INTO classes (id, school_id, code, name) VALUES (1, 1, 'my-class', 'My class')"
    )
    # A class with learners can't be deleted: the foreign key refuses it.
    conn.execute("ALTER TABLE learners ADD COLUMN class_id INTEGER REFERENCES classes(id)")
    conn.execute("UPDATE learners SET class_id = 1")
    conn.execute("CREATE INDEX learners_class ON learners(class_id)")
