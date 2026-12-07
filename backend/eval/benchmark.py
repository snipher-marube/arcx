"""Measure this computer: its processor and memory, and how fast the AI replies.

Run it with `math-tutor --benchmark` (on Windows: "Tally AI - Measure this computer"
in the Start menu), or from a checkout with `make benchmark`. It prints a short report
to copy into a message or an issue. It asks the AI a few questions of each kind from
the evaluation set (eval/cases.yaml), so its speeds compare with docs/MODELS.md.
Nothing is sent anywhere, and no learner data is read.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import platform
import random
import sys
import urllib.request

from config import settings
from eval import run

REPLIES_PER_JOB = 5


def _memory_bytes() -> int | None:
    """Total memory, or None where it can't be read."""
    if sys.platform == "win32":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                *((name, ctypes.c_ulonglong) for name in ("total", "a", "b", "c", "d", "e", "f")),
            ]

        status = MemoryStatus(dwLength=ctypes.sizeof(MemoryStatus))
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.total
        return None
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        return None


def _processor() -> str:
    if sys.platform == "win32":
        try:
            import winreg

            key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith(("model name", "Model")):  # "Model" on a Raspberry Pi
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine() or "unknown"


def computer() -> dict[str, str]:
    """What this computer is, in words a teacher can pass on."""
    memory = _memory_bytes()
    return {
        "System": platform.platform(terse=True),
        "Processor": _processor(),
        "Threads": str(os.cpu_count() or "unknown"),
        "Memory": f"{memory / 1024**3:.1f} GB" if memory else "unknown",
    }


def _ollama(path: str) -> dict | None:
    """GET an Ollama endpoint, or None if Ollama doesn't answer."""
    try:
        with urllib.request.urlopen(settings.OLLAMA_BASE_URL + path, timeout=5) as res:
            return json.load(res)
    except (OSError, ValueError):
        return None


def _model_installed(tags: dict) -> bool:
    names = {m.get("name", "") for m in tags.get("models", [])}
    model = settings.OLLAMA_MODEL
    return model in names or (":" not in model and f"{model}:latest" in names)


async def measure(limit: int = REPLIES_PER_JOB) -> list[dict]:
    """A few replies for each job the AI does, with how many passed and how long they took."""
    cases, rng = run.load_cases(), random.Random(1)
    results = []
    for name in run.TASKS:
        print(f"\n{name}", flush=True)
        results.append(await run.run_task(name, cases, rng, limit, io.StringIO()))
    return results


def report(info: dict[str, str], ai: dict[str, str], results: list[dict]) -> str:
    lines = ["Tally AI: Measure this computer", ""]
    lines += [f"{k}: {v}" for k, v in {**info, **ai}.items()]
    if results:
        lines += ["", "AI replies (passed, median seconds per reply):"]
        lines += [
            f"  {r['task']:<10} {r['passed']}/{r['total']}, {r['median_seconds']} s"
            + (f", {r['timed_out']} timed out" if r["timed_out"] else "")
            for r in results
        ]
    return "\n".join(lines)


def main() -> int:
    from version import VERSION

    print("Measuring this computer. With the AI this takes a few minutes.", flush=True)
    info = {"Tally AI": VERSION, **computer()}
    ai: dict[str, str] = {"AI model": settings.OLLAMA_MODEL}
    results: list[dict] = []
    version = _ollama("/api/version")
    tags = _ollama("/api/tags")
    if version is None or tags is None:
        ai["AI helper"] = "not running, so the AI wasn't measured"
    elif not _model_installed(tags):
        ai["AI helper"] = f"Ollama {version.get('version')}, but the AI model isn't downloaded yet"
    else:
        ai["AI helper"] = f"Ollama {version.get('version')}"
        results = asyncio.run(measure())
        loaded = [m for m in (_ollama("/api/ps") or {}).get("models", []) if m.get("size")]
        if loaded:
            ai["AI model memory"] = f"{loaded[0]['size'] / 1024**3:.1f} GB"
    print("\n" + "-" * 40 + "\n" + report(info, ai, results) + "\n" + "-" * 40, flush=True)
    print("Copy the lines between the dashes and send them to the Tally AI team.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
