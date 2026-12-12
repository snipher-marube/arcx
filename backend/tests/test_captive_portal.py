"""The hub image's Wi-Fi sign-in page (PR-30b): requests for other sites go to the tutor."""

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app

client = TestClient(app)
PORTAL = "http://10.42.0.1/"


@pytest.fixture
def captive(monkeypatch):
    monkeypatch.setattr(settings, "ARCX_CAPTIVE_URL", PORTAL)


@pytest.mark.parametrize(
    "host", ["connectivitycheck.gstatic.com", "captive.apple.com", "www.msftconnecttest.com"]
)
def test_a_phone_checking_for_internet_is_sent_to_the_tutor(captive, host):
    res = client.get("/generate_204", headers={"Host": host}, follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["location"] == PORTAL


@pytest.mark.parametrize(
    "host", ["arcx.local", "ARCX.local:80", "arcx", "10.42.0.1", "192.168.1.20:8765",
             "localhost:8000", "[fe80::1]:80"],
)  # fmt: skip
def test_the_hub_itself_is_served(captive, host):
    assert client.get("/health", headers={"Host": host}).status_code == 200


def test_off_unless_set():
    res = client.get("/health", headers={"Host": "example.com"}, follow_redirects=False)
    assert res.status_code == 200
