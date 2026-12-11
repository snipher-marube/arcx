"""HTTPS on the hub: certificates made with openssl, served by the launcher."""

import shutil
import ssl
import subprocess
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

import launcher
from config import settings
from main import app
from services import hub_cert

needs_openssl = pytest.mark.skipif(shutil.which("openssl") is None, reason="no openssl")


@needs_openssl
def test_makes_a_ca_and_a_hub_certificate_it_signed(tmp_path):
    cert, key, ca = hub_cert.ensure(tmp_path, ["192.168.1.20"])
    verified = subprocess.run(
        ["openssl", "verify", "-CAfile", ca, cert], capture_output=True, text=True
    )
    assert verified.returncode == 0, verified.stderr
    text = subprocess.run(
        ["openssl", "x509", "-noout", "-text", "-in", cert], capture_output=True, text=True
    ).stdout
    assert "IP Address:192.168.1.20" in text and "DNS:localhost" in text
    assert (key.stat().st_mode & 0o777) == 0o600
    assert ((tmp_path / "ca.key").stat().st_mode & 0o777) == 0o600


@needs_openssl
def test_keeps_the_ca_and_makes_a_new_hub_certificate_when_the_address_changes(tmp_path):
    cert, _, ca = hub_cert.ensure(tmp_path, ["192.168.1.20"])
    ca_before, cert_before = ca.read_bytes(), cert.read_bytes()
    hub_cert.ensure(tmp_path, ["192.168.1.20"])
    assert cert.read_bytes() == cert_before  # nothing changed: kept as is
    hub_cert.ensure(tmp_path, ["10.0.0.5"])
    assert ca.read_bytes() == ca_before  # phones keep trusting the hub
    assert cert.read_bytes() != cert_before


@needs_openssl
def test_a_browser_that_trusts_the_ca_trusts_the_hub(tmp_path):
    cert, key, ca = hub_cert.ensure(tmp_path, [])

    class Hello(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"hello")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Hello)
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(cert, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"https://127.0.0.1:{server.server_port}/"
        trusting = ssl.create_default_context(cafile=ca)
        with urllib.request.urlopen(url, context=trusting, timeout=5) as res:
            assert res.read() == b"hello"
        with pytest.raises(urllib.error.URLError, match="CERTIFICATE_VERIFY_FAILED"):
            urllib.request.urlopen(url, context=ssl.create_default_context(), timeout=5)
    finally:
        server.shutdown()
        server.server_close()


def test_without_openssl_it_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(hub_cert.shutil, "which", lambda name: None)
    with pytest.raises(hub_cert.CertError, match="openssl"):
        hub_cert.ensure(tmp_path, [])


# --- The launcher and the CA download ---------------------------------------------------


def _start(monkeypatch, tmp_path, **env) -> dict:
    """Run the launcher in hub mode and return what uvicorn.run was given."""
    for key, value in {
        "ARCX_HOST": "0.0.0.0",
        "ARCX_ADMIN_PIN": "2580",
        "DATABASE_PATH": str(tmp_path / "arcx.db"),
        "ARCX_PORT": str(launcher.free_port()),
        **env,
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(launcher, "_https", None)
    monkeypatch.setattr(launcher, "port_file", lambda: tmp_path / "port")
    monkeypatch.setattr(launcher, "open_when_ready", lambda port: None)
    monkeypatch.setattr(launcher, "ensure_model", lambda *a, **k: None)
    monkeypatch.setattr(launcher, "lan_addresses", lambda: ["192.168.1.20"])
    started = {}
    monkeypatch.setattr("uvicorn.run", lambda app, **k: started.update(k))
    launcher.main()
    return started


@needs_openssl
def test_the_hub_serves_https_when_asked(monkeypatch, tmp_path, capsys):
    started = _start(monkeypatch, tmp_path, ARCX_HTTPS="1")
    assert started["ssl_certfile"] == str(tmp_path / "https" / "hub.crt")
    assert started["ssl_keyfile"] == str(tmp_path / "https" / "hub.key")
    out = capsys.readouterr().out
    assert "https://192.168.1.20:" in out and "ca.crt" in out


def test_without_openssl_the_hub_stays_on_http(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(hub_cert.shutil, "which", lambda name: None)
    started = _start(monkeypatch, tmp_path, ARCX_HTTPS="1")
    assert "ssl_certfile" not in started
    out = capsys.readouterr().out
    assert "Using http for now" in out and "http://192.168.1.20:" in out


def test_the_ca_certificate_is_offered_only_when_serving_https(monkeypatch, tmp_path):
    client = TestClient(app)
    monkeypatch.setattr(settings, "DATABASE_PATH", tmp_path / "arcx.db")
    monkeypatch.setattr(settings, "ARCX_HTTPS", False)
    assert client.get("/api/hub/ca.crt").status_code == 404
    monkeypatch.setattr(settings, "ARCX_HTTPS", True)
    assert client.get("/api/hub/ca.crt").status_code == 404  # not made yet
    (tmp_path / "https").mkdir()
    (tmp_path / "https" / "ca.crt").write_text("-----BEGIN CERTIFICATE-----\n")
    res = client.get("/api/hub/ca.crt")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/x-x509-ca-cert"
    assert res.text.startswith("-----BEGIN CERTIFICATE-----")
