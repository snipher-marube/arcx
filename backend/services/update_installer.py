"""One-click update on Windows: download the new installer, check it, run it.

A teacher or parent presses "Update now" in "For teachers and parents". Then:

1. The new installer is downloaded into the data folder, carrying on after a
   break (services/downloads.py).
2. It is checked against the release's SHA256SUMS file, published by the release
   workflow. A file that doesn't match, or a release without SHA256SUMS, is never run.
3. The installer is started on its own (so it outlives this app), with switches
   that install over this version without questions and skip Ollama.
4. This app closes, so its files can be replaced. The installer starts the new
   version with `--after-update`, which doesn't open another browser tab: the
   tab that pressed "Update now" waits and reloads (see LearnerPicker.vue).

Learner data is in the user's data folder, never the app folder, so it's kept.
Only the installed app on Windows can do this. Linux needs `sudo apt`, so the
web app shows the command instead.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from services import updates
from services.downloads import download
from version import VERSION

# The installer's switches for an update. See packaging/windows/math-tutor.iss.
INSTALLER_ARGS = [
    "/SILENT",  # a progress window, no questions
    "/SUPPRESSMSGBOXES",
    "/NORESTART",
    "/CLOSEAPPLICATIONS",  # in case this app is still closing
    "/SKIPOLLAMA=1",  # the AI helper is its own Start Menu item
    "/RESTARTAFTERUPDATE=1",  # start the new version when done
]


def can_install(platform: str | None = None, frozen: bool | None = None) -> bool:
    """Only the installed app on Windows updates itself."""
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    return frozen and (platform or sys.platform) == "win32"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def expected_sha256(sums: str, filename: str) -> str | None:
    """The checksum for `filename` in a `sha256sum` style file ("<hash>  <name>")."""
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == filename and len(parts[0]) == 64:
            return parts[0].lower()
    return None


def fetch_text(url: str, timeout: float = 30.0) -> str | None:
    request = urllib.request.Request(url, headers={"User-Agent": f"math-tutor/{VERSION}"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as res:
            return res.read(64 * 1024).decode("utf-8", "replace")
    except OSError:
        return None


def start_detached(args: list[str]) -> None:
    """Start a program that keeps running after this app closes."""
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(args, creationflags=flags, close_fds=True)


def close_app_soon() -> None:
    """Close this app after a moment, so the browser gets its answer first."""
    threading.Timer(1.5, os._exit, (0,)).start()


class Installer:
    """The one update in progress. The web app reads `state`, `percent` and `message`.

    `download_file`, `fetch`, `start` and `close_app` are the steps that touch the
    outside world; tests replace them.
    """

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.download_file = download
        self.fetch = fetch_text
        self.start = start_detached
        self.close_app = close_app_soon
        self.state = "idle"  # idle | downloading | installing | failed
        self.percent: int | None = None
        self.message: str | None = None
        self._lock = threading.Lock()

    def begin(self, update: updates.Update) -> bool:
        """Start updating in the background. False if an update is already running."""
        with self._lock:
            if self.state in ("downloading", "installing"):
                return False
            self.state, self.percent, self.message = "downloading", 0, None
        threading.Thread(target=self.run, args=(update,), daemon=True).start()
        return True

    def _fail(self, message: str) -> None:
        self.state, self.percent, self.message = "failed", None, message

    def _progress(self, line: str) -> None:
        # downloads.download says "  Downloaded 40%" every 10%.
        text = line.strip()
        if text.startswith("Downloaded ") and text.endswith("%"):
            self.percent = int(text.removeprefix("Downloaded ").removesuffix("%"))

    def run(self, update: updates.Update) -> None:
        name = update.download_url.rsplit("/", 1)[-1]
        sums = self.fetch(update.download_url.rsplit("/", 1)[0] + "/SHA256SUMS")
        expected = expected_sha256(sums or "", name)
        if expected is None:
            self._fail(
                "Couldn't check this update, so it wasn't installed. Check the internet "
                "connection and try again, or download it yourself."
            )
            return
        setup = self.data_dir / "downloads" / name
        if not self.download_file(update.download_url, setup, say=self._progress):
            self._fail(
                "The download stopped. Check the internet connection and press "
                "Update now again: it carries on from where it stopped."
            )
            return
        if sha256_of(setup) != expected:
            setup.unlink(missing_ok=True)
            self._fail("The downloaded file was damaged, so it wasn't installed. Please try again.")
            return
        self.state, self.percent = "installing", 100
        try:
            self.start([str(setup), *INSTALLER_ARGS])
        except OSError:
            self._fail("Couldn't start the installer. Please try again, or download it yourself.")
            return
        self.close_app()
