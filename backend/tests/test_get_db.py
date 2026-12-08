"""The real get_db: many first requests at once must open the database only once."""

import threading

import dependencies
from config import settings


def test_first_requests_at_the_same_time_open_the_database_once(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_PATH", tmp_path / "arcx.db")
    dependencies._database.cache_clear()
    start, errors, dbs = threading.Barrier(16), [], []

    def first_request():
        start.wait()
        try:
            dbs.append(dependencies.get_db())
        except Exception as e:  # noqa: BLE001 (the test reports whatever went wrong)
            errors.append(e)

    threads = [threading.Thread(target=first_request) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    dependencies._database.cache_clear()
    assert errors == []
    assert len({id(db) for db in dbs}) == 1
