"""Shared test setup.

Every test gets its own temporary database, so tests never touch a real
learner database and never affect each other.
"""

import os

# Tests never serve a local frontend build, so `/` behaves the same everywhere.
os.environ["FRONTEND_DIST"] = "/nonexistent-frontend-build"
# Tests never write word problems in the background.
os.environ["STORY_TARGET_PER_SKILL"] = "0"
os.environ["FEEDBACK_TARGET_PER_SITUATION"] = "0"

import pytest

import dependencies
from dependencies import get_db
from main import app
from services.db import Database


@pytest.fixture(autouse=True)
def db(tmp_path):
    database = Database(tmp_path / "test.db")
    database.init()
    app.dependency_overrides[get_db] = lambda: database
    yield database
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True)
def grown_up(request, monkeypatch):
    """A PIN is always needed (services/pins.py). Tests act as a signed-in grown-up with
    every role, except those marked `real_pins`, which test the PINs themselves."""
    if "real_pins" not in request.keywords:
        monkeypatch.setattr(dependencies, "grown_up_role", lambda authorization: "hub")
