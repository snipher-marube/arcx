"""Classroom load test: many learners using one hub at once.

Each simulated learner joins with a nickname, then over and over: asks what to learn
next, gets a problem, sometimes asks for a hint, thinks, and answers (about 1 in 3
answers wrong, on purpose). It reports how long the hub took to answer (p50 and p95)
for each kind of request, and any errors.

    make loadtest                                    # 40 learners for 60 s
    cd backend && uv run python ../scripts/load_test.py --clients 40 --duration 60
    ... --url http://192.168.1.20:8765               # a running hub instead

Without --url it starts its own server on a free port with an empty temporary database
(no AI model needed), so it never touches real learners. With --url it adds learners
named Load... to that hub: use a test hub, or delete them afterwards.

Gate 1 of docs/BUILD_PLAN.md: 40 learners, p95 under 300 ms (--max-p95-ms 300).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import random
import socket
import statistics
import string
import subprocess
import sys
import tempfile
import time
import uuid
from collections import defaultdict
from pathlib import Path

import httpx

BACKEND = Path(__file__).resolve().parent.parent / "backend"
WRONG_SHARE = 1 / 3
HINT_SHARE = 0.2
PIN = "2580"  # the test server's grown-ups PIN


def nickname(n: int) -> str:
    """Letters only, as nicknames must be: Loadaa, Loadab, ..."""
    letters = string.ascii_lowercase
    return "Load" + letters[n // 26 % 26] + letters[n % 26]


def right_answer(problem: dict) -> int | None:
    """The answer for the simple kinds, worked out from what the screen shows."""
    a = problem["operands"]
    return {
        "add": lambda: sum(a),
        "subtract": lambda: a[0] - a[1],
        "number-after": lambda: a[0] + 1,
        "number-before": lambda: a[0] - 1,
    }.get(problem["kind"], lambda: None)()


class Stats:
    def __init__(self) -> None:
        self.times: dict[str, list[float]] = defaultdict(list)
        self.errors: list[str] = []

    async def call(self, client: httpx.AsyncClient, name: str, method: str, url: str, **kw):
        start = time.perf_counter()
        try:
            res = await client.request(method, url, **kw)
        except httpx.HTTPError as e:
            self.errors.append(f"{name}: {type(e).__name__}")
            return None
        self.times[name].append((time.perf_counter() - start) * 1000)
        if res.status_code >= 400:
            self.errors.append(f"{name}: HTTP {res.status_code}")
            return None
        return res.json()

    def report(self) -> tuple[str, float]:
        rows = ["| Request | Count | p50 ms | p95 ms |", "| --- | --- | --- | --- |"]
        everything = [t for ts in self.times.values() for t in ts]
        for name, ts in [*sorted(self.times.items()), ("all", everything)]:
            rows.append(f"| {name} | {len(ts)} | {p(ts, 50):.0f} | {p(ts, 95):.0f} |")
        return "\n".join(rows), p(everything, 95)


def p(values: list[float], percent: int) -> float:
    if len(values) < 2:
        return values[0] if values else 0.0
    return statistics.quantiles(values, n=100, method="inclusive")[percent - 1]


async def learner(
    n: int, url: str, until: float, think: tuple[float, float], stats: Stats, grown_up: dict
):
    rng = random.Random(n)
    device, seq = str(uuid.uuid4()), 0
    async with httpx.AsyncClient(base_url=url, timeout=30) as client:
        await asyncio.sleep(rng.uniform(0, think[1]))  # children don't all start at once
        # The teacher makes the card; the child signs in with its pictures.
        me = await stats.call(
            client, "join", "POST", "/api/learners", json={"nickname": nickname(n)},
            headers=grown_up,
        )  # fmt: skip
        if me is None:
            return
        who = me["public_id"]
        signed_in = await stats.call(
            client, "sign-in", "POST", f"/api/learners/{who}/sign-in",
            json={"pictures": me["pictures"]},
        )  # fmt: skip
        if signed_in is None:
            return
        client.headers["Authorization"] = f"Bearer {signed_in['token']}"
        while time.monotonic() < until:
            nxt = await stats.call(client, "next-skill", "GET", f"/api/learners/{who}/next-skill")
            if not nxt or not nxt["skill_id"]:
                return
            body = {"skill_id": nxt["skill_id"], "learner_id": who}
            problem = await stats.call(
                client, "new-problem", "POST", "/api/lesson/problems", json=body
            )
            if problem is None:
                continue
            if rng.random() < HINT_SHARE:
                await stats.call(
                    client,
                    "hints",
                    "GET",
                    f"/api/lesson/problems/{problem['id']}/hints?start=nudge",
                )
            await asyncio.sleep(rng.uniform(*think))
            right = right_answer(problem)
            if problem["choices"]:
                answer = rng.randrange(len(problem["choices"]))
            elif right is not None and rng.random() > WRONG_SHARE:
                answer = right
            else:
                answer = rng.randrange(0, 101)
            seq += 1
            await stats.call(
                client, "answer", "POST", f"/api/lesson/problems/{problem['id']}/answer",
                json={"answer": answer, "device_id": device, "seq": seq},
            )  # fmt: skip
            await asyncio.sleep(rng.uniform(*think) / 2)


def start_server(db_dir: str) -> tuple[subprocess.Popen, str]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {
        **os.environ,
        "DATABASE_PATH": str(Path(db_dir) / "load.db"),
        "STORY_TARGET_PER_SKILL": "0",
        "FEEDBACK_TARGET_PER_SITUATION": "0",
        "FRONTEND_DIST": "/nonexistent",
        "ARCX_HOST": "127.0.0.1",
        "ARCX_ADMIN_PIN": PIN,
    }
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "main:app",
        "--port",
        str(port),
        "--log-level",
        "warning",
    ]
    server = subprocess.Popen(cmd, cwd=BACKEND, env=env)
    url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"{url}/health", timeout=1).status_code == 200:
                return server, url
        except httpx.HTTPError:
            time.sleep(0.2)
    server.kill()
    raise SystemExit("The server didn't start. Run this from backend/ with `uv run`.")


async def run(
    url: str, clients: int, duration: float, think: tuple[float, float], pin: str
) -> Stats:
    stats = Stats()
    unlocked = httpx.post(f"{url}/api/hub/unlock", json={"pin": pin}, timeout=30)
    if unlocked.status_code != 200:
        raise SystemExit(f"The hub refused the PIN: {unlocked.text}")
    grown_up = {"Authorization": f"Bearer {unlocked.json()['token']}"}
    until = time.monotonic() + duration
    await asyncio.gather(
        *(learner(n, url, until, think, stats, grown_up) for n in range(clients))
    )
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clients", type=int, default=40)
    parser.add_argument("--duration", type=float, default=60, help="seconds")
    parser.add_argument("--think", default="2,6", help="seconds a child thinks: min,max")
    parser.add_argument("--url", help="a running hub; default: start a test server")
    parser.add_argument("--max-p95-ms", type=float, help="fail if p95 is above this")
    parser.add_argument(
        "--pin", default=PIN, help="the hub's grown-ups PIN, to make the learners' cards"
    )
    args = parser.parse_args()
    if not 1 <= args.clients <= 26 * 26:
        parser.error("--clients must be 1 to 676")
    think = tuple(float(x) for x in args.think.split(","))

    with tempfile.TemporaryDirectory() as tmp:
        server, url = (None, args.url) if args.url else start_server(tmp)
        try:
            print(f"{args.clients} learners for {args.duration:.0f} s against {url} ...")
            stats = asyncio.run(run(url, args.clients, args.duration, think, args.pin))
        finally:
            if server:
                server.terminate()
                server.wait()
    table, p95 = stats.report()
    print(table)
    if stats.errors:
        print(f"{len(stats.errors)} errors, first: {stats.errors[:5]}")
        return 1
    if args.max_p95_ms is not None and p95 > args.max_p95_ms:
        print(f"FAIL: p95 {p95:.0f} ms is above {args.max_p95_ms:.0f} ms")
        return 1
    print("No errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
