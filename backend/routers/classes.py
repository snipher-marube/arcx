"""Classes on this hub: list them (open, for the learner picker); add, rename and
delete them, and this week's plan for a class (behind the grown-ups PIN when one is set)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints

from dependencies import (
    ClassStoreDep,
    LearnerStoreDep,
    PlacementStoreDep,
    SkillMapDep,
    require_grown_up,
)
from routers.overview import get_overview
from services.classes import ClassInUseError, ClassNameTakenError, SchoolClass
from services.weekly_plan import MAX_GROUPS, ActivityKind, build_plan

router = APIRouter(prefix="/api/classes", tags=["classes"])

ClassName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"\w")
]


class ClassIn(BaseModel):
    name: ClassName = Field(examples=["Grade 2 East"])
    grade: int | None = Field(default=None, ge=1, le=3, description="None for a mixed class")
    year: int | None = Field(default=None, ge=2000, le=2100, examples=[2027])


class ClassOut(BaseModel):
    id: int
    code: str
    name: str
    grade: int | None
    year: int | None


TAKEN = "There is already a class with that name."
GROWN_UP = [Depends(require_grown_up)]


def _out(c: SchoolClass) -> ClassOut:
    return ClassOut(**c.__dict__)


@router.get("", response_model=list[ClassOut])
def list_classes(store: ClassStoreDep) -> list[ClassOut]:
    return [_out(c) for c in store.list()]


@router.post("", response_model=ClassOut, status_code=201, dependencies=GROWN_UP)
def create_class(body: ClassIn, store: ClassStoreDep) -> ClassOut:
    try:
        return _out(store.create(body.name, body.grade, body.year))
    except ClassNameTakenError:
        raise HTTPException(409, TAKEN) from None


@router.put("/{class_id}", response_model=ClassOut, dependencies=GROWN_UP)
def update_class(class_id: int, body: ClassIn, store: ClassStoreDep) -> ClassOut:
    try:
        updated = store.update(class_id, body.name, body.grade, body.year)
    except ClassNameTakenError:
        raise HTTPException(409, TAKEN) from None
    if updated is None:
        raise HTTPException(404, "Class not found")
    return _out(updated)


@router.delete("/{class_id}", status_code=204, dependencies=GROWN_UP)
def delete_class(class_id: int, store: ClassStoreDep) -> Response:
    """Delete an empty class. Move or delete its learners first; the last class stays."""
    try:
        deleted = store.delete(class_id)
    except ClassInUseError as e:
        raise HTTPException(409, str(e)) from None
    if not deleted:
        raise HTTPException(404, "Class not found")
    return Response(status_code=204)


class ActivityOut(BaseModel):
    kind: ActivityKind = Field(
        description="teach-the-class and worksheet open those screens for the group's skill; "
        "class-activity is something to do with the whole class, in `text`"
    )
    text: str | None = None


class PlanLearnerOut(BaseModel):
    id: int
    nickname: str
    avatar: str | None


class PlanGroupOut(BaseModel):
    skill_id: str
    skill_name: str
    learner_ids: list[int]
    learners: list[PlanLearnerOut] = Field(description="The group's learners, for showing them")
    mistake_id: str | None = Field(description="The mistake most of the group keeps making")
    mistake_learner_ids: list[int] = Field(description="Who in the group makes it")
    sentence: str = Field(description="What the group is learning and its main mistake, in words")
    activities: list[ActivityOut]


class PlanOut(BaseModel):
    groups: list[PlanGroupOut] = Field(
        description=f"Up to {MAX_GROUPS} groups: the skills most learners are working on. "
        "Empty when the class has no learners or everyone has mastered every skill."
    )


@router.get(
    "/{class_id}/plan",
    response_model=PlanOut,
    dependencies=GROWN_UP,
    responses={404: {"description": "Class not found"}},
)
def class_plan(
    class_id: int,
    classes: ClassStoreDep,
    store: LearnerStoreDep,
    placements: PlacementStoreDep,
    skill_map: SkillMapDep,
) -> PlanOut:
    """This week's plan: groups to teach, each with its main mistake and what to do."""
    if classes.get(class_id) is None:
        raise HTTPException(404, "Class not found")
    overview = get_overview(store, placements, skill_map, class_id)
    groups = build_plan(
        skill_map,
        working_on={lr.id: lr.working_on for lr in overview.learners},
        mistakes={lr.id: [(m.id, m.problems) for m in lr.mistakes] for lr in overview.learners},
    )
    who = {
        lr.id: PlanLearnerOut(id=lr.id, nickname=lr.nickname, avatar=lr.avatar)
        for lr in overview.learners
    }
    return PlanOut(
        groups=[
            PlanGroupOut(
                **asdict(g),
                skill_name=skill_map.get(g.skill_id).name,
                learners=[who[i] for i in g.learner_ids],
            )
            for g in groups
        ]
    )
