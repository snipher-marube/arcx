"""Database migrations: upgrade without data loss, all or nothing, with a backup first."""

import sqlite3
from pathlib import Path

import pytest

from config import settings
from services import migrations, review
from services.db import Database
from services.migrations import baseline


def _add_class_column(conn):
    conn.execute("ALTER TABLE learners ADD COLUMN class_name TEXT")


def _add_notes_table(conn):
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, text TEXT)")
    conn.execute("INSERT INTO notes (text) VALUES ('hello')")


def _fail(conn):
    raise RuntimeError("this migration is broken")


def _version_6_database(path):
    """A database as v0.18.0 left it, with one learner, problem and answer."""
    migrations.upgrade(path, [])  # the baseline only
    with Database(path).connect() as conn:
        conn.execute("INSERT INTO learners VALUES (1, 'Simba', 'lion', '2026-11-01')")
        conn.execute(
            """INSERT INTO problems (id, learner_id, skill_id, kind, question, operands,
               answer, seed, solved, created_at)
               VALUES ('p1', 1, 'add-within-10', 'add', '3 + 4 = ?', '[3, 4]', 7, 1, 1, 'x')"""
        )
        conn.execute("INSERT INTO attempts VALUES (1, 'p1', 7, 1, NULL, 'x')")
    return path


def _read(path, sql):
    with sqlite3.connect(path) as conn:
        return conn.execute(sql).fetchall()


def _version(path):
    return _read(path, "PRAGMA user_version")[0][0]


def _columns(path, table):
    return {row[1] for row in _read(path, f"PRAGMA table_info({table})")}


def test_a_fresh_database_ends_at_the_latest_version_without_a_backup(tmp_path):
    path = tmp_path / "arcx.db"
    Database(path).init()
    assert _version(path) == migrations.latest()
    assert {"learners", "problems", "attempts"} <= {
        name for (name,) in _read(path, "SELECT name FROM sqlite_master")
    }
    assert list(tmp_path.glob("*.bak-*")) == []


def test_a_fresh_database_runs_every_migration(tmp_path):
    path = tmp_path / "arcx.db"
    assert migrations.upgrade(path, [(7, _add_class_column), (8, _add_notes_table)]) == 8
    assert "class_name" in _columns(path, "learners")
    assert _read(path, "SELECT text FROM notes") == [("hello",)]


def test_a_version_6_database_upgrades_with_no_data_loss(tmp_path):
    path = _version_6_database(tmp_path / "arcx.db")
    assert migrations.upgrade(path, [(7, _add_class_column), (8, _add_notes_table)]) == 8
    assert _version(path) == 8
    assert _read(path, "SELECT id, nickname, class_name FROM learners") == [(1, "Simba", None)]
    assert _read(path, "SELECT id, answer FROM problems") == [("p1", 7)]
    assert _read(path, "SELECT problem_id, given FROM attempts") == [("p1", 7)]
    # The real migrations bring a version 6 database up to date, keeping its data.
    real = _version_6_database(tmp_path / "real.db")
    assert Database(real).init() is None
    assert _read(real, "SELECT nickname, class_id FROM learners") == [("Simba", 1)]
    assert _read(real, "SELECT year FROM classes") == [(review.today(settings.TIMEZONE).year,)]
    assert _read(real, "SELECT problem_id, given FROM attempts") == [("p1", 7)]


def test_the_backup_is_the_database_before_migrating(tmp_path):
    path = _version_6_database(tmp_path / "arcx.db")
    migrations.upgrade(path, [(7, _add_class_column)])
    backup = tmp_path / "arcx.db.bak-6"
    assert _version(backup) == 6
    assert "class_name" not in _columns(backup, "learners")
    assert _read(backup, "SELECT nickname FROM learners") == [("Simba",)]


def test_upgrading_again_changes_nothing(tmp_path):
    path = _version_6_database(tmp_path / "arcx.db")
    steps = [(7, _add_class_column), (8, _add_notes_table)]
    migrations.upgrade(path, steps)
    (tmp_path / "arcx.db.bak-6").unlink()
    assert migrations.upgrade(path, steps) == 8  # would fail if it ran again
    assert _read(path, "SELECT COUNT(*) FROM notes") == [(1,)]
    assert list(tmp_path.glob("*.bak-*")) == []  # nothing to back up


def test_only_new_migrations_run(tmp_path):
    path = _version_6_database(tmp_path / "arcx.db")
    migrations.upgrade(path, [(7, _add_class_column)])
    assert migrations.upgrade(path, [(7, _fail), (8, _add_notes_table)]) == 8
    assert (tmp_path / "arcx.db.bak-7").exists()


def test_a_failing_migration_leaves_the_database_unchanged(tmp_path):
    path = _version_6_database(tmp_path / "arcx.db")
    with pytest.raises(RuntimeError, match="broken"):
        migrations.upgrade(path, [(7, _add_class_column), (8, _add_notes_table), (9, _fail)])
    assert _version(path) == 6
    assert "class_name" not in _columns(path, "learners")
    assert "notes" not in {name for (name,) in _read(path, "SELECT name FROM sqlite_master")}
    assert _read(path, "SELECT nickname FROM learners") == [("Simba",)]


def test_the_baseline_is_version_6():
    # Numbered migrations start straight after it (see services/migrations/__init__.py).
    assert baseline.VERSION == 6
    assert [n for n, _ in migrations.MIGRATIONS] == list(range(7, 7 + len(migrations.MIGRATIONS)))


def test_every_migration_file_is_listed():
    """STEPS must hold every vNNNN_*.py file: the installed app can't search the folder."""
    import services.migrations as migrations

    folder = Path(migrations.__file__).parent
    on_disk = sorted(p.stem for p in folder.glob("v[0-9][0-9][0-9][0-9]_*.py"))
    assert [m.__name__.rsplit(".", 1)[1] for m in migrations.STEPS] == on_disk
