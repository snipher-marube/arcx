"""HTTPS for the hub (ARCX_HTTPS=1), with certificates made on this computer by `openssl`.

Two certificates, kept next to the database in `https/`:
- ca.crt: a small certificate authority (CA) for this hub, made once. Each phone or
  tablet trusts it once (docs/SETUP.md), and then trusts the hub.
- hub.crt: the hub's own certificate, signed by the CA, naming this computer's
  addresses. Made again when they change (another Wi-Fi) or it nears expiry, so
  phones keep trusting the hub without doing anything.

No new Python dependency: `openssl` ships with Raspberry Pi OS, Debian and Ubuntu.
Without it the hub says so and stays on HTTP.
"""

from __future__ import annotations

import shutil
import socket
import subprocess
from pathlib import Path

CA_DAYS = 3650
HUB_DAYS = 825  # the longest any browser accepts for a server certificate
RENEW_SECONDS = 30 * 24 * 3600  # make a new one when it has less than 30 days left


class CertError(Exception):
    pass


def subject_names(addresses: list[str]) -> str:
    """The names the hub's certificate is good for: this computer and its addresses."""
    host = socket.gethostname()
    dns = dict.fromkeys(["localhost", host, f"{host}.local"])
    ips = dict.fromkeys(["127.0.0.1", *addresses])
    return ",".join([*(f"DNS:{d}" for d in dns), *(f"IP:{ip}" for ip in ips)])


def ensure(folder: Path, addresses: list[str]) -> tuple[Path, Path, Path]:
    """Make the CA and the hub's certificate if needed. Returns (cert, key, ca)."""
    openssl = shutil.which("openssl")
    if openssl is None:
        raise CertError("HTTPS needs the openssl program. Install it, or turn ARCX_HTTPS off.")
    folder.mkdir(parents=True, exist_ok=True)
    ca, ca_key = folder / "ca.crt", folder / "ca.key"
    cert, key, names = folder / "hub.crt", folder / "hub.key", folder / "hub.names"

    def run(*args: str | Path) -> None:
        done = subprocess.run([openssl, *map(str, args)], capture_output=True, text=True)
        if done.returncode != 0:
            raise CertError(f"openssl failed: {done.stderr.strip()}")

    if not (ca.exists() and ca_key.exists()):
        run("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", ca_key, "-out", ca,
            "-days", CA_DAYS, "-subj", "/CN=ARCx hub CA",
            "-addext", "basicConstraints=critical,CA:TRUE",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign")  # fmt: skip
        cert.unlink(missing_ok=True)  # a new CA: the old hub certificate no longer chains

    wanted = subject_names(addresses)
    if not _still_good(openssl, cert, key, names, wanted):
        extensions = folder / "hub.ext"
        extensions.write_text(
            f"subjectAltName={wanted}\nbasicConstraints=CA:FALSE\n"
            "keyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n"
        )
        request = folder / "hub.csr"
        run("req", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", request,
            "-subj", "/CN=ARCx hub")  # fmt: skip
        run("x509", "-req", "-in", request, "-CA", ca, "-CAkey", ca_key, "-CAcreateserial",
            "-out", cert, "-days", HUB_DAYS, "-sha256", "-extfile", extensions)  # fmt: skip
        request.unlink()
        names.write_text(wanted)
    for secret in (ca_key, key):
        secret.chmod(0o600)  # private keys: this user only
    return cert, key, ca


def _still_good(openssl: str, cert: Path, key: Path, names: Path, wanted: str) -> bool:
    if not (cert.exists() and key.exists() and names.exists()) or names.read_text() != wanted:
        return False
    checked = subprocess.run(
        [openssl, "x509", "-checkend", str(RENEW_SECONDS), "-noout", "-in", str(cert)],
        capture_output=True,
    )
    return checked.returncode == 0
