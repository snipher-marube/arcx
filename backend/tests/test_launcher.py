"""The desktop launcher: where data goes, and not starting the tutor twice."""

import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from ollama import ListResponse, ProgressResponse, ResponseError

import launcher

# The real one, before the fixture below turns it off for the other tests.
REAL_APP_BROWSER = launcher.app_browser


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    """Keep the port file and the paths `main` sets away from the real ones."""
    monkeypatch.setattr(launcher, "port_file", lambda: tmp_path / "port")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "arcx.db"))
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "dist"))
    # Never open a real browser window from a test.
    monkeypatch.setattr(launcher, "app_browser", lambda: None)


def test_data_dir_on_linux_follows_xdg(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", "/home/amina/.data")
    assert launcher.data_dir() == Path("/home/amina/.data/arcx")


def test_data_dir_on_linux_defaults_to_local_share(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    assert launcher.data_dir() == Path.home() / ".local" / "share" / "arcx"


def test_data_dir_on_windows_uses_local_app_data(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", "/Users/amina/AppData/Local")
    assert launcher.data_dir() == Path("/Users/amina/AppData/Local/ARCx")


def _old_install(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    old = tmp_path / "math-tutor"
    old.mkdir()
    (old / "math_tutor.db").write_bytes(b"learners")
    (old / "math_tutor.db-wal").write_bytes(b"last answers")
    return old


def test_learners_from_math_tutor_are_copied_once_and_kept(monkeypatch, tmp_path):
    old = _old_install(monkeypatch, tmp_path)
    new = launcher.data_dir() / "arcx.db"
    launcher.adopt_old_database(new)
    assert new.read_bytes() == b"learners"
    assert Path(f"{new}-wal").read_bytes() == b"last answers"
    assert (old / "math_tutor.db").exists()  # the old copy stays as a backup
    new.write_bytes(b"newer")
    launcher.adopt_old_database(new)
    assert new.read_bytes() == b"newer"  # never copied over ARCx's own learners


def test_nothing_to_adopt_on_a_fresh_install(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    launcher.adopt_old_database(tmp_path / "arcx" / "arcx.db")
    assert not (tmp_path / "arcx").exists()


def test_windows_looks_in_the_old_mathtutor_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    (tmp_path / "MathTutor").mkdir()
    (tmp_path / "MathTutor" / "math_tutor.db").write_bytes(b"learners")
    launcher.adopt_old_database(launcher.data_dir() / "arcx.db")
    assert (tmp_path / "ARCx" / "arcx.db").read_bytes() == b"learners"


def test_from_a_checkout_the_built_app_is_next_to_the_backend():
    assert launcher.frontend_dist() == Path(launcher.__file__).resolve().parent.parent / (
        "frontend/dist"
    )


def _serve(body: bytes):
    """A tiny server on a free port that answers /health with `body`."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer((launcher.HOST, 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.mark.parametrize(
    ("body", "ours"),
    [
        (b'{"status": "ok", "app": "arcx"}', True),
        (b'{"status": "ok"}', False),  # another program's health check
        (b"<html>hello</html>", False),  # not JSON at all
    ],
)
def test_only_this_tutor_counts_as_running(body, ours):
    server = _serve(body)
    try:
        assert launcher.is_tutor_running(server.server_port) is ours
        assert not launcher.port_is_free(server.server_port)
    finally:
        server.shutdown()
        server.server_close()


def test_nothing_on_the_port_means_not_running():
    port = launcher.free_port()
    assert not launcher.is_tutor_running(port, timeout=0.2)
    assert launcher.port_is_free(port)


def test_a_second_launch_only_opens_the_browser(monkeypatch):
    server = _serve(b'{"app": "arcx"}')
    opened = []
    monkeypatch.setenv("ARCX_PORT", str(server.server_port))
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    monkeypatch.setattr("uvicorn.run", lambda *a, **k: pytest.fail("started a second server"))
    try:
        launcher.main()
    finally:
        server.shutdown()
        server.server_close()
    assert opened == [f"http://127.0.0.1:{server.server_port}/"]


def test_a_second_launch_finds_the_tutor_on_a_fallback_port(monkeypatch):
    server = _serve(b'{"app": "arcx"}')
    launcher.port_file().write_text(str(server.server_port))
    opened = []
    monkeypatch.setenv("ARCX_PORT", str(launcher.free_port()))
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    monkeypatch.setattr("uvicorn.run", lambda *a, **k: pytest.fail("started a second server"))
    try:
        launcher.main()
    finally:
        server.shutdown()
        server.server_close()
    assert opened == [f"http://127.0.0.1:{server.server_port}/"]


def test_a_taken_port_falls_back_and_is_saved(monkeypatch):
    other = _serve(b'{"status": "ok"}')  # another program on the tutor's port
    started = {}
    monkeypatch.setenv("ARCX_PORT", str(other.server_port))
    monkeypatch.setattr(launcher, "open_when_ready", lambda port: None)
    monkeypatch.setattr(launcher, "ensure_model", lambda *a, **k: None)  # not the real Ollama
    monkeypatch.setattr("uvicorn.run", lambda app, host, port, **k: started.update(port=port))
    try:
        launcher.main()
    finally:
        other.shutdown()
        other.server_close()
    assert started["port"] != other.server_port
    assert launcher.saved_port() == started["port"]


def test_a_bad_port_file_is_ignored():
    launcher.port_file().write_text("not a port")
    assert launcher.saved_port() is None


def test_free_port_is_bindable():
    port = launcher.free_port()
    with socket.socket() as s:
        s.bind((launcher.HOST, port))


# --- The AI model ------------------------------------------------------------------


class FakeOllama:
    """Stands in for ollama.Client: `models` installed, `pull` yields `progress`."""

    def __init__(self, models=(), progress=(), down=False, pull_error=None):
        self.models, self.progress, self.down, self.pull_error = models, progress, down, pull_error
        self.pulled = []

    def __call__(self, host):
        return self

    def list(self):
        if self.down:
            raise ConnectionError("Failed to connect to Ollama")
        return ListResponse(models=[ListResponse.Model(model=m) for m in self.models])

    def pull(self, model, stream):
        self.pulled.append(model)
        yield from self.progress
        if self.pull_error:
            raise self.pull_error


def _ensure(monkeypatch, fake, model="qwen2.5:1.5b"):
    monkeypatch.setattr("ollama.Client", fake)
    said = []
    launcher.ensure_model("http://localhost:11434", model, say=said.append)
    return said


def test_an_installed_model_is_not_downloaded(monkeypatch):
    fake = FakeOllama(models=["qwen2.5:1.5b"])
    assert _ensure(monkeypatch, fake) == []
    assert fake.pulled == []


def test_a_model_listed_as_latest_counts_as_installed(monkeypatch):
    fake = FakeOllama(models=["llama3:latest"])
    assert _ensure(monkeypatch, fake, model="llama3") == []


def test_a_missing_model_is_downloaded_showing_progress_every_ten_percent(monkeypatch):
    steps = [ProgressResponse(status="pulling manifest")] + [
        ProgressResponse(status="pulling", total=1000, completed=c) for c in range(0, 1001, 25)
    ]
    fake = FakeOllama(progress=steps)
    said = _ensure(monkeypatch, fake)
    assert fake.pulled == ["qwen2.5:1.5b"]
    assert said[0].startswith("Downloading the AI model (qwen2.5:1.5b")
    assert said[1:-1] == [f"  AI model: {p}%" for p in range(0, 101, 10)]
    assert said[-1] == "The AI model is ready."


def test_without_ollama_lessons_still_work(monkeypatch):
    monkeypatch.setattr(launcher, "ollama_installed", lambda: True)
    (line,) = _ensure(monkeypatch, FakeOllama(down=True))
    assert "isn't running" in line and "Lessons work as normal" in line


def test_when_ollama_is_missing_it_says_how_to_install_it(monkeypatch):
    monkeypatch.setattr(launcher, "ollama_installed", lambda: False)
    (line,) = _ensure(monkeypatch, FakeOllama(down=True))
    assert "isn't installed" in line and "Lessons work as normal" in line
    assert launcher.INSTALL_AI_HOW in line


def test_a_failed_download_is_reported_not_raised(monkeypatch):
    fake = FakeOllama(pull_error=ResponseError("pull model manifest: file does not exist"))
    said = _ensure(monkeypatch, fake)
    assert said[-1].startswith("Couldn't download the AI model")
    assert "try again next time" in said[-1]


# --- Installing the AI helper later -------------------------------------------------


@pytest.fixture
def windows(monkeypatch, tmp_path):
    """Pretend to be Windows, with LOCALAPPDATA in a temporary folder."""
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(launcher.shutil, "which", lambda name: None)
    folder = tmp_path / "Programs" / "Ollama"
    folder.mkdir(parents=True)
    return folder


def test_a_full_windows_install_counts_as_installed(windows):
    (windows / "ollama.exe").touch()
    (windows / "unins000.exe").touch()
    assert launcher.ollama_installed()


def test_a_half_finished_windows_install_counts_as_missing(windows):
    # Ollama's installer writes its uninstaller last: no uninstaller, not finished.
    (windows / "ollama.exe").touch()
    assert not launcher.ollama_installed()


def test_no_ollama_on_windows_counts_as_missing(windows):
    assert not launcher.ollama_installed()


@pytest.mark.parametrize(("found", "installed"), [("/usr/local/bin/ollama", True), (None, False)])
def test_on_linux_ollama_is_found_on_the_path(monkeypatch, found, installed):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.setattr(launcher.shutil, "which", lambda name: found)
    assert launcher.ollama_installed() is installed


BODY = bytes(range(256)) * 400  # about 100 KB


def _file_server(ranges=True, cut_first_at=None, status=None):
    """Serves BODY. `ranges`: honour Range. `cut_first_at`: drop the first reply early."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.headers.get("Range"))
            if status:
                self.send_response(status)
                self.end_headers()
                return
            start = 0
            if ranges and self.headers.get("Range"):
                start = int(self.headers["Range"].removeprefix("bytes=").rstrip("-"))
                self.send_response(206)
            else:
                self.send_response(200)
            body = BODY[start:]
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if cut_first_at and len(seen) == 1:
                self.wfile.write(body[:cut_first_at])
                self.wfile.flush()
                self.close_connection = True
                return
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer((launcher.HOST, 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://{launcher.HOST}:{server.server_port}/OllamaSetup.exe", seen


def test_a_download_saves_the_file_and_shows_progress(tmp_path):
    server, url, _ = _file_server()
    said = []
    try:
        assert launcher.download(url, tmp_path / "setup.exe", say=said.append)
    finally:
        server.shutdown()
    assert (tmp_path / "setup.exe").read_bytes() == BODY
    assert not (tmp_path / "setup.exe.part").exists()
    assert said[-1] == "  Downloaded 100%"


def test_a_download_carries_on_from_what_an_earlier_try_kept(tmp_path):
    (tmp_path / "setup.exe.part").write_bytes(BODY[:40_000])
    server, url, seen = _file_server()
    try:
        assert launcher.download(url, tmp_path / "setup.exe", say=lambda _: None)
    finally:
        server.shutdown()
    assert seen == ["bytes=40000-"]
    assert (tmp_path / "setup.exe").read_bytes() == BODY


def test_a_dropped_connection_is_retried_from_where_it_stopped(tmp_path):
    server, url, seen = _file_server(cut_first_at=30_000)
    said = []
    try:
        assert launcher.download(url, tmp_path / "setup.exe", say=said.append, wait=0)
    finally:
        server.shutdown()
    assert seen == [None, "bytes=30000-"]
    assert (tmp_path / "setup.exe").read_bytes() == BODY
    assert any("stopped" in line for line in said)


def test_a_server_without_ranges_starts_the_file_again(tmp_path):
    (tmp_path / "setup.exe.part").write_bytes(b"old bytes")
    server, url, _ = _file_server(ranges=False)
    try:
        assert launcher.download(url, tmp_path / "setup.exe", say=lambda _: None)
    finally:
        server.shutdown()
    assert (tmp_path / "setup.exe").read_bytes() == BODY


def test_a_download_that_keeps_failing_gives_up_and_keeps_what_it_has(tmp_path):
    (tmp_path / "setup.exe.part").write_bytes(BODY[:10])
    server, url, seen = _file_server(status=500)
    try:
        ok = launcher.download(url, tmp_path / "setup.exe", say=lambda _: None, attempts=2, wait=0)
        assert not ok
    finally:
        server.shutdown()
    assert len(seen) == 2
    assert (tmp_path / "setup.exe.part").read_bytes() == BODY[:10]


def test_a_kept_part_that_cannot_be_continued_is_thrown_away(tmp_path):
    (tmp_path / "setup.exe.part").write_bytes(b"x")
    server, url, _ = _file_server(status=416)
    try:
        assert not launcher.download(url, tmp_path / "setup.exe", say=lambda _: None, attempts=1)
    finally:
        server.shutdown()
    assert not (tmp_path / "setup.exe.part").exists()


@pytest.fixture
def install(monkeypatch, tmp_path):
    """install_ai on 'Windows' with the download, installer and Ollama faked."""
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setattr(launcher, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(launcher, "ollama_running", lambda host: True)
    state = {"installed": False, "download_ok": True, "code": 0, "runs": [], "models": []}
    monkeypatch.setattr(launcher, "ollama_installed", lambda: state["installed"])

    def fake_download(url, dest, say):
        if state["download_ok"]:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b"setup")
        return state["download_ok"]

    def fake_run(args, check):
        state["runs"].append(args)
        state["installed"] = state["code"] == 0
        return subprocess.CompletedProcess(args, state["code"])

    monkeypatch.setattr(launcher, "download", fake_download)
    monkeypatch.setattr(launcher.subprocess, "run", fake_run)
    monkeypatch.setattr(
        launcher, "ensure_model", lambda host, model, say: state["models"].append(model)
    )
    return state


def test_install_ai_downloads_and_runs_the_ollama_installer_quietly(install, tmp_path):
    said = []
    assert launcher.install_ai(say=said.append)
    (args,) = install["runs"]
    assert args[0] == str(tmp_path / "downloads" / "OllamaSetup.exe")
    assert "/VERYSILENT" in args
    assert not (tmp_path / "downloads" / "OllamaSetup.exe").exists()  # tidied away
    assert install["models"]  # then the AI model
    assert "The AI helper is installed." in said


def test_install_ai_skips_the_installer_when_ollama_is_there(install):
    install["installed"] = True
    said = []
    assert launcher.install_ai(say=said.append)
    assert install["runs"] == []
    assert said[0] == "The AI helper (Ollama) is already installed."
    assert install["models"]


def test_install_ai_without_internet_says_to_try_again(install):
    install["download_ok"] = False
    said = []
    assert not launcher.install_ai(say=said.append)
    assert install["runs"] == []
    assert "carries on from where it stopped" in said[-1]


def test_install_ai_reports_a_failed_installer(install):
    install["code"] = 1
    said = []
    assert not launcher.install_ai(say=said.append)
    assert said[-1] == "The AI helper didn't install (code 1). Please try again."
    assert install["models"] == []


def test_install_ai_on_linux_gives_the_command(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.setattr(launcher, "ollama_installed", lambda: False)
    said = []
    assert not launcher.install_ai(say=said.append)
    assert said[-1].strip() == launcher.OLLAMA_LINUX_COMMAND


def test_the_install_ai_switch_installs_instead_of_starting_the_tutor(monkeypatch):
    called = []
    monkeypatch.setattr(launcher.sys, "argv", ["arcx", "--install-ai"])
    monkeypatch.setattr(launcher, "_install_ai_command", lambda: called.append(True))
    monkeypatch.setattr(launcher, "is_tutor_running", lambda port: pytest.fail("started the tutor"))
    launcher.main()
    assert called == [True]


# --- Starting again after "Update now" ----------------------------------------------


def test_after_an_update_it_waits_for_the_old_version_and_opens_no_new_tab(monkeypatch):
    port = launcher.free_port()
    waited, started, opened = [], {}, []
    monkeypatch.setattr(launcher.sys, "argv", ["arcx", "--after-update"])
    monkeypatch.setenv("ARCX_PORT", str(port))
    monkeypatch.setattr(launcher, "wait_until_closed", waited.append)
    monkeypatch.setattr(launcher, "open_when_ready", lambda port: opened.append(port))
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    monkeypatch.setattr(launcher, "ensure_model", lambda *a, **k: None)
    monkeypatch.setattr("uvicorn.run", lambda app, host, port, **k: started.update(port=port))
    launcher.main()
    assert waited == [[port]]
    assert started["port"] == port
    assert opened == []  # the old tab reloads itself


def test_waiting_for_the_old_version_stops_once_it_has_closed(monkeypatch):
    answers = iter([True, True, False])
    monkeypatch.setattr(launcher, "is_tutor_running", lambda port: next(answers))
    monkeypatch.setattr(launcher.time, "sleep", lambda s: None)
    launcher.wait_until_closed([8765])
    assert next(answers, "used up") == "used up"


def test_waiting_for_the_old_version_gives_up_in_the_end(monkeypatch):
    monkeypatch.setattr(launcher, "is_tutor_running", lambda port: True)
    launcher.wait_until_closed([8765], wait=0.2)  # returns instead of hanging


# --- Linux: its own window, with the computer's voices ------------------------------


@pytest.fixture
def linux_browsers(monkeypatch, tmp_path):
    """Pretend to be Linux with these browsers on the PATH: {name: file contents}."""
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()

    def install(**browsers):
        for name, body in browsers.items():
            (bin_dir / name).write_bytes(body)
        found = {n: str(bin_dir / n) for n in browsers}
        monkeypatch.setattr(launcher.shutil, "which", lambda name: found.get(name))

    return install


def test_on_linux_a_chromium_family_browser_is_used(linux_browsers, tmp_path):
    linux_browsers(**{"brave-browser": b"\x7fELF", "chromium": b"\x7fELF"})
    assert REAL_APP_BROWSER() == str(tmp_path / "bin" / "chromium")  # chromium comes first


def test_a_snap_wrapper_script_is_skipped(linux_browsers, tmp_path):
    linux_browsers(
        **{
            "chromium-browser": b'#!/bin/sh\nexec /snap/bin/chromium "$@"\n',
            "brave-browser": b"\x7fELF",
        }
    )
    assert REAL_APP_BROWSER() == str(tmp_path / "bin" / "brave-browser")


def test_snap_and_flatpak_paths_count_as_sandboxed():
    assert launcher._sandboxed("/snap/bin/chromium")
    assert launcher._sandboxed("/var/lib/flatpak/exports/bin/com.brave.Browser")


def test_no_chromium_family_browser_means_the_default_browser(linux_browsers):
    linux_browsers()
    assert REAL_APP_BROWSER() is None


def test_other_systems_use_the_default_browser(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    assert REAL_APP_BROWSER() is None


def test_the_tutor_opens_in_its_own_window_with_speech_on(monkeypatch, tmp_path):
    started = []
    monkeypatch.delenv("BROWSER", raising=False)
    monkeypatch.setattr(launcher, "app_browser", lambda: "/usr/bin/chromium")
    monkeypatch.setattr(launcher, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda args, **k: started.append(args))
    monkeypatch.setattr(launcher.webbrowser, "open", lambda url: pytest.fail("used the default"))
    launcher.open_tutor("http://127.0.0.1:8765/")
    (args,) = started
    assert args[0] == "/usr/bin/chromium"
    assert "--enable-speech-dispatcher" in args
    assert f"--user-data-dir={tmp_path / 'browser'}" in args
    assert args[-1] == "--app=http://127.0.0.1:8765/"


def test_a_browser_the_user_chose_wins(monkeypatch):
    opened = []
    monkeypatch.setenv("BROWSER", "firefox")
    monkeypatch.setattr(launcher, "app_browser", lambda: "/usr/bin/chromium")
    monkeypatch.setattr(
        launcher.subprocess, "Popen", lambda *a, **k: pytest.fail("ignored BROWSER")
    )
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    launcher.open_tutor("http://127.0.0.1:8765/")
    assert opened == ["http://127.0.0.1:8765/"]


def test_if_the_window_cannot_open_the_default_browser_is_used(monkeypatch):
    opened = []

    def broken(*a, **k):
        raise OSError("gone")

    monkeypatch.delenv("BROWSER", raising=False)
    monkeypatch.setattr(launcher, "app_browser", lambda: "/usr/bin/chromium")
    monkeypatch.setattr(launcher.subprocess, "Popen", broken)
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    launcher.open_tutor("http://127.0.0.1:8765/")
    assert opened == ["http://127.0.0.1:8765/"]


# --- Hub mode: listening on the network ----------------------------------------------


def _start(monkeypatch, capsys, **env) -> dict:
    """Run main() with these settings and return what uvicorn.run was given."""
    for key in ("ARCX_HOST", "ARCX_ADMIN_PIN"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("ARCX_PORT", str(launcher.free_port()))
    started = {}
    monkeypatch.setattr(launcher, "open_when_ready", lambda port: None)
    monkeypatch.setattr(launcher, "ensure_model", lambda *a, **k: None)
    monkeypatch.setattr(launcher, "lan_addresses", lambda: ["192.168.1.20"])
    monkeypatch.setattr("uvicorn.run", lambda app, host, port, **k: started.update(host=host))
    launcher.main()
    return started


def test_by_default_it_listens_on_this_computer_only(monkeypatch, capsys):
    assert _start(monkeypatch, capsys) == {"host": "127.0.0.1"}
    assert "Other devices" not in capsys.readouterr().out


def test_hub_mode_without_a_pin_refuses_to_start(monkeypatch, capsys):
    monkeypatch.setattr("uvicorn.run", lambda *a, **k: pytest.fail("started without a PIN"))
    with pytest.raises(SystemExit, match="ARCX_ADMIN_PIN"):
        _start(monkeypatch, capsys, ARCX_HOST="0.0.0.0")


def test_hub_mode_with_a_pin_listens_on_the_network_and_says_where(monkeypatch, capsys):
    started = _start(monkeypatch, capsys, ARCX_HOST="0.0.0.0", ARCX_ADMIN_PIN="2580")
    assert started == {"host": "0.0.0.0"}
    assert "http://192.168.1.20:" in capsys.readouterr().out


def test_lan_addresses_never_lists_loopback():
    assert all(not a.startswith("127.") for a in launcher.lan_addresses())


def test_a_computer_with_no_desktop_opens_no_browser(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setattr(launcher, "is_tutor_running", lambda port: pytest.fail("waited"))
    launcher.open_when_ready(8765)
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert launcher.has_screen()


def test_importing_the_launcher_reads_no_settings():
    """Settings are read when `config` is first imported; main() sets DATABASE_PATH and
    FRONTEND_DIST first, so importing the launcher must not import config."""
    code = "import sys, launcher; sys.exit('config' in sys.modules)"
    assert (
        subprocess.run([sys.executable, "-c", code], cwd=Path(launcher.__file__).parent).returncode
        == 0
    )


@pytest.mark.real_pins
def test_reset_pins_forgets_the_chosen_pins_and_keeps_learners(monkeypatch, tmp_path, capsys):
    from services import pins
    from services.db import Database

    path = tmp_path / "arcx.db"
    db = Database(path)
    db.init()
    pins.setup(db, "2580", "4713")
    launcher.hub_network.save(path, True)
    monkeypatch.setenv("DATABASE_PATH", str(path))
    monkeypatch.setenv("ARCX_HOST", "127.0.0.1")  # loading the switch mustn't leak
    monkeypatch.setattr(sys, "argv", ["arcx", "--reset-pins"])
    launcher.main()
    assert pins.needs_setup(db) and "Forgot 2 PINs" in capsys.readouterr().out
    assert not launcher.hub_network.saved(path)  # or hub mode would refuse to start
