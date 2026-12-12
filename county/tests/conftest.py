import pytest

from county import app as web
from county.config import settings
from county.store import Store
from tests.test_imports import COUNTY_KEY, HUB_KEY


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATABASE", tmp_path / "county.db")
    monkeypatch.setattr(settings, "KEY_FILE", tmp_path / "county.key")
    settings.KEY_FILE.write_text(COUNTY_KEY)
    web.store.cache_clear()
    s = Store(settings.DATABASE)
    s.add_hub(HUB_KEY, "Kilimani Primary")
    return s
