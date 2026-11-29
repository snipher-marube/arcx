"""The app starts the background writer only when it is turned on."""

import asyncio

from fastapi.testclient import TestClient

import main
from config import settings


def _started_writers(monkeypatch, story_target, feedback_target):
    started = []

    async def fake_run(stories, feedback, skill_map, story_target, feedback_target):
        started.append((stories._db, feedback._db, story_target, feedback_target))
        await asyncio.Event().wait()  # runs until the app stops

    monkeypatch.setattr(main.background_writer, "run", fake_run)
    monkeypatch.setattr(settings, "STORY_TARGET_PER_SKILL", story_target)
    monkeypatch.setattr(settings, "FEEDBACK_TARGET_PER_SITUATION", feedback_target)
    with TestClient(main.app) as client:
        assert client.get("/health").status_code == 200
    return started


def test_writer_starts_with_the_app_and_stops_with_it(monkeypatch, db):
    # The test database, not the real one.
    assert _started_writers(monkeypatch, 5, 7) == [(db, db, 5, 7)]


def test_writer_runs_when_only_one_job_is_on(monkeypatch, db):
    assert _started_writers(monkeypatch, 0, 7) == [(db, db, 0, 7)]
    assert _started_writers(monkeypatch, 5, 0) == [(db, db, 5, 0)]


def test_writer_is_off_when_both_targets_are_zero(monkeypatch):
    assert _started_writers(monkeypatch, 0, 0) == []
