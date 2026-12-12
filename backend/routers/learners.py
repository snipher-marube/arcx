"""Learners: nicknames and progress, stored only on this device.

A teacher (or parent) makes each learner's card. A learner signs in with their card
and 3 secret pictures (services/learner_sign_in.py); then only they, or a grown-up,
can see or add to their progress. See docs/CHILD_SAFETY.md.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field, StringConstraints, field_validator

from config import settings
from dependencies import (
    ClassStoreDep,
    LearnerId,
    LearnerStoreDep,
    PlacementStoreDep,
    SkillMapDep,
    is_grown_up,
    require_grown_up,
)
from services import knowledge, learner_sign_in, review
from services.learners import AVATARS, Learner, LearnerStore, NicknameTakenError
from services.mastery import (
    QUICK_CHECK,
    RECENT_PROBLEMS,
    REQUIRED_CORRECT,
    REQUIRED_DAYS,
    FirstAnswer,
    SkillMastery,
    Status,
    next_skill,
    quick_checked,
    skill_mastery,
)
from services.messages import languages, msg, speaking
from services.placement_store import PlacementStore
from services.problems import has_generator
from services.review import GAPS_DAYS, ReviewPlan, review_plans
from services.skill_map import SkillMap

router = APIRouter(prefix="/api/learners", tags=["learners"])

CheckedBy = Literal["placement", "quick-check"]

# Letters only (any language), with single spaces, hyphens or apostrophes between words.
# No digits or symbols, so phone numbers and email addresses can't be used as nicknames.
Nickname = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=20,
        pattern=r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$",
    ),
]
Avatar = Literal[AVATARS]  # type: ignore[valid-type]


class NewLearnerIn(BaseModel):
    nickname: Nickname = Field(
        description="A nickname, never a real full name. Letters only, up to 20 characters.",
        examples=["Simba"],
    )
    avatar: Avatar | None = Field(default=None, description=f"One of: {', '.join(AVATARS)}")
    class_id: int | None = Field(
        default=None, description="The learner's class; the first one if unset"
    )
    language: str = Field(
        default="en",
        description="The words they read and hear: a catalogue in backend/locales, like en",
    )

    @field_validator("language")
    @classmethod
    def _known_language(cls, code: str) -> str:
        if code not in languages():
            raise ValueError(f"Unknown language {code!r}; known: {', '.join(languages())}")
        return code


class LearnerOut(BaseModel):
    id: int
    nickname: str
    avatar: str | None
    created_at: str
    class_id: int
    public_id: str = Field(description="Use this id in requests; `id` is deprecated")
    learner_code: str = Field(description="6 characters, for signing in on another device")
    language: str = Field(description="The words they read and hear, like en")
    pictures: list[str] | None = Field(
        default=None, description="Their 3 secret pictures, in order: only for grown-ups"
    )


class SignInIn(BaseModel):
    pictures: list[str] = Field(
        min_length=learner_sign_in.COUNT,
        max_length=learner_sign_in.COUNT,
        description=f"The learner's secret pictures, in order: of {learner_sign_in.PICTURES}",
    )


class SignInOut(BaseModel):
    token: str = Field(description="Send as `Authorization: Bearer <token>`")
    expires_in: int


MASTERY_RULE = (
    f"Mastered when at least {REQUIRED_CORRECT} of the last {RECENT_PROBLEMS} problems "
    f"were right on the first try, on at least {REQUIRED_DAYS} different days. "
    f"Quick check: a skill placement didn't reach, or below the learner's level, is "
    f"mastered after its first {QUICK_CHECK} problems are all right first try."
)


class SkillProgressOut(BaseModel):
    skill_id: str
    status: Status = Field(description=MASTERY_RULE)
    problems: int = Field(description="Problems started")
    attempts: int = Field(description="Answers given, including retries")
    correct: int = Field(description="Correct answers, including retries")
    recent_total: int = Field(description=f"First answers counted (up to {RECENT_PROBLEMS})")
    recent_correct: int = Field(description="Of those, how many were right on the first try")
    correct_days: int = Field(description="Different days those right answers were on")
    last_practised: str


class NextSkillOut(BaseModel):
    skill_id: str | None = Field(description="None when every skill is mastered")
    name: str | None
    grade: int | None
    status: Status | None
    review: bool = Field(
        default=False, description="True for a quick review of a mastered skill that is due"
    )
    reason: str = Field(description="Why this skill, for teachers and parents")


class PathSkillOut(BaseModel):
    id: str
    name: str
    grade: int
    substrand: str
    status: Status


class PathOut(BaseModel):
    skills: list[PathSkillOut] = Field(description="Every skill, in teaching order")
    working_on: str | None = Field(
        description="The skill being learned now (not counting quick reviews). "
        "None when every skill is mastered."
    )


REVIEW_RULE = (
    "Mastered skills come back for one quick problem after "
    + ", then ".join(f"{d}" for d in GAPS_DAYS)
    + " days. A wrong first answer starts again from 1 day."
)


class ReviewOut(BaseModel):
    skill_id: str
    name: str
    last_seen: date = Field(description="Local day the skill was last answered, or placed")
    streak_days: int = Field(description="Days in a row (of practice) with right first answers")
    due_on: date
    due: bool = Field(description=REVIEW_RULE)


def _out(learner: Learner, grown_up: bool = False) -> LearnerOut:
    """The learner_code and pictures sign a learner in, so only grown-ups see them."""
    out = learner.__dict__ | {"pictures": learner.pictures.split(",") if grown_up else None}
    return LearnerOut(**out if grown_up else out | {"learner_code": ""})


def _mastery(store: LearnerStore, learner_id: int) -> dict[str, SkillMastery]:
    return {
        skill_id: skill_mastery(answers, settings.TIMEZONE)
        for skill_id, answers in store.first_answers(learner_id).items()
    }


@dataclass(frozen=True)
class _Learning:
    answers: dict[str, list[FirstAnswer]]  # first answers to practice problems, by skill
    statuses: dict[str, Status]
    placed: dict[str, str]  # skills trusted from the placement check -> when it finished
    # Mastered skills that practice alone hasn't mastered: how they count as mastered.
    checked: dict[str, CheckedBy]


def _learning(
    store: LearnerStore, placements: PlacementStore, skill_map: SkillMap, learner_id: int
) -> _Learning:
    """Everything the mastery and review rules need about one learner.

    Skills the latest placement check found known count as mastered, until the
    learner gets one of them wrong (first try) after the check. From then on, the
    normal mastery rule decides, as for any other skill. Skills below the learner's
    level, or that the check didn't reach, can be confirmed by the quick check
    (services/mastery.py).
    """
    answers = store.first_answers(learner_id)
    statuses = {sid: skill_mastery(a, settings.TIMEZONE).status for sid, a in answers.items()}
    statuses_from_practice = dict(statuses)
    placed: dict[str, str] = {}
    undecided: tuple[str, ...] = ()
    placement = placements.latest_finished(learner_id)
    if placement is not None and placement.finished_at is not None:
        undecided = placement.undecided_skills
        for sid in placement.known_skills:
            after = [a for a in answers.get(sid, []) if a.answered_at >= placement.finished_at]
            if all(a.correct for a in after):
                statuses[sid] = "mastered"
                placed[sid] = placement.finished_at
    checked: dict[str, CheckedBy] = {
        sid: "placement" for sid in placed if statuses_from_practice.get(sid) != "mastered"
    }
    for sid in quick_checked(skill_map, statuses, answers, undecided):
        statuses[sid] = "mastered"
        checked[sid] = "quick-check"
    return _Learning(answers, statuses, placed, checked)


def statuses_and_checks(
    store: LearnerStore, placements: PlacementStore, skill_map: SkillMap, learner_id: int
) -> tuple[dict[str, Status], dict[str, CheckedBy]]:
    """Each skill's status, and the mastered skills that a check (not practice) confirmed."""
    learning = _learning(store, placements, skill_map, learner_id)
    return learning.statuses, learning.checked


def learner_statuses(
    store: LearnerStore, placements: PlacementStore, skill_map: SkillMap, learner_id: int
) -> dict[str, Status]:
    """Each skill's status from practice, the latest placement check and the quick check."""
    return _learning(store, placements, skill_map, learner_id).statuses


def _plans(learning: _Learning, skill_map: SkillMap) -> list[ReviewPlan]:
    plans = review_plans(
        skill_map, learning.statuses, learning.answers, settings.TIMEZONE, learning.placed
    )
    if settings.ARCX_KNOWLEDGE:
        plans = knowledge.sooner(plans, learning.answers, learning.placed)
    return [p for p in plans if has_generator(p.skill_id)]


def _review_reason(plan: ReviewPlan, today: date) -> str:
    days = (today - plan.last_seen).days
    if days == 1:
        return msg("next-skill.review-yesterday")
    return msg("next-skill.review", days=days)


def next_skill_out(
    skill_map: SkillMap, statuses: dict[str, Status], paused: Collection[str] = ()
) -> NextSkillOut:
    nxt = next_skill(skill_map, statuses, paused)
    return NextSkillOut(
        skill_id=nxt.skill.id if nxt.skill else None,
        name=nxt.skill.name if nxt.skill else None,
        grade=nxt.skill.grade if nxt.skill else None,
        status=nxt.status,
        reason=nxt.reason,
    )


def _get_or_404(store: LearnerStore, learner_id: int) -> Learner:
    learner = store.get(learner_id)
    if learner is None:
        raise HTTPException(404, "Learner not found")
    return learner


@router.post(
    "",
    response_model=LearnerOut,
    status_code=201,
    dependencies=[Depends(require_grown_up)],
    responses={
        404: {"description": "Class not found"},
        409: {"description": "That nickname is already used on this device"},
    },
)
def create_learner(
    body: NewLearnerIn, store: LearnerStoreDep, classes: ClassStoreDep
) -> LearnerOut:
    if body.class_id is not None and classes.get(body.class_id) is None:
        raise HTTPException(404, "Class not found")
    try:
        return _out(store.create(body.nickname, body.avatar, body.class_id, body.language), True)
    except NicknameTakenError:
        raise HTTPException(409, "That nickname is already used. Try another one.") from None


@router.get("", response_model=list[LearnerOut])
def list_learners(
    store: LearnerStoreDep,
    class_id: int | None = None,
    authorization: Annotated[str | None, Header()] = None,
) -> list[LearnerOut]:
    """Every learner, or only those in `class_id`: the cards to tap. Grown-ups also get
    each one's learner_code and pictures."""
    grown_up = is_grown_up(authorization)
    return [_out(learner, grown_up) for learner in store.list(class_id)]


@router.post(
    "/{learner_id}/sign-in",
    response_model=SignInOut,
    responses={
        401: {"description": "Not their pictures"},
        404: {"description": "Learner not found"},
        429: {"description": "Too many wrong tries on this card; wait Retry-After seconds"},
    },
)
def sign_in(learner_id: str, body: SignInIn, request: Request, store: LearnerStoreDep) -> SignInOut:
    """Sign a learner in with their secret pictures. Their token opens only their own
    lessons and progress."""
    learner = store.get(learner_id)
    if learner is None:
        raise HTTPException(404, "Learner not found")
    # Per device and card: a wrong guess at one card doesn't lock the others out.
    key = f"{request.client.host if request.client else 'unknown'}:{learner.public_id}"
    wait = learner_sign_in.limiter.wait_seconds(key)
    if wait:
        raise HTTPException(
            429, f"Too many tries. Try again in {wait} seconds.", {"Retry-After": str(wait)}
        )
    ok = learner_sign_in.matches(body.pictures, learner.pictures)
    learner_sign_in.limiter.record(key, ok)
    if not ok:
        raise HTTPException(401, "Those are not your pictures. Try again.")
    return SignInOut(
        token=learner_sign_in.issue_token(learner.public_id),
        expires_in=learner_sign_in.hub_pin.TOKEN_SECONDS,
    )


@router.post(
    "/{learner_id}/pictures",
    response_model=LearnerOut,
    dependencies=[Depends(require_grown_up)],
)
def new_pictures(learner_id: LearnerId, store: LearnerStoreDep) -> LearnerOut:
    """Give the learner new secret pictures, for when they forget or someone saw them."""
    store.new_pictures(learner_id)
    learner = _get_or_404(store, learner_id)
    learner_sign_in.forget_tries(learner.public_id)
    return _out(learner, True)


@router.get("/{learner_id}", response_model=LearnerOut)
def get_learner(
    learner_id: LearnerId,
    store: LearnerStoreDep,
    authorization: Annotated[str | None, Header()] = None,
) -> LearnerOut:
    return _out(_get_or_404(store, learner_id), is_grown_up(authorization))


@router.get("/{learner_id}/progress", response_model=list[SkillProgressOut])
def get_progress(learner_id: LearnerId, store: LearnerStoreDep) -> list[SkillProgressOut]:
    """Totals and mastery for each skill practised, most recent first."""
    _get_or_404(store, learner_id)
    mastery = _mastery(store, learner_id)
    none_answered = skill_mastery([], settings.TIMEZONE)
    out = []
    for p in store.progress(learner_id):
        m = mastery.get(p.skill_id, none_answered)
        # Started a problem but not answered anything yet: still practising.
        status: Status = "practising" if m.status == "not-started" else m.status
        out.append(
            SkillProgressOut(
                **p.__dict__,
                status=status,
                recent_total=m.recent_total,
                recent_correct=m.recent_correct,
                correct_days=m.correct_days,
            )
        )
    return out


@router.get("/{learner_id}/next-skill", response_model=NextSkillOut)
def get_next_skill(
    learner_id: LearnerId,
    store: LearnerStoreDep,
    placements: PlacementStoreDep,
    skill_map: SkillMapDep,
) -> NextSkillOut:
    """The skill this learner should work on next.

    The first skill in teaching order that isn't mastered yet and whose
    prerequisites are all mastered. Skills the latest placement check found known
    count as mastered. A new learner with no placement check starts at the first skill.
    """
    learner = _get_or_404(store, learner_id)
    with speaking(learner.language):
        return _next_skill(
            learning=_learning(store, placements, skill_map, learner_id), skill_map=skill_map
        )


def _next_skill(learning: _Learning, skill_map: SkillMap) -> NextSkillOut:
    today = review.today(settings.TIMEZONE)
    due = [p for p in _plans(learning, skill_map) if p.is_due(today)]
    if due:
        skill = skill_map.get(due[0].skill_id)
        return NextSkillOut(
            skill_id=skill.id,
            name=skill.name,
            grade=skill.grade,
            status="mastered",
            review=True,
            reason=_review_reason(due[0], today),
        )
    paused = (
        knowledge.paused(learning.answers, learning.statuses, settings.TIMEZONE, today)
        if settings.ARCX_KNOWLEDGE
        else set()
    )
    return next_skill_out(skill_map, learning.statuses, paused)


@router.get("/{learner_id}/path", response_model=PathOut)
def get_path(
    learner_id: LearnerId,
    store: LearnerStoreDep,
    placements: PlacementStoreDep,
    skill_map: SkillMapDep,
) -> PathOut:
    """The learner's skill path: every skill's status, for the child's "My path" screen.

    Uses the same rules as lessons and the class view, so all three always agree.
    """
    _get_or_404(store, learner_id)
    statuses = learner_statuses(store, placements, skill_map, learner_id)
    nxt = next_skill(skill_map, statuses)
    return PathOut(
        skills=[
            PathSkillOut(
                id=s.id,
                name=s.name,
                grade=s.grade,
                substrand=s.substrand,
                status=statuses.get(s.id, "not-started"),
            )
            for s in skill_map
            if has_generator(s.id)
        ],
        working_on=nxt.skill.id if nxt.skill else None,
    )


@router.get("/{learner_id}/reviews", response_model=list[ReviewOut])
def get_reviews(
    learner_id: LearnerId,
    store: LearnerStoreDep,
    placements: PlacementStoreDep,
    skill_map: SkillMapDep,
) -> list[ReviewOut]:
    """The review schedule for every mastered skill, soonest first. For teachers and parents."""
    _get_or_404(store, learner_id)
    today = review.today(settings.TIMEZONE)
    return [
        ReviewOut(
            skill_id=p.skill_id,
            name=skill_map.get(p.skill_id).name,
            last_seen=p.last_seen,
            streak_days=p.streak_days,
            due_on=p.due_on,
            due=p.is_due(today),
        )
        for p in _plans(_learning(store, placements, skill_map, learner_id), skill_map)
    ]


@router.delete("/{learner_id}/progress", status_code=204, dependencies=[Depends(require_grown_up)])
def reset_progress(learner_id: LearnerId, store: LearnerStoreDep) -> Response:
    """Delete all of a learner's problems, answers and placement checks, but keep the learner."""
    _get_or_404(store, learner_id)
    store.reset_progress(learner_id)
    return Response(status_code=204)


@router.delete("/{learner_id}", status_code=204, dependencies=[Depends(require_grown_up)])
def delete_learner(learner_id: LearnerId, store: LearnerStoreDep) -> Response:
    """Delete a learner and everything stored about them."""
    if not store.delete(learner_id):
        raise HTTPException(404, "Learner not found")
    return Response(status_code=204)
