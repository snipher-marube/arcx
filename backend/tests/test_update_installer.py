"""'Update now' on Windows: download, check, run the installer, close."""

import hashlib

import pytest
from fastapi.testclient import TestClient

from main import app
from routers import updates as updates_router
from services import update_installer, updates
from services.update_installer import INSTALLER_ARGS, Installer, expected_sha256

client = TestClient(app)

SETUP = b"pretend installer bytes"
NAME = "MathTutorSetup-9.0.0.exe"
URL = f"https://github.com/{updates.REPO}/releases/download/v9.0.0/{NAME}"
UPDATE = updates.Update("9.0.0", "page", URL)


def sums_for(data: bytes, name: str = NAME) -> str:
    return f"{hashlib.sha256(data).hexdigest()}  {name}\n{'0' * 64}  math-tutor_9.0.0_amd64.deb\n"


@pytest.fixture
def installer(tmp_path):
    """An Installer whose download, fetch, start and close are recorded, not real."""
    inst = Installer(tmp_path)
    inst.log = {"fetched": [], "started": [], "closed": 0}

    def fake_download(url, dest, say):
        dest.parent.mkdir(parents=True, exist_ok=True)
        for p in (50, 100):
            say(f"  Downloaded {p}%")
        dest.write_bytes(inst.served)
        return True

    def fake_fetch(url):
        inst.log["fetched"].append(url)
        return inst.sums

    def fake_close():
        inst.log["closed"] += 1

    inst.served, inst.sums = SETUP, sums_for(SETUP)
    inst.download_file = fake_download
    inst.fetch = fake_fetch
    inst.start = inst.log["started"].append
    inst.close_app = fake_close
    return inst


def test_checksums_are_read_from_a_sha256sum_file():
    sums = "a" * 64 + "  one.exe\n" + "B" * 64 + " *two.deb\nnonsense\n"
    assert expected_sha256(sums, "one.exe") == "a" * 64
    assert expected_sha256(sums, "two.deb") == "b" * 64
    assert expected_sha256(sums, "three.exe") is None


def test_only_the_installed_windows_app_updates_itself():
    assert update_installer.can_install("win32", frozen=True)
    assert not update_installer.can_install("win32", frozen=False)  # a checkout
    assert not update_installer.can_install("linux", frozen=True)  # needs sudo apt


def test_a_checked_installer_is_run_quietly_then_the_app_closes(installer, tmp_path):
    installer.run(UPDATE)
    assert installer.log["fetched"] == [URL.rsplit("/", 1)[0] + "/SHA256SUMS"]
    (args,) = installer.log["started"]
    assert args == [str(tmp_path / "downloads" / NAME), *INSTALLER_ARGS]
    assert "/RESTARTAFTERUPDATE=1" in args and "/SKIPOLLAMA=1" in args
    assert installer.log["closed"] == 1
    assert (installer.state, installer.percent) == ("installing", 100)


def test_a_damaged_download_is_deleted_and_never_run(installer, tmp_path):
    installer.served = b"something else"
    installer.run(UPDATE)
    assert installer.log["started"] == [] and installer.log["closed"] == 0
    assert installer.state == "failed" and "damaged" in installer.message
    assert not (tmp_path / "downloads" / NAME).exists()


@pytest.mark.parametrize("sums", [None, "", sums_for(SETUP, name="other.exe")])
def test_without_a_checksum_nothing_is_downloaded_or_run(installer, sums):
    installer.sums = sums
    installer.run(UPDATE)
    assert installer.log["started"] == []
    assert installer.state == "failed" and "Couldn't check this update" in installer.message


def test_a_stopped_download_says_it_carries_on(installer):
    installer.download_file = lambda url, dest, say: False
    installer.run(UPDATE)
    assert installer.log["started"] == []
    assert installer.state == "failed" and "carries on" in installer.message


def test_an_installer_that_will_not_start_is_reported(installer):
    def broken(args):
        raise OSError("blocked")

    installer.start = broken
    installer.run(UPDATE)
    assert installer.state == "failed" and "Couldn't start the installer" in installer.message
    assert installer.log["closed"] == 0


def test_download_progress_is_shown(installer):
    seen = []
    real = installer.download_file

    def watching(url, dest, say):
        def say_and_note(line):
            say(line)
            seen.append(installer.percent)

        return real(url, dest, say_and_note)

    installer.download_file = watching
    installer.run(UPDATE)
    assert seen == [50, 100]


def test_a_second_press_while_updating_is_refused(installer, monkeypatch):
    monkeypatch.setattr(installer, "run", lambda update: None)  # stays "downloading"
    assert installer.begin(UPDATE)
    assert not installer.begin(UPDATE)


# --- The API ------------------------------------------------------------------------


@pytest.fixture
def api(monkeypatch, installer):
    monkeypatch.setattr(updates_router, "_installer", installer)
    monkeypatch.setattr(updates, "latest", UPDATE)
    monkeypatch.setattr(update_installer, "can_install", lambda: True)
    return installer


def test_the_status_says_whether_update_now_works_here(api, monkeypatch):
    body = client.get("/api/update").json()
    assert body["can_install"] is True
    assert body["install"] == {"state": "idle", "percent": None, "message": None}
    monkeypatch.setattr(update_installer, "can_install", lambda: False)
    assert client.get("/api/update").json()["can_install"] is False


def test_update_now_starts_and_its_progress_can_be_watched(api, monkeypatch):
    monkeypatch.setattr(api, "begin", lambda update: setattr(api, "state", "downloading") or True)
    res = client.post("/api/update/install")
    assert res.status_code == 202
    assert client.get("/api/update").json()["install"]["state"] == "downloading"


def test_update_now_is_refused_where_it_cannot_work(api, monkeypatch):
    monkeypatch.setattr(update_installer, "can_install", lambda: False)
    assert client.post("/api/update/install").status_code == 400


def test_update_now_with_nothing_newer_is_refused(api, monkeypatch):
    monkeypatch.setattr(updates, "latest", None)
    assert client.post("/api/update/install").status_code == 409


def test_update_now_twice_is_refused(api, monkeypatch):
    monkeypatch.setattr(api, "begin", lambda update: False)
    assert client.post("/api/update/install").status_code == 409
