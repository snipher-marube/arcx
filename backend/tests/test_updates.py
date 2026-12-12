"""Telling teachers and parents about a newer version."""

import threading
import tomllib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import launcher
from main import app
from services import updates
from version import VERSION

client = TestClient(app)


@pytest.fixture(autouse=True)
def _forget_updates():
    updates.latest = None
    yield
    updates.latest = None


def test_the_version_matches_pyproject():
    pyproject = tomllib.loads((Path(__file__).parent.parent / "pyproject.toml").read_text())
    assert pyproject["project"]["version"] == VERSION
    assert app.version == VERSION


@pytest.mark.parametrize(
    ("newer", "older"), [("0.1.2", "0.1.1"), ("0.2.0", "0.1.9"), ("0.10.0", "0.9.0")]
)
def test_versions_compare_as_numbers(newer, older):
    assert updates.parse_version(newer) > updates.parse_version(older)


def test_each_system_gets_its_own_installer():
    assert updates.installer_name("0.2.0", "win32") == "ARCxSetup-0.2.0.exe"
    assert updates.installer_name("0.2.0", "linux") == "arcx_0.2.0_amd64.deb"


def test_a_newer_release_is_remembered_with_its_links(monkeypatch):
    monkeypatch.setattr(updates.sys, "platform", "win32")
    found = updates.check(current="0.1.1", find_latest=lambda: "0.2.0")
    assert found == updates.latest
    assert found.version == "0.2.0"
    assert found.page_url == f"https://github.com/{updates.REPO}/releases/tag/v0.2.0"
    assert found.download_url == (
        f"https://github.com/{updates.REPO}/releases/download/v0.2.0/ARCxSetup-0.2.0.exe"
    )


@pytest.mark.parametrize("newest", ["0.1.1", "0.1.0", None])
def test_the_same_or_an_older_release_or_no_answer_is_not_an_update(newest):
    assert updates.check(current="0.1.1", find_latest=lambda: newest) is None
    assert updates.latest is None


def test_a_hub_never_asks_github(monkeypatch):
    monkeypatch.setattr(updates.settings, "ARCX_HOST", "0.0.0.0")
    asked = []
    assert updates.check(current="0.1.1", find_latest=lambda: asked.append(1) or "0.2.0") is None
    assert asked == [] and updates.latest is None


def test_a_failing_check_never_raises():
    def broken():
        raise RuntimeError("boom")

    assert updates.check(find_latest=broken) is None


def _github(status, location=None):
    """A stand-in for github.com/<repo>/releases/latest."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self):
            seen.append(self.headers.get("User-Agent"))
            self.send_response(status)
            if location:
                self.send_header("Location", location)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/releases/latest", seen


@pytest.mark.parametrize(
    ("status", "location", "version"),
    [
        (302, f"https://github.com/{updates.REPO}/releases/tag/v0.2.0", "0.2.0"),
        (302, f"https://github.com/{updates.REPO}/releases", None),  # no releases
        (302, f"https://github.com/{updates.REPO}/releases/tag/nightly", None),
        (200, None, None),
        (404, None, None),
    ],
)
def test_the_latest_version_is_read_from_the_redirect(monkeypatch, status, location, version):
    server, url, seen = _github(status, location)
    monkeypatch.setattr(updates, "LATEST_URL", url)
    try:
        assert updates.latest_version() == version
    finally:
        server.shutdown()
    assert seen == [f"arcx/{VERSION}"]  # names the app, nothing about the user


def test_without_internet_there_is_no_version(monkeypatch):
    with socket_closed() as url:
        monkeypatch.setattr(updates, "LATEST_URL", url)
        assert updates.latest_version(timeout=2) is None


class socket_closed:
    """A URL on a port nothing listens on."""

    def __enter__(self):
        import socket

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        return f"http://127.0.0.1:{port}/releases/latest"

    def __exit__(self, *args):
        return False


def test_the_api_says_up_to_date_when_nothing_was_found():
    body = client.get("/api/update").json()
    assert body["current"] == VERSION and body["available"] is None


def test_the_api_shows_a_found_update():
    updates.check(current="0.1.1", find_latest=lambda: "9.0.0")
    body = client.get("/api/update").json()
    assert body["current"] == VERSION
    assert body["available"]["version"] == "9.0.0"
    assert body["available"]["page_url"].endswith("/releases/tag/v9.0.0")


def test_the_launcher_says_when_an_update_is_out(monkeypatch):
    monkeypatch.setattr(updates, "check", lambda: updates.Update("9.0.0", "page", "download"))
    said = []
    launcher.check_for_update(say=said.append)
    assert said and "ARCx 9.0.0 is available" in said[0]


def test_the_launcher_says_nothing_when_up_to_date(monkeypatch):
    monkeypatch.setattr(updates, "check", lambda: None)
    said = []
    launcher.check_for_update(say=said.append)
    assert said == []
