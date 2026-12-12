"""Classes on this hub: list them (open, for the learner picker); add, rename and
delete them, this week's plan and the term report for a class (behind the grown-ups
PIN when one is set)."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, StringConstraints

from dependencies import (
    AssessmentStoreDep,
    ClassStoreDep,
    LearnerStoreDep,
    PlacementStoreDep,
    SkillMapDep,
    require_grown_up,
)
from routers.overview import get_overview
from services import retention
from services.assessment import SubtaskScore, score
from services.assessment_store import Assessment, AssessmentStore
from services.classes import ClassInUseError, ClassNameTakenError, SchoolClass
from services.term_report import practice_minutes, subtask_change
from services.weekly_plan import MAX_GROUPS, ActivityKind, build_plan

router = APIRouter(prefix="/api/classes", tags=["classes"])

ClassName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"\w")
]


class ClassIn(BaseModel):
    name: ClassName = Field(examples=["Grade 2 East"])
    grade: int | None = Field(default=None, ge=1, le=3, description="None for a mixed class")
    year: int | None = Field(
        default=None,
        ge=2000,
        le=2100,
        examples=[2027],
        description="School year. New classes: this year. None: learners are never deleted",
    )


class ClassOut(BaseModel):
    id: int
    code: str
    name: str
    grade: int | None
    year: int | None
    deletes_on: date | None = Field(
        description="When this class's learners are deleted (end of its school year), "
        "or later if its county summaries are still waiting; None if never"
    )


TAKEN = "There is already a class with that name."
GROWN_UP = [Depends(require_grown_up)]


def _out(c: SchoolClass) -> ClassOut:
    return ClassOut(**c.__dict__, deletes_on=retention.deletes_on(c))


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


# --- Term report ------------------------------------------------------------------

TOP_MISTAKES = 5


class ScoreOut(BaseModel):
    correct: int
    total: int


class ReportLearnerOut(BaseModel):
    nickname: str = Field(description="Nicknames only: the report never shows full names")
    avatar: str | None
    minutes: int = Field(description="Minutes answering since `since`, leaving out breaks")
    mastered: int
    pre: ScoreOut | None = Field(description="The finished pre assessment, if any")
    post: ScoreOut | None = Field(description="The finished post assessment, if any")


class ReportMistakeOut(BaseModel):
    id: str
    note: str
    learners: int = Field(description="How many learners keep making it")


class ReportSubtaskOut(BaseModel):
    subtask: str
    learners: int = Field(description="Learners who finished both, on the same questions")
    pre_percent: int
    post_percent: int


class TermReportOut(BaseModel):
    class_name: str
    grade: int | None
    term: str
    since: str | None = Field(description="Minutes count from here: the first pre assessment")
    skills: int = Field(description="Skills there are to master")
    learners: list[ReportLearnerOut] = Field(description="By nickname")
    mistakes: list[ReportMistakeOut] = Field(
        description=f"Up to {TOP_MISTAKES} mistakes learners keep making, most learners first"
    )
    subtasks: list[ReportSubtaskOut] = Field(description="Pre/post change per subtask")


@router.get(
    "/{class_id}/report",
    response_model=TermReportOut,
    dependencies=GROWN_UP,
    responses={404: {"description": "Class not found"}},
)
def term_report(
    class_id: int,
    classes: ClassStoreDep,
    store: LearnerStoreDep,
    placements: PlacementStoreDep,
    skill_map: SkillMapDep,
    assessments: AssessmentStoreDep,
    term: Annotated[str, Query(pattern=r"^\d{4}-T[1-3]$", examples=["2027-T1"])],
) -> TermReportOut:
    """A class's term: minutes practised, skills mastered, top mistakes, and the
    pre/post change per subtask. For printing; nicknames only."""
    school_class = classes.get(class_id)
    if school_class is None:
        raise HTTPException(404, "Class not found")
    overview = get_overview(store, placements, skill_map, class_id)
    taken = {lr.id: assessments.in_term(lr.id, term) for lr in overview.learners}
    pre_starts = [a.started_at for done in taken.values() for a in done if a.kind == "pre"]
    since = min(pre_starts, default=None)

    rows, pairs = [], []
    for lr in overview.learners:
        pre = _last_finished(taken[lr.id], "pre")
        post = _last_finished(taken[lr.id], "post")
        pre_scores, post_scores = _scores(assessments, pre), _scores(assessments, post)
        # Only the same questions can be compared.
        if pre and post and (pre.grade, pre.bank_version) == (post.grade, post.bank_version):
            pairs.append((pre_scores, post_scores))
        rows.append(
            ReportLearnerOut(
                nickname=lr.nickname,
                avatar=lr.avatar,
                minutes=practice_minutes(store.answer_times(lr.id, since)),
                mastered=lr.mastered,
                pre=_total(pre_scores),
                post=_total(post_scores),
            )
        )

    made = Counter(m.id for lr in overview.learners for m in lr.mistakes)
    notes = {m.id: m.note for lr in overview.learners for m in lr.mistakes}
    return TermReportOut(
        class_name=school_class.name,
        grade=school_class.grade,
        term=term,
        since=since,
        skills=len(overview.skills),
        learners=rows,
        mistakes=[
            ReportMistakeOut(id=mid, note=notes[mid], learners=n)
            for mid, n in sorted(made.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_MISTAKES]
        ],
        subtasks=[ReportSubtaskOut(**asdict(c)) for c in subtask_change(pairs)],
    )


def _scores(
    assessments: AssessmentStore, assessment: Assessment | None
) -> list[SubtaskScore] | None:
    if assessment is None:
        return None
    return score((i.item.subtask, i.correct) for i in assessments.items(assessment.id))


def _total(scores: list[SubtaskScore] | None) -> ScoreOut | None:
    if scores is None:
        return None
    return ScoreOut(correct=sum(s.correct for s in scores), total=sum(s.total for s in scores))


def _last_finished(taken: list[Assessment], kind: str) -> Assessment | None:
    done = [a for a in taken if a.kind == kind and a.finished_at is not None]
    return done[-1] if done else None
