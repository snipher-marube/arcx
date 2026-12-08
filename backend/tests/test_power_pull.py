"""The power-pull script (scripts/power_pull_test.py) and the durability settings."""

import importlib.util
import random
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

from services.db import Database

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "power_pull_test.py"
spec = importlib.util.spec_from_file_location("power_pull_test", SCRIPT)
power_pull = importlib.util.module_from_spec(spec)
spec.loader.exec_module(power_pull)


def test_connections_wait_for_the_disk_and_use_wal(db):
    with db.connect() as conn:
        assert conn.execute("PRAGMA synchronous").fetchone()[0] == 2  # FULL
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_the_check_spots_a_lost_answer(tmp_path):
    path = tmp_path / "arcx.db"
    Database(path).init()
    device = str(uuid.uuid4())
    with sqlite3.connect(path) as conn:
        conn.execute(
            """INSERT INTO problems (id, skill_id, kind, question, operands, answer, seed,
               created_at) VALUES ('p1', 's', 'add', 'q', '[1]', 1, 1, 'x')"""
        )
        conn.execute(
            "INSERT INTO attempts (problem_id, given, correct, created_at, device_id, seq) "
            "VALUES ('p1', 1, 1, 'x', ?, 5)",
            (device,),
        )
    assert power_pull.check(path, device, [5]) is None
    assert "lost 1" in power_pull.check(path, device, [5, 6])


@pytest.mark.skipif(sys.platform == "win32", reason="SIGKILL is Unix only")
def test_a_few_kills_lose_nothing(tmp_path):
    # CI runs the full script with --cycles 20; this keeps `make test` quick.
    device = str(uuid.uuid4())
    acked = power_pull.run_cycle(tmp_path / "p.db", device, 1, random.Random(1))
    assert power_pull.check(tmp_path / "p.db", device, acked) is None
