"""The dashboards show the hubs' numbers as sent, flag low-use classes, and are for
county staff only."""

import pytest
from fastapi.testclient import TestClient

from county import app as web
from county.config import settings
from county.dashboard import low_use
from county.imports import import_export
from tests.test_imports import COUNTY_KEY, export

PASSWORD = "county-staff-2027-ok"


def week(class_id, week_of, learners, active, **more):
    """A summary exactly as the hub's services/aggregates.py makes it."""
    payload = {
        "class_id": class_id,
        "grade": 3,
        "week": week_of,
        "learners": learners,
        "active_learners": active,
        "minutes": None,
        "sessions": None,
        "mastered": {},
        "top_mistakes": [],
        "pre_average": None,
        "post_average": None,
        **more,
    }
    return {"kind": "class-week", "ref": f"{class_id}/{week_of}", "payload": payload}


@pytest.fixture
def client(store, monkeypatch):
    monkeypatch.setattr(settings, "DASHBOARD_PASSWORD", PASSWORD)
    items = [
        week(
            1,
            "2027-01-18",
            30,
            24,
            minutes=410,
            sessions=52,
            mastered={"add-2digit": 9, "count-to-100": 21},
            top_mistakes=["carry-dropped", "place-value-swap"],
            pre_average=41,
            post_average=63,
        ),
        week(1, "2027-01-11", 30, 12, minutes=150, sessions=20),  # low, but not the newest
        week(2, "2027-01-18", 28, None),  # under 5 practised
    ]
    import_export(store, export(items, "2027-01-25T08:00:00+00:00"), COUNTY_KEY)
    client = TestClient(web.app)
    client.auth = ("anyone", PASSWORD)
    return client


def test_the_school_page_shows_the_hubs_numbers(client):
    page = client.get("/schools/1").text
    for shown in [
        ">30<",
        ">24<",
        ">410<",
        ">52<",
        ">41<",
        ">63<",
        "carry-dropped, place-value-swap",
    ]:
        assert shown in page
    assert '<td class="num">2</td>' in page  # skills mastered by 5 or more
    assert "under 5" in page  # class 2's left-out count, not 0
    assert page.index("2027-01-18") < page.index("2027-01-11")  # newest week first


def test_low_use_alerts_list_classes_whose_latest_week_was_low(client):
    page = client.get("/").text
    alerts = page[page.index("Low use") : page.index("<h2>Schools")]
    assert "class 2" in alerts and "class 1" not in alerts
    assert "Kilimani Primary" in page


@pytest.mark.parametrize("active, low", [(None, True), (14, True), (15, False), (30, False)])
def test_low_use_is_under_the_share_of_learners(active, low):
    assert low_use({"learners": 30, "active_learners": active}, 0.5) is low


def test_dashboards_are_for_county_staff_only(store, monkeypatch):
    client = TestClient(web.app)
    assert client.get("/").status_code == 401
    assert client.get("/", auth=("anyone", "guess")).status_code == 503  # no password set
    monkeypatch.setattr(settings, "DASHBOARD_PASSWORD", PASSWORD)
    assert client.get("/", auth=("anyone", "guess")).status_code == 401
    assert client.get("/schools/99", auth=("anyone", PASSWORD)).status_code == 404


def test_every_page_says_it_is_for_county_staff(client, store):
    assert '<p class="role-tag">County staff</p>' in client.get("/").text


def test_names_are_escaped(client, store):
    store.add_hub("other-key", "<script>alert(1)</script>")
    assert "<script>alert" not in client.get("/").text
