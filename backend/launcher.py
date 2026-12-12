"""Start the tutor as a desktop app: run the server and open it in the browser.

This is what the installed app runs (the Start Menu shortcut on Windows, the app
menu entry on Linux). It also works from a checkout: `uv run python launcher.py`
after `npm run build` in `frontend/`.

- Learner data goes in the user's own data folder, because an installed app's folder
  can't be written to. See `data_dir()`.
- Opening the app again while it runs just opens the browser again, instead of
  starting a second server on the same database.
- The server only listens on this computer (127.0.0.1), unless ARCX_HOST=0.0.0.0
  (hub mode: tablets and phones on the same Wi-Fi connect). Hub mode refuses to
  start without a grown-ups PIN (ARCX_ADMIN_PIN). See `main()`.
- If Ollama is installed but the AI model isn't, the model is downloaded in the
  background (about 1 GB, once). Lessons work meanwhile: only the AI extras
  (word problems, varied feedback, "Ask me a maths question") wait for it.
- The installed app checks once whether a newer version is out (one request to
  GitHub, no learner data; ARCX_UPDATE_CHECK=0 turns it off), says so here,
  and tells teachers and parents in the web app. See services/updates.py.
- On Linux, the tutor opens in its own app window when Chrome, Chromium, Brave or
  Edge is installed normally, with speech switched on: these browsers only use the
  computer's voices (speech-dispatcher) with `--enable-speech-dispatcher`, so
  "Read aloud" would be missing otherwise. See `open_tutor()`.
- `--after-update` is how the Windows installer starts the new version after
  "Update now": it waits for the old version to close and doesn't open another
  browser tab, because the old tab reloads itself. See services/update_installer.py.
- `--install-ai` installs Ollama later, for when the installer couldn't (no internet,
  or it was closed part way). The download picks up where it stopped. On Windows the
  Start Menu has an "Install the AI helper" shortcut for this. See `install_ai()`.
- `--reset-pins` forgets the grown-ups PINs chosen in the app, so new ones can be
  chosen (a forgotten PIN), and turns "Let tablets and phones connect" off until
  then. Learners are kept. See `_reset_pins_command()`.
- `--benchmark` measures this computer and the AI's speed, and prints a report to send
  back (Windows: "Measure this computer" in the Start Menu). See eval/benchmark.py.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from services import hub_cert, hub_network, hub_pin
from services.downloads import download
from services.hub_network import lan_addresses

APP_ID = "arcx"
# Where this computer finds the tutor. In hub mode it also listens on the network.
HOST = "127.0.0.1"
# Set when serving HTTPS: trusts this hub's own CA, to check on our own server.
_https: ssl.SSLContext | None = None


def tutor_url(port: int, host: str = HOST) -> str:
    return f"{'https' if _https else 'http'}://{host}:{port}/"


OLLAMA_WINDOWS_SETUP = "https://ollama.com/download/OllamaSetup.exe"
OLLAMA_LINUX_COMMAND = "curl -fsSL https://ollama.com/install.sh | sh"


def data_dir(windows_name: str = "ARCx", linux_name: str = APP_ID) -> Path:
    """Where learner data is kept: per user, and never inside the installed app."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / windows_name
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / linux_name


def adopt_old_database(new: Path) -> None:
    """Up to 0.18 the app was called Math Tutor and kept its learners elsewhere. On the
    first start after updating, copy them over; the old files stay as a backup."""
    old = data_dir("MathTutor", "math-tutor") / "math_tutor.db"
    if new.exists() or not old.exists():
        return
    new.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal"):  # after a crash, the last answers are still in -wal
        if (src := Path(f"{old}{suffix}")).exists():
            shutil.copy2(src, f"{new}{suffix}")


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
        url = f"{tutor_url(port)}health"
        with urllib.request.urlopen(url, timeout=timeout, context=_https) as res:
            return json.load(res).get("app") == APP_ID
    except (OSError, ValueError):
        return False


def port_is_free(port: int, host: str = HOST) -> bool:
    with socket.socket() as s:
        if sys.platform != "win32":
            # As uvicorn binds: a port only lingering after a recent server (TIME_WAIT)
            # is free. On Windows this option means something else, so it's left off.
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError:
            return False
    return True


def free_port(host: str = HOST) -> int:
    with socket.socket() as s:
        s.bind((host, 0))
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
        if ollama_installed():
            say(
                "The AI helper (Ollama) isn't running, so word problems and 'Ask me a maths "
                "question' are off. Lessons work as normal. See docs/INSTALL.md to switch it on."
            )
        else:
            say(
                "The AI helper (Ollama) isn't installed, so word problems and 'Ask me a maths "
                f"question' are off. Lessons work as normal. {INSTALL_AI_HOW}"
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


INSTALL_AI_HOW = (
    "To install it, open 'Install the AI helper' from the Start Menu."
    if sys.platform == "win32"
    else f"To install it, run: {OLLAMA_LINUX_COMMAND}"
)


def ollama_windows_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    return base / "Programs" / "Ollama"


def ollama_installed() -> bool:
    """True when Ollama is fully installed, not just part way.

    On Windows, Ollama's installer writes its uninstaller last, so an install that was
    cut off (closed window, power cut) has `ollama.exe` but no `unins000.exe`. Such a
    half install counts as missing, so it gets installed again.
    """
    if sys.platform == "win32":
        folder = ollama_windows_dir()
        if (folder / "ollama.exe").exists():
            return (folder / "unins000.exe").exists()
    return shutil.which("ollama") is not None


def ollama_running(host: str) -> bool:
    try:
        with urllib.request.urlopen(f"{host.rstrip('/')}/api/version", timeout=2):
            return True
    except OSError:
        return False


def install_ai(say=print) -> bool:
    """Install Ollama if it's missing or half installed, then download the AI model.

    Safe to run again: whatever finished is kept. Returns True when the AI is ready.
    """
    from config import settings

    host = settings.OLLAMA_BASE_URL
    if ollama_installed():
        say("The AI helper (Ollama) is already installed.")
    elif sys.platform != "win32":
        say("To install the AI helper (Ollama), run this in a terminal. It asks for your password.")
        say(f"  {OLLAMA_LINUX_COMMAND}")
        return False
    else:
        say("Downloading the AI helper (Ollama). This needs the internet and can take a while.")
        setup = data_dir() / "downloads" / "OllamaSetup.exe"
        if not download(OLLAMA_WINDOWS_SETUP, setup, say=say):
            say(
                "Couldn't download the AI helper. Check the internet connection, then open "
                "'Install the AI helper' again. It carries on from where it stopped."
            )
            return False
        say("Installing the AI helper (Ollama)...")
        # Waits for the installer only, not the Ollama app it starts at the end.
        code = subprocess.run(
            [str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=False
        ).returncode
        if code != 0 or not ollama_installed():
            say(f"The AI helper didn't install (code {code}). Please try again.")
            return False
        setup.unlink(missing_ok=True)
        say("The AI helper is installed.")

    # The installer starts Ollama; give it a moment, or start it ourselves.
    if not ollama_running(host) and sys.platform == "win32":
        app = ollama_windows_dir() / "ollama app.exe"
        if app.exists():
            subprocess.Popen([str(app)])
    deadline = time.monotonic() + 60
    while not ollama_running(host) and time.monotonic() < deadline:
        time.sleep(1)
    ensure_model(host, settings.OLLAMA_MODEL, say=say)
    return ollama_running(host)


def _install_ai_command() -> None:
    """The "Install the AI helper" shortcut: install, report, and wait before closing."""
    ready = install_ai(say=lambda line: print(line, flush=True))
    if ready:
        print("Done. Open ARCx to use word problems and 'Ask me a maths question'.")
    if sys.stdin and sys.stdin.isatty():
        input("Press Enter to close this window.")


def check_for_update(say=print) -> None:
    """Look for a newer version, and say so in this window. Never raises."""
    from services import updates

    found = updates.check()
    if found:
        say(
            f"ARCx {found.version} is available (this is {updates.VERSION}). "
            f"Teachers and parents can see how to update in 'For teachers and parents'."
        )


# Chromium-family browsers, best first. Each needs a flag to use Linux's voices.
LINUX_APP_BROWSERS = [
    "google-chrome-stable",
    "google-chrome",
    "chromium",
    "chromium-browser",
    "brave-browser",
    "microsoft-edge-stable",
    "microsoft-edge",
]


def _sandboxed(path: str) -> bool:
    """Snap and Flatpak browsers can't reach the computer's voices, flag or not."""
    real = os.path.realpath(path)
    if real.startswith("/snap/") or "/flatpak/" in real:
        return True
    try:  # Ubuntu's /usr/bin/chromium-browser is a script that starts the snap
        with open(real, "rb") as f:
            head = f.read(4096)
    except OSError:
        return False
    return head.startswith(b"#!") and b"snap" in head


def app_browser() -> str | None:
    """A normally installed Chromium-family browser on Linux, or None."""
    if sys.platform != "linux":
        return None
    for name in LINUX_APP_BROWSERS:
        path = shutil.which(name)
        if path and not _sandboxed(path):
            return path
    return None


def open_tutor(url: str) -> None:
    """Open the tutor, on Linux in its own window with the computer's voices switched on.

    The window uses its own profile (in the data folder), so the speech flag works
    even when that browser is already open, and the tutor doesn't share bookmarks
    or logins with it. A BROWSER the user set themselves always wins.
    """
    browser = None if os.environ.get("BROWSER") else app_browser()
    if browser:
        try:
            subprocess.Popen(
                [
                    browser,
                    f"--user-data-dir={data_dir() / 'browser'}",
                    "--enable-speech-dispatcher",
                    "--no-first-run",
                    "--no-default-browser-check",
                    f"--app={url}",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return
        except OSError:
            pass  # fall back to the default browser
    webbrowser.open(url)


def has_screen() -> bool:
    """False on a Linux computer with no desktop, such as a hub built from the image."""
    return sys.platform != "linux" or bool(
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    )


def open_when_ready(port: int, wait: float = 60.0) -> None:
    """Open the browser once the server answers, so the child never sees an error page."""
    if not has_screen():
        return
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if is_tutor_running(port):
            open_tutor(tutor_url(port))
            return
        time.sleep(0.3)


def wait_until_closed(ports: list[int], wait: float = 30.0) -> None:
    """Give the old version a moment to close after starting the update."""
    deadline = time.monotonic() + wait
    while any(is_tutor_running(p) for p in ports) and time.monotonic() < deadline:
        time.sleep(0.5)


def _benchmark_command() -> None:
    """The "Measure this computer" shortcut: measure, report, and wait before closing."""
    from eval import benchmark

    benchmark.main()
    if sys.stdin and sys.stdin.isatty():
        input("Press Enter to close this window.")


def _reset_pins_command(path: Path) -> None:
    """Forget the grown-ups PINs chosen in the app, for when nobody remembers them. Tablets
    are switched off too: without a PIN, hub mode would refuse to start."""
    from services import pins  # imports config: only after DATABASE_PATH is set
    from services.db import Database

    db = Database(path)
    db.init()
    forgot = pins.reset(db)
    hub_network.save(path, False)
    print(f"Forgot {forgot} PINs. Open ARCx and choose new ones under For teachers and parents.")
    print("Tablets and phones can't connect until then: tick the box under This computer again.")


def main() -> None:
    if "--install-ai" in sys.argv[1:]:
        _install_ai_command()
        return
    if "--benchmark" in sys.argv[1:]:
        _benchmark_command()
        return
    # Settings are read when `config` is imported, so set the paths first. A value the
    # user set themselves wins.
    if "DATABASE_PATH" not in os.environ:
        adopt_old_database(data_dir() / "arcx.db")
    os.environ.setdefault("DATABASE_PATH", str(data_dir() / "arcx.db"))
    os.environ.setdefault("FRONTEND_DIST", str(frontend_dist()))
    hub_network.load(Path(os.environ["DATABASE_PATH"]))  # "Let tablets and phones connect"
    if "--reset-pins" in sys.argv[1:]:
        _reset_pins_command(Path(os.environ["DATABASE_PATH"]))
        return
    from config import Settings

    settings = Settings()  # read now, so ARCX_* set after import still count
    host, port = settings.ARCX_HOST, settings.ARCX_PORT
    has_pin = settings.ARCX_ADMIN_PIN is not None or hub_network.pin_chosen(settings.DATABASE_PATH)
    if refusal := hub_pin.lan_refusal(host, has_pin):
        sys.exit(refusal)
    https = {}
    if settings.ARCX_HTTPS:
        try:
            cert, key, ca = hub_cert.ensure(
                settings.DATABASE_PATH.parent / "https", lan_addresses()
            )
        except hub_cert.CertError as e:
            print(f"{e} Using http for now.", flush=True)
        else:
            global _https
            _https = ssl.create_default_context(cafile=ca)
            https = {"ssl_certfile": str(cert), "ssl_keyfile": str(key)}

    after_update = "--after-update" in sys.argv[1:]
    ports = list(dict.fromkeys(p for p in (saved_port(), port) if p))
    if after_update:
        wait_until_closed(ports)
    for running in ports:
        if is_tutor_running(running):
            open_tutor(tutor_url(running))
            return
    if not port_is_free(port, host):
        port = free_port(host)
    port_file().parent.mkdir(parents=True, exist_ok=True)
    port_file().write_text(str(port))

    import uvicorn

    from main import app

    print(f"ARCx is running at {tutor_url(port)}", flush=True)
    if host != HOST:
        addresses = lan_addresses()
        for address in addresses:
            print(f"Other devices on this network can open {tutor_url(port, address)}", flush=True)
        if not addresses:
            print("Other devices: use this computer's network address, port", port, flush=True)
        if _https:
            print(
                "Each phone or tablet trusts this hub once: open the address above, then "
                "api/hub/ca.crt, and install it as a CA certificate (see docs/SETUP.md).",
                flush=True,
            )
    print("Keep this window open while learners use the tutor. Close it to stop.", flush=True)
    if not after_update:  # after an update, the open tab reloads itself
        threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()
    threading.Thread(
        target=ensure_model,
        args=(settings.OLLAMA_BASE_URL, settings.OLLAMA_MODEL),
        kwargs={"say": lambda line: print(line, flush=True)},
        daemon=True,
    ).start()
    # Only the installed app: a checkout updates with git.
    if getattr(sys, "frozen", False) and settings.ARCX_UPDATE_CHECK:
        threading.Thread(
            target=check_for_update,
            kwargs={"say": lambda line: print(line, flush=True)},
            daemon=True,
        ).start()
    uvicorn.run(app, host=host, port=port, log_level="warning", **https)


if __name__ == "__main__":
    main()
