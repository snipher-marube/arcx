"""Classes on this hub: list them (open, for the learner picker); add, rename and
delete them (behind the grown-ups PIN when one is set)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints

from dependencies import ClassStoreDep, require_grown_up
from services.classes import ClassInUseError, ClassNameTakenError, SchoolClass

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
