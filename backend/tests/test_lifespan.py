"""The app starts the background story writer only when it is turned on."""

import asyncio

from fastapi.testclient import TestClient

import main
from config import settings


def _started_writers(monkeypatch, target):
    started = []

    async def fake_run(store, skill_map, target):
        started.append((store._db, target))
        await asyncio.Event().wait()  # runs until the app stops

    monkeypatch.setattr(main.story_writer, "run", fake_run)
    monkeypatch.setattr(settings, "STORY_TARGET_PER_SKILL", target)
    with TestClient(main.app) as client:
        assert client.get("/health").status_code == 200
    return started


def test_writer_starts_with_the_app_and_stops_with_it(monkeypatch, db):
    assert _started_writers(monkeypatch, 5) == [(db, 5)]  # the test database, not the real one


def test_writer_is_off_when_target_is_zero(monkeypatch):
    assert _started_writers(monkeypatch, 0) == []
