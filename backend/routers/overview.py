"""The class overview, for teachers and parents.

Every learner's progress on one page, and suggested groups: learners working on
the same skill, so a teacher can teach them together. It uses the same mastery
and next-skill rules as lessons, so it always matches what each child sees. See
docs/PEDAGOGY.md ("Visible progress for teachers and parents").
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from dependencies import LearnerStoreDep, PlacementStoreDep, SkillMapDep
from routers.learners import MASTERY_RULE, learner_statuses
from services.mastery import Status, next_skill
from services.problems import has_generator

router = APIRouter(prefix="/api/overview", tags=["overview"])


class SkillOut(BaseModel):
    id: str
    name: str
    grade: int


class LearnerOverviewOut(BaseModel):
    id: int
    nickname: str
    avatar: str | None
    working_on: str | None = Field(
        description="The skill this learner is learning now, as in lessons (not counting "
        "quick reviews). None when every skill is mastered."
    )
    mastered: int = Field(description="How many skills are mastered")
    statuses: dict[str, Status] = Field(description=f"Every skill's status. {MASTERY_RULE}")
    last_practised: str | None = Field(description="When the learner last answered a problem")


class GroupOut(BaseModel):
    skill_id: str | None = Field(description="None for learners who have mastered everything")
    name: str
    grade: int | None
    learner_ids: list[int]


class OverviewOut(BaseModel):
    skills: list[SkillOut] = Field(description="Every skill, in teaching order")
    learners: list[LearnerOverviewOut] = Field(description="By nickname")
    groups: list[GroupOut] = Field(
        description="Learners working on the same skill, in teaching order. Only skills "
        "someone is working on."
    )


ALL_DONE = "Mastered every skill"


@router.get("", response_model=OverviewOut)
def get_overview(
    store: LearnerStoreDep, placements: PlacementStoreDep, skill_map: SkillMapDep
) -> OverviewOut:
    """Every learner's progress, and suggested groups for teaching together."""
    skills = [s for s in skill_map if has_generator(s.id)]
    learners = []
    for learner in sorted(store.list(), key=lambda lr: lr.nickname.lower()):
        statuses = learner_statuses(store, placements, learner.id)
        nxt = next_skill(skill_map, statuses)
        progress = store.progress(learner.id)
        learners.append(
            LearnerOverviewOut(
                id=learner.id,
                nickname=learner.nickname,
                avatar=learner.avatar,
                working_on=nxt.skill.id if nxt.skill else None,
                mastered=sum(statuses.get(s.id) == "mastered" for s in skills),
                statuses={s.id: statuses.get(s.id, "not-started") for s in skills},
                last_practised=progress[0].last_practised if progress else None,
            )
        )

    groups = [
        GroupOut(
            skill_id=s.id,
            name=s.name,
            grade=s.grade,
            learner_ids=[lr.id for lr in learners if lr.working_on == s.id],
        )
        for s in skills
    ]
    groups = [g for g in groups if g.learner_ids]
    done = [lr.id for lr in learners if lr.working_on is None]
    if done:
        groups.append(GroupOut(skill_id=None, name=ALL_DONE, grade=None, learner_ids=done))

    return OverviewOut(
        skills=[SkillOut(id=s.id, name=s.name, grade=s.grade) for s in skills],
        learners=learners,
        groups=groups,
    )
