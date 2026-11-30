"""Start the tutor as a desktop app: run the server and open it in the browser.

This is what the installed app runs (the Start Menu shortcut on Windows, the app
menu entry on Linux). It also works from a checkout: `uv run python launcher.py`
after `npm run build` in `frontend/`.

- Learner data goes in the user's own data folder, because an installed app's folder
  can't be written to. See `data_dir()`.
- Opening the app again while it runs just opens the browser again, instead of
  starting a second server on the same database.
- The server only listens on this computer (127.0.0.1), never the network.
- If Ollama is installed but the AI model isn't, the model is downloaded in the
  background (about 1 GB, once). Lessons work meanwhile: only the AI extras
  (word problems, varied feedback, "Ask me a maths question") wait for it.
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


def _model_names(names: list[str]) -> set[str]:
    """Ollama lists `llama3` as `llama3:latest`: accept both spellings."""
    return set(names) | {n.removesuffix(":latest") for n in names}


def ensure_model(host: str, model: str, say=print) -> None:
    """Download the AI model if Ollama is running and doesn't have it yet.

    Never raises: the tutor works without the AI, so problems are only reported.
    """
    import httpx
    from ollama import Client, ResponseError

    client = Client(host=host)
    try:
        installed = _model_names([m.model for m in client.list().models if m.model])
    except (ConnectionError, ResponseError, httpx.HTTPError):
        say(
            "The AI helper (Ollama) isn't running, so word problems and 'Ask me a maths "
            "question' are off. Lessons work as normal. See docs/INSTALL.md to switch it on."
        )
        return
    if model in installed:
        return

    say(
        f"Downloading the AI model ({model}). This happens only once and can take a while. "
        "Lessons work while it downloads."
    )
    shown = -1
    try:
        for progress in client.pull(model, stream=True):
            if progress.total and progress.completed is not None:
                percent = progress.completed * 100 // progress.total
                if percent // 10 > shown // 10:  # every 10%
                    say(f"  AI model: {percent}%")
                    shown = percent
    except (ConnectionError, ResponseError, httpx.HTTPError) as e:
        say(f"Couldn't download the AI model ({e}). It will try again next time.")
        return
    say("The AI model is ready.")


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
    from config import settings

    threading.Thread(
        target=ensure_model,
        args=(settings.OLLAMA_BASE_URL, settings.OLLAMA_MODEL),
        kwargs={"say": lambda line: print(line, flush=True)},
        daemon=True,
    ).start()
    uvicorn.run(app, host=HOST, port=port, log_level="warning")


if __name__ == "__main__":
    main()
