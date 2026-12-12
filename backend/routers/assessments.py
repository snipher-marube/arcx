"""Term assessment API: the same fixed questions before (pre) and after (post) a term.

Flow:
  1. POST /api/learners/{id}/assessments  (grown-ups) -> every question, in order
     {"kind": "pre", "term": "2027-T1"}
     or POST /api/classes/{id}/assessments (grown-ups) for every learner in a class;
     each child's screen then finds theirs at GET /api/learners/{id}/assessment
  2. POST /api/assessments/{id}/answers                -> "Thank you", and how many are left
     {"position": 1, "answer": 7}
  3. POST /api/assessments/{id}/finish                 -> stop early (unanswered count as wrong)
  4. GET  /api/assessments/{id}           (grown-ups) -> scores per subtask

The child is never told whether an answer was right: no hints, no feedback, no AI.
The answers never count towards mastery. See services/assessment.py.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from dependencies import (
    AssessmentStoreDep,
    ClassStoreDep,
    LearnerId,
    LearnerStoreDep,
    check_learner,
    require_grown_up,
)
from services.assessment import BANK, score
from services.assessment_store import AlreadyAnsweredError, Assessment, AssessmentStore
from services.learners import LearnerStore
from services.messages import msg, speaking

router = APIRouter(prefix="/api", tags=["assessments"])
GROWN_UP = [Depends(require_grown_up)]


# --- Models -----------------------------------------------------------------------


class AssessmentStartIn(BaseModel):
    kind: Literal["pre", "post"]
    term: str = Field(pattern=r"^\d{4}-T[1-3]$", examples=["2027-T1"])
    grade: int | None = Field(
        default=None, description="Which grade's questions. Default: the learner's class grade."
    )


class AssessmentItemOut(BaseModel):
    position: int
    subtask: str
    values: list[int | None] = Field(description="What the screen shows; null is the gap")
    choices: list[int] = Field(description="Numbers to tap. Empty when the answer is typed.")
    answered: bool = Field(description="Already answered: skip it when carrying on")


class AssessmentOut(BaseModel):
    id: int
    learner_id: int
    kind: str
    term: str
    grade: int
    bank_version: int
    started_at: str
    finished_at: str | None
    items: list[AssessmentItemOut] = Field(description="Every question. Never the answers.")


class ClassAssessmentIn(BaseModel):
    kind: Literal["pre", "post"]
    term: str = Field(pattern=r"^\d{4}-T[1-3]$", examples=["2027-T1"])


class ClassAssessmentOut(BaseModel):
    started: int = Field(description="Learners it was started for")
    skipped: int = Field(description="Learners who already have this kind for this term")


class AnswerIn(BaseModel):
    position: int = Field(ge=1)
    answer: int = Field(ge=0, le=10_000)


class AnswerOut(BaseModel):
    message: str = Field(description="Thank you: the same words whether right or wrong")
    answered: int
    total: int
    finished: bool


class SubtaskScoreOut(BaseModel):
    subtask: str
    correct: int
    answered: int
    total: int


class AssessmentResultOut(BaseModel):
    id: int
    learner_id: int
    kind: str
    term: str
    grade: int
    bank_version: int
    started_at: str
    finished_at: str | None
    scores: list[SubtaskScoreOut]
    correct: int
    total: int


# --- Routes -----------------------------------------------------------------------


@router.post(
    "/learners/{learner_id}/assessments",
    response_model=AssessmentOut,
    status_code=201,
    dependencies=GROWN_UP,
    responses={
        404: {"description": "Learner not found"},
        422: {"description": "No questions for that grade, or no grade to use"},
    },
)
def start_assessment(
    learner_id: LearnerId,
    body: AssessmentStartIn,
    learners: LearnerStoreDep,
    classes: ClassStoreDep,
    store: AssessmentStoreDep,
) -> AssessmentOut:
    """Start a pre or post assessment for a learner, with every question up front."""
    learner = learners.get(learner_id)
    if learner is None:
        raise HTTPException(404, "Learner not found")
    grade = body.grade
    if grade is None:
        school_class = classes.get(learner.class_id)
        grade = school_class.grade if school_class else None
    if grade not in BANK.grades:
        raise HTTPException(422, f"Choose a grade: {sorted(BANK.grades)}.")
    items = list(BANK.grades[grade])
    assessment = store.start(learner_id, body.kind, body.term, grade, BANK.version, items)
    return _out(assessment, store)


@router.post(
    "/classes/{class_id}/assessments",
    response_model=ClassAssessmentOut,
    status_code=201,
    dependencies=GROWN_UP,
    responses={
        404: {"description": "Class not found"},
        422: {"description": "The class has no grade with questions"},
    },
)
def start_class_assessment(
    class_id: int,
    body: ClassAssessmentIn,
    learners: LearnerStoreDep,
    classes: ClassStoreDep,
    store: AssessmentStoreDep,
) -> ClassAssessmentOut:
    """Start a pre or post assessment for every learner in a class who hasn't had it
    this term. Each child gets it the next time they choose themselves."""
    school_class = classes.get(class_id)
    if school_class is None:
        raise HTTPException(404, "Class not found")
    if school_class.grade not in BANK.grades:
        raise HTTPException(422, f"Give the class a grade first: {sorted(BANK.grades)}.")
    started = skipped = 0
    for learner in learners.list(class_id):
        if store.started(learner.id, body.kind, body.term):
            skipped += 1
            continue
        items = list(BANK.grades[school_class.grade])
        store.start(learner.id, body.kind, body.term, school_class.grade, BANK.version, items)
        started += 1
    return ClassAssessmentOut(started=started, skipped=skipped)


@router.get(
    "/learners/{learner_id}/assessment",
    response_model=AssessmentOut | None,
    responses={404: {"description": "Learner not found"}},
)
def open_assessment(
    learner_id: LearnerId, learners: LearnerStoreDep, store: AssessmentStoreDep
) -> AssessmentOut | None:
    """The learner's unfinished assessment, for their screen; null when there is none.
    No PIN: the child carries on by themselves, and answers are never sent."""
    if learners.get(learner_id) is None:
        raise HTTPException(404, "Learner not found")
    assessment = store.open_for(learner_id)
    return _out(assessment, store) if assessment else None


@router.post(
    "/assessments/{assessment_id}/answers",
    response_model=AnswerOut,
    responses={
        404: {"description": "Assessment or question not found"},
        409: {"description": "Finished, or that question is already answered"},
    },
)
def answer(
    assessment_id: int,
    body: AnswerIn,
    learners: LearnerStoreDep,
    store: AssessmentStoreDep,
    authorization: Annotated[str | None, Header()] = None,
) -> AnswerOut:
    """Save one answer. The reply never says whether it was right."""
    assessment = _for_learner(assessment_id, store, learners, authorization)
    if assessment.finished_at is not None:
        raise HTTPException(409, "This assessment is already finished.")
    if body.position > len(store.items(assessment_id)):
        raise HTTPException(404, "No such question in this assessment.")
    try:
        store.answer(assessment_id, body.position, body.answer)
    except AlreadyAnsweredError:
        raise HTTPException(409, "That question is already answered.") from None
    items = store.items(assessment_id)
    answered = sum(1 for i in items if i.given is not None)
    if answered == len(items):
        store.finish(assessment_id)
    learner = learners.get(assessment.learner_id)
    with speaking(learner.language if learner else "en"):
        message = msg("assessment.thanks")
    return AnswerOut(
        message=message, answered=answered, total=len(items), finished=answered == len(items)
    )


@router.post(
    "/assessments/{assessment_id}/finish",
    status_code=204,
    responses={404: {"description": "Assessment not found"}},
)
def finish(
    assessment_id: int,
    store: AssessmentStoreDep,
    learners: LearnerStoreDep,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Stop early, for a child who is tired. Unanswered questions count as wrong."""
    _for_learner(assessment_id, store, learners, authorization)
    store.finish(assessment_id)


@router.get(
    "/assessments/{assessment_id}",
    response_model=AssessmentResultOut,
    dependencies=GROWN_UP,
    responses={404: {"description": "Assessment not found"}},
)
def get_assessment(assessment_id: int, store: AssessmentStoreDep) -> AssessmentResultOut:
    """The scores per subtask. Unanswered questions count as wrong."""
    assessment = _get(assessment_id, store)
    scores = score((i.item.subtask, i.correct) for i in store.items(assessment_id))
    return AssessmentResultOut(
        **assessment.__dict__,
        scores=[SubtaskScoreOut(**s.__dict__) for s in scores],
        correct=sum(s.correct for s in scores),
        total=sum(s.total for s in scores),
    )


# --- Helpers ----------------------------------------------------------------------


def _get(assessment_id: int, store: AssessmentStore) -> Assessment:
    assessment = store.get(assessment_id)
    if assessment is None:
        raise HTTPException(404, "Assessment not found")
    return assessment


def _for_learner(
    assessment_id: int, store: AssessmentStore, learners: LearnerStore, authorization: str | None
) -> Assessment:
    """The assessment, for the learner taking it (signed in) or a grown-up."""
    assessment = _get(assessment_id, store)
    learner = learners.get(assessment.learner_id)
    check_learner(learner.public_id if learner else "", authorization)
    return assessment


def _out(assessment: Assessment, store: AssessmentStore) -> AssessmentOut:
    return AssessmentOut(
        **assessment.__dict__,
        items=[
            AssessmentItemOut(
                position=i.position,
                subtask=i.item.subtask,
                values=list(i.item.values),
                choices=list(i.item.choices),
                answered=i.given is not None,
            )
            for i in store.items(assessment.id)
        ],
    )
