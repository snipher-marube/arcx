"""School usage, for the head teacher: minutes practised and sessions per class per
week, computed on the hub. Nothing leaves it. See services/usage.py."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from config import settings
from dependencies import ClassStoreDep, LearnerStoreDep, require_hub_runner
from services import review
from services.usage import BREAK, weekly

router = APIRouter(prefix="/api/usage", tags=["usage"], dependencies=[Depends(require_hub_runner)])


class WeekOut(BaseModel):
    week: date = Field(description="The Monday the week starts on (local time)")
    minutes: int = Field(description="Minutes practised, leaving out breaks")
    sessions: int = Field(description="Practice sessions: runs of answers without a break")
    learners: int = Field(description="Learners who practised at least once")


class ClassUsageOut(BaseModel):
    id: int
    name: str
    grade: int | None
    learners: int = Field(description="Learners in the class now")
    weeks: list[WeekOut] = Field(description="Newest week first")


class UsageOut(BaseModel):
    break_minutes: int = Field(description="A longer gap between answers ends a session")
    classes: list[ClassUsageOut]


@router.get("", response_model=UsageOut)
def usage(
    classes: ClassStoreDep,
    learners: LearnerStoreDep,
    weeks: Annotated[int, Query(ge=1, le=26, description="How many weeks, this one included")] = 8,
) -> UsageOut:
    """Every class's practice per week, this week first."""
    today = review.today(settings.TIMEZONE)
    this_monday = today - timedelta(days=today.weekday())
    mondays = [this_monday - timedelta(weeks=n) for n in range(weeks)]
    tz = ZoneInfo(settings.TIMEZONE)
    since = datetime.combine(mondays[-1], time(), tz).astimezone(UTC).isoformat(timespec="seconds")
    out = []
    for school_class in classes.list():
        members = learners.list(school_class.id)
        by_learner = {lr.id: learners.answer_times(lr.id, since) for lr in members}
        out.append(
            ClassUsageOut(
                id=school_class.id,
                name=school_class.name,
                grade=school_class.grade,
                learners=len(members),
                weeks=[
                    WeekOut(**w.__dict__) for w in weekly(by_learner, mondays, settings.TIMEZONE)
                ],
            )
        )
    return UsageOut(break_minutes=round(BREAK / timedelta(minutes=1)), classes=out)
