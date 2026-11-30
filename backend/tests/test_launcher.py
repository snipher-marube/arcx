"""The desktop launcher: where data goes, and not starting the tutor twice."""

import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

import launcher


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    """Keep the port file and the paths `main` sets away from the real ones."""
    monkeypatch.setattr(launcher, "port_file", lambda: tmp_path / "port")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "math_tutor.db"))
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "dist"))


def test_data_dir_on_linux_follows_xdg(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", "/home/amina/.data")
    assert launcher.data_dir() == Path("/home/amina/.data/math-tutor")


def test_data_dir_on_linux_defaults_to_local_share(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    assert launcher.data_dir() == Path.home() / ".local" / "share" / "math-tutor"


def test_data_dir_on_windows_uses_local_app_data(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", "/Users/amina/AppData/Local")
    assert launcher.data_dir() == Path("/Users/amina/AppData/Local/MathTutor")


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
        (b'{"status": "ok", "app": "math-tutor"}', True),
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
    server = _serve(b'{"app": "math-tutor"}')
    opened = []
    monkeypatch.setenv("MATH_TUTOR_PORT", str(server.server_port))
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    monkeypatch.setattr("uvicorn.run", lambda *a, **k: pytest.fail("started a second server"))
    try:
        launcher.main()
    finally:
        server.shutdown()
        server.server_close()
    assert opened == [f"http://127.0.0.1:{server.server_port}/"]


def test_a_second_launch_finds_the_tutor_on_a_fallback_port(monkeypatch):
    server = _serve(b'{"app": "math-tutor"}')
    launcher.port_file().write_text(str(server.server_port))
    opened = []
    monkeypatch.setenv("MATH_TUTOR_PORT", str(launcher.free_port()))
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
    monkeypatch.setenv("MATH_TUTOR_PORT", str(other.server_port))
    monkeypatch.setattr(launcher, "open_when_ready", lambda port: None)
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
