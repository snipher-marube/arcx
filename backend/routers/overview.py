"""The class overview, for teachers and parents.

Every learner's progress on one page, and suggested groups: learners working on
the same skill, so a teacher can teach them together. It uses the same mastery
and next-skill rules as lessons, so it always matches what each child sees. See
docs/PEDAGOGY.md ("Visible progress for teachers and parents").
"""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from dependencies import LearnerStoreDep, PlacementStoreDep, SkillMapDep, require_grown_up
from routers.learners import MASTERY_RULE, CheckedBy, statuses_and_checks
from services.answer_checker import MISCONCEPTIONS
from services.learners import LearnerStore
from services.mastery import Status, next_skill
from services.problems import has_generator

router = APIRouter(
    prefix="/api/overview", tags=["overview"], dependencies=[Depends(require_grown_up)]
)


class SkillOut(BaseModel):
    id: str
    name: str
    grade: int


# Mistakes are looked for in this many of a learner's latest answers, and shown when
# made on at least this many problems: a pattern to teach, not a one-off slip.
RECENT_ANSWERS = 40
MISTAKE_MIN_PROBLEMS = 2


class MistakeOut(BaseModel):
    id: str
    note: str = Field(description="What the mistake looks like and what helps, for the teacher")
    problems: int = Field(description="How many recent problems it was made on")
    skill_id: str = Field(description="The skill it was last made on")


class MistakeGroupOut(BaseModel):
    id: str
    note: str
    skill_id: str = Field(description="The skill to teach it with: where most made it last")
    learner_ids: list[int]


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
    checked: dict[str, CheckedBy] = Field(
        description="Mastered skills that practice hasn't mastered yet, and what confirmed "
        "them: the placement check, or the quick check (two right first tries). Worth a look "
        "by the teacher; skills not listed were mastered by practice, or aren't mastered."
    )
    last_practised: str | None = Field(description="When the learner last answered a problem")
    mistakes: list[MistakeOut] = Field(
        description=f"Mistakes made on at least {MISTAKE_MIN_PROBLEMS} problems in the last "
        f"{RECENT_ANSWERS} answers, most often first"
    )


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
    mistake_groups: list[MistakeGroupOut] = Field(
        description="Learners who keep making the same mistake (2 or more), most learners first"
    )


ALL_DONE = "Mastered every skill"


@router.get("", response_model=OverviewOut)
def get_overview(
    store: LearnerStoreDep,
    placements: PlacementStoreDep,
    skill_map: SkillMapDep,
    class_id: int | None = None,
) -> OverviewOut:
    """Every learner's progress (in one class, with `class_id`), and suggested groups
    for teaching together."""
    skills = [s for s in skill_map if has_generator(s.id)]
    learners = []
    for learner in sorted(store.list(class_id), key=lambda lr: lr.nickname.lower()):
        statuses, checked = statuses_and_checks(store, placements, skill_map, learner.id)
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
                checked={s.id: checked[s.id] for s in skills if s.id in checked},
                last_practised=progress[0].last_practised if progress else None,
                mistakes=_mistakes(store, learner.id),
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
        mistake_groups=_mistake_groups(learners),
    )


def _mistake_groups(learners: list[LearnerOverviewOut]) -> list[MistakeGroupOut]:
    """Mistakes two or more learners keep making, to teach together."""
    by_mistake: dict[str, list[tuple[int, str]]] = {}
    for lr in learners:
        for m in lr.mistakes:
            by_mistake.setdefault(m.id, []).append((lr.id, m.skill_id))
    groups = [
        MistakeGroupOut(
            id=mid,
            note=MISCONCEPTIONS[mid].teacher_note,
            skill_id=Counter(skill for _, skill in made).most_common(1)[0][0],
            learner_ids=[lid for lid, _ in made],
        )
        for mid, made in by_mistake.items()
        if len(made) >= 2
    ]
    return sorted(groups, key=lambda g: (-len(g.learner_ids), g.id))


def _mistakes(store: LearnerStore, learner_id: int) -> list[MistakeOut]:
    counts = store.recent_mistakes(learner_id, RECENT_ANSWERS)
    mistakes = [
        MistakeOut(id=mid, note=MISCONCEPTIONS[mid].teacher_note, problems=n, skill_id=skill)
        for mid, (n, skill) in counts.items()
        # Skip ids no longer in the rules (renamed or removed since the answer was stored).
        if n >= MISTAKE_MIN_PROBLEMS and mid in MISCONCEPTIONS
    ]
    return sorted(mistakes, key=lambda m: (-m.problems, m.id))
