"""End-of-year deletion (PR-28): only classes whose school year has ended lose their
learners, everything about those learners goes with them, the counts are logged, and
with county export on a class waits until its summaries are exported."""

import logging
from datetime import date

import pytest

from config import settings
from services import retention, review
from services.classes import ClassStore
from tests.test_aggregates import NAMES, SKILLS, TZ, school  # noqa: F401 (a fixture)
from tests.test_exports import switched_on  # noqa: F401 (a fixture)


def _count(db, sql, *args):
    with db.connect() as conn:
        return conn.execute(sql, args).fetchone()[0]


@pytest.fixture
def new_year(school, monkeypatch):  # noqa: F811
    """1 January 2027. Grade 2 East's year (2026) has ended; Grade 1 moved on to 2027."""
    db, ids, learners = school
    classes = ClassStore(db)
    by_name = {c.name: c for c in classes.list()}
    east, small = by_name["Grade 2 East"], by_name["Grade 1"]
    assert east.year == 2026
    classes.update(small.id, small.name, small.grade, 2027)
    monkeypatch.setattr(review, "today", lambda tz: date(2027, 1, 1))
    return db, east, small, learners


def test_nothing_is_deleted_during_the_school_year(school):  # noqa: F811
    db, _, learners = school
    assert retention.run(db, SKILLS, TZ) == {}
    assert len(learners.list()) == len(NAMES) + 3


def test_on_1_january_an_ended_class_loses_its_learners_and_all_about_them(new_year, caplog):
    db, east, small, learners = new_year
    with caplog.at_level(logging.WARNING):
        assert retention.run(db, SKILLS, TZ) == {east.id: len(NAMES)}
    assert learners.list(east.id) == [] and len(learners.list(small.id)) == 3
    for table in ("problems", "attempts", "assessments", "assessment_items"):
        assert _count(db, f"SELECT COUNT(*) FROM {table}") == 0, table
    assert ClassStore(db).get(east.id) is not None  # the empty class stays
    # five learners answered six times (one retry each), and Faraji once
    assert "deleted 6 learners and 31 answers from Grade 2 East" in caplog.text
    assert retention.run(db, SKILLS, TZ) == {}  # nothing left to do


def test_with_county_export_on_a_class_waits_for_its_summaries(new_year, switched_on):  # noqa: F811
    db, east, _, learners = new_year
    assert retention.run(db, SKILLS, TZ) == {}  # this week's summaries are not exported yet
    assert len(learners.list(east.id)) == len(NAMES)
    assert _count(db, "SELECT COUNT(*) FROM outbox WHERE exported_at IS NULL") > 0
    with db.connect() as conn:
        conn.execute("UPDATE outbox SET exported_at = 'now'")
    assert retention.run(db, SKILLS, TZ) == {east.id: len(NAMES)}


def test_off_or_without_a_year_nothing_is_deleted(new_year, monkeypatch):
    db, east, _, learners = new_year
    ClassStore(db).update(east.id, east.name, east.grade, None)
    assert retention.run(db, SKILLS, TZ) == {}
    ClassStore(db).update(east.id, east.name, east.grade, 2026)
    monkeypatch.setattr(settings, "ARCX_RETENTION", False)
    assert retention.deletes_on(ClassStore(db).get(east.id)) is None
    assert retention.run(db, SKILLS, TZ) == {}
    assert len(learners.list(east.id)) == len(NAMES)
