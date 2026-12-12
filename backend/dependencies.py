"""Shared FastAPI dependencies. Tests override `get_db` to use a temporary database."""

import threading
from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Path

from config import settings
from services import hub_pin, learner_sign_in, packs, pins
from services.assessment_store import AssessmentStore
from services.classes import ClassStore
from services.db import Database
from services.feedback_store import FeedbackStore
from services.learners import LearnerStore
from services.placement_store import PlacementStore
from services.problem_store import ProblemStore
from services.skill_map import SkillMap
from services.story_store import StoryStore

_db_lock = threading.Lock()


@lru_cache
def _database() -> Database:
    db = Database(settings.DATABASE_PATH)
    db.init()
    return db


def get_db() -> Database:
    # Requests run in parallel threads, and lru_cache lets two threads both make a
    # first value: without the lock, they'd run the migrations at the same time.
    with _db_lock:
        return _database()


def get_skill_map() -> SkillMap:
    # From the active content pack when there is one (services/packs.py), so importing
    # a pack changes the skills without restarting.
    return packs.skill_map()


def get_problem_store(db: Annotated[Database, Depends(get_db)]) -> ProblemStore:
    return ProblemStore(db)


def get_learner_store(db: Annotated[Database, Depends(get_db)]) -> LearnerStore:
    return LearnerStore(db)


def get_class_store(db: Annotated[Database, Depends(get_db)]) -> ClassStore:
    return ClassStore(db)


def get_placement_store(db: Annotated[Database, Depends(get_db)]) -> PlacementStore:
    return PlacementStore(db)


def get_feedback_store(db: Annotated[Database, Depends(get_db)]) -> FeedbackStore:
    return FeedbackStore(db)


def get_assessment_store(db: Annotated[Database, Depends(get_db)]) -> AssessmentStore:
    return AssessmentStore(db)


def get_story_store(db: Annotated[Database, Depends(get_db)]) -> StoryStore:
    return StoryStore(db)


def grown_up_role(authorization: str | None) -> hub_pin.Role | None:
    """The role of the request's token from POST /api/hub/unlock; None without a valid one."""
    scheme, _, token = (authorization or "").partition(" ")
    return hub_pin.token_role(token) if scheme.lower() == "bearer" else None


def check_role(role: hub_pin.Role, authorization: str | None, db: Database) -> None:
    """A PIN is always needed (services/pins.py): refuse a request whose token doesn't
    open `role`."""
    got = grown_up_role(authorization)
    if got is None:
        if pins.needs_setup(db):
            raise HTTPException(401, "Choose a grown-ups PIN first, under Grown-ups.")
        raise HTTPException(401, "Ask a teacher or parent to type the grown-ups PIN.")
    if role not in hub_pin.opens(got, pins.teacher_pin_set(db)):
        who = "a teacher's" if role == "teacher" else "the hub's"
        raise HTTPException(403, f"This needs {who} PIN.")


def _require(role: hub_pin.Role):
    def check(
        db: Annotated[Database, Depends(get_db)],
        authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        check_role(role, authorization, db)

    return check


# The teaching screens: class progress, plan, report, assessments, placement, learners.
require_grown_up = _require("teacher")
# Running the hub: packs, hub health, county export, school usage, updates.
require_hub_runner = _require("hub")


SkillMapDep = Annotated[SkillMap, Depends(get_skill_map)]
ProblemStoreDep = Annotated[ProblemStore, Depends(get_problem_store)]
LearnerStoreDep = Annotated[LearnerStore, Depends(get_learner_store)]
ClassStoreDep = Annotated[ClassStore, Depends(get_class_store)]
PlacementStoreDep = Annotated[PlacementStore, Depends(get_placement_store)]
StoryStoreDep = Annotated[StoryStore, Depends(get_story_store)]
FeedbackStoreDep = Annotated[FeedbackStore, Depends(get_feedback_store)]
AssessmentStoreDep = Annotated[AssessmentStore, Depends(get_assessment_store)]


def is_grown_up(authorization: str | None) -> bool:
    return grown_up_role(authorization) is not None


def check_learner(public_id: str, authorization: str | None) -> None:
    """Only the learner themselves (signed in with their pictures) or a grown-up may act
    for a learner (services/learner_sign_in.py)."""
    if is_grown_up(authorization):
        return
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or learner_sign_in.token_learner(token) != public_id:
        raise HTTPException(401, "Tap your card and your secret pictures first.")


def learner_pk(
    learner_id: Annotated[
        int | UUID, Path(description="The learner's public_id, or (deprecated) integer id")
    ],
    store: LearnerStoreDep,
    authorization: Annotated[str | None, Header()] = None,
) -> int:
    """The learner's integer id, from either form, for the learner themselves or a
    grown-up (check_learner)."""
    learner = store.get(learner_id)
    if learner is None:
        raise HTTPException(404, "Learner not found")
    check_learner(learner.public_id, authorization)
    return learner.id


LearnerId = Annotated[int, Depends(learner_pk)]
