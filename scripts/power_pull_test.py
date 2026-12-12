"""Power-pull test: kill the tutor mid-answer, again and again, and check nothing is lost.

A worker process answers lesson problems through the real API as fast as it can, and
prints "ACK <seq>" after each answer is acknowledged (HTTP 200). This script kills it
with SIGKILL at a random moment, then checks that every acknowledged answer is in the
database and that the database isn't corrupt. Repeat for many cycles on one database.

Run from the repository root (Linux or macOS):

    cd backend && uv run python ../scripts/power_pull_test.py --cycles 100

SIGKILL stops the program, not the computer, so it tests the app's side: answers are
committed before they're acknowledged, and a half-written transaction never corrupts
the file. The database uses PRAGMA synchronous = FULL, so the operating system's side
(a real power cut) is covered by SQLite itself.
"""

from __future__ import annotations

import argparse
import os
import random
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

PIN = "2580"  # the test hub's grown-ups PIN

BACKEND = Path(__file__).resolve().parent.parent / "backend"


def worker(device_id: str, first_seq: int) -> None:
    """Answer problems forever, printing each acknowledged seq."""
    sys.path.insert(0, str(BACKEND))
    from fastapi.testclient import TestClient

    from main import app

    client = TestClient(app)
    # As in a classroom: a grown-up makes the card, then the learner signs in with it.
    pin = client.post("/api/hub/unlock", json={"pin": PIN}).json()["token"]
    grown_up = {"Authorization": f"Bearer {pin}"}
    learner = client.post("/api/learners", json={"nickname": "Power"}, headers=grown_up)
    if learner.status_code == 409:  # made by an earlier cycle
        me = client.get("/api/learners", headers=grown_up).json()[0]
    else:
        me = learner.json()
    learner_id = me["public_id"]
    signed_in = client.post(f"/api/learners/{learner_id}/sign-in", json={"pictures": me["pictures"]})
    client.headers["Authorization"] = f"Bearer {signed_in.json()['token']}"
    print("READY", flush=True)
    seq = first_seq
    while True:
        problem = client.post(
            "/api/lesson/problems", json={"skill_id": "add-within-10", "learner_id": learner_id}
        ).json()
        body = {"answer": seq % 11, "device_id": device_id, "seq": seq}
        res = client.post(f"/api/lesson/problems/{problem['id']}/answer", json=body)
        if res.status_code == 200:
            print(f"ACK {seq}", flush=True)
        seq += 1


def run_cycle(db_path: Path, device_id: str, first_seq: int, rng: random.Random) -> list[int]:
    """Start a worker, kill it at a random moment, return the seqs it acknowledged."""
    env = {
        **os.environ,
        "DATABASE_PATH": str(db_path),
        "STORY_TARGET_PER_SKILL": "0",
        "FEEDBACK_TARGET_PER_SITUATION": "0",
        "FRONTEND_DIST": "/nonexistent",
        "ARCX_HOST": "127.0.0.1",
        "ARCX_ADMIN_PIN": PIN,
    }
    proc = subprocess.Popen(
        [sys.executable, __file__, "--worker", device_id, str(first_seq)],
        cwd=BACKEND,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert proc.stdout is not None
    if proc.stdout.readline().strip() != "READY":
        proc.kill()
        raise SystemExit("The worker didn't start. Run this from backend/ with `uv run`.")
    time.sleep(rng.uniform(0.02, 0.4))
    proc.send_signal(signal.SIGKILL)
    out, _ = proc.communicate()
    return [int(line.split()[1]) for line in out.splitlines() if line.startswith("ACK ")]


def check(db_path: Path, device_id: str, acked: list[int]) -> str | None:
    """None when every acknowledged answer is stored and the file is sound."""
    with sqlite3.connect(db_path) as conn:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            return f"database corrupt: {integrity}"
        stored = {
            seq
            for (seq,) in conn.execute("SELECT seq FROM attempts WHERE device_id = ?", (device_id,))
        }
    lost = sorted(set(acked) - stored)
    return f"lost {len(lost)} acknowledged answers: {lost[:10]}" if lost else None


def main(cycles: int, seed: int | None) -> int:
    rng = random.Random(seed)
    device_id = str(uuid.uuid4())
    acked: list[int] = []
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "power.db"
        for cycle in range(1, cycles + 1):
            # Start each cycle well past any seq the last worker may have saved unacknowledged.
            first_seq = (max(acked) if acked else 0) + 1000
            new = run_cycle(db_path, device_id, first_seq, rng)
            acked += new
            problem = check(db_path, device_id, acked)
            if problem:
                print(f"FAIL in cycle {cycle}: {problem}")
                return 1
            print(f"cycle {cycle}/{cycles}: {len(new)} answers acknowledged, all stored")
    print(f"PASS: {cycles} kills, {len(acked)} acknowledged answers, none lost, no corruption")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        worker(sys.argv[2], int(sys.argv[3]))
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cycles", type=int, default=100)
    parser.add_argument("--seed", type=int, default=None, help="repeat a run exactly")
    args = parser.parse_args()
    sys.exit(main(args.cycles, args.seed))
