"""Start the tutor as a desktop app: run the server and open it in the browser.

This is what the installed app runs (the Start Menu shortcut on Windows, the app
menu entry on Linux). It also works from a checkout: `uv run python launcher.py`
after `npm run build` in `frontend/`.

- Learner data goes in the user's own data folder, because an installed app's folder
  can't be written to. See `data_dir()`.
- Opening the app again while it runs just opens the browser again, instead of
  starting a second server on the same database.
- The server only listens on this computer (127.0.0.1), never the network.
"""

from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

APP_ID = "math-tutor"
HOST = "127.0.0.1"
# A fixed port, so the address stays the same between runs. Used unless it's taken
# by another program; then any free port is used.
DEFAULT_PORT = 8765


def data_dir() -> Path:
    """Where learner data is kept: per user, and never inside the installed app."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "MathTutor"
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / APP_ID


def bundle_dir() -> Path:
    """The folder holding the app's files: PyInstaller's unpacked bundle, or this checkout."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent


def frontend_dist() -> Path:
    if getattr(sys, "frozen", False):
        return bundle_dir() / "frontend" / "dist"
    return bundle_dir().parent / "frontend" / "dist"


def is_tutor_running(port: int, timeout: float = 1.0) -> bool:
    """True when this app (not some other program) answers on the port."""
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/health", timeout=timeout) as res:
            return json.load(res).get("app") == APP_ID
    except (OSError, ValueError):
        return False


def port_is_free(port: int) -> bool:
    with socket.socket() as s:
        if sys.platform != "win32":
            # As uvicorn binds: a port only lingering after a recent server (TIME_WAIT)
            # is free. On Windows this option means something else, so it's left off.
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((HOST, port))
        except OSError:
            return False
    return True


def free_port() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


def port_file() -> Path:
    """Remembers the port in use, so a second launch finds the tutor on a fallback port."""
    return data_dir() / "port"


def saved_port() -> int | None:
    try:
        return int(port_file().read_text().strip())
    except (OSError, ValueError):
        return None


def open_when_ready(port: int, wait: float = 60.0) -> None:
    """Open the browser once the server answers, so the child never sees an error page."""
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if is_tutor_running(port):
            webbrowser.open(f"http://{HOST}:{port}/")
            return
        time.sleep(0.3)


def main() -> None:
    port = int(os.environ.get("MATH_TUTOR_PORT", DEFAULT_PORT))
    for running in dict.fromkeys(p for p in (saved_port(), port) if p):
        if is_tutor_running(running):
            webbrowser.open(f"http://{HOST}:{running}/")
            return
    if not port_is_free(port):
        port = free_port()
    port_file().parent.mkdir(parents=True, exist_ok=True)
    port_file().write_text(str(port))

    # Settings are read when `main` is imported, so set the paths first. A value the
    # user set themselves wins.
    os.environ.setdefault("DATABASE_PATH", str(data_dir() / "math_tutor.db"))
    os.environ.setdefault("FRONTEND_DIST", str(frontend_dist()))

    import uvicorn

    from main import app

    print(f"Math Tutor is running at http://{HOST}:{port}/", flush=True)
    print("Keep this window open while learners use the tutor. Close it to stop.", flush=True)
    threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()
    uvicorn.run(app, host=HOST, port=port, log_level="warning")


if __name__ == "__main__":
    main()
