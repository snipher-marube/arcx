"""This week's plan for a class: up to three groups to teach, and what to do with each.

Built from the class overview (what each learner is working on, and the mistakes
they keep making), so it always matches lessons and the class view. Every word comes
from code and the catalogues (backend/locales, backend/misconceptions), never from
the AI model, and the same class data always gives the same plan.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from services.answer_checker import MISCONCEPTIONS
from services.messages import msg
from services.skill_map import SkillMap

MAX_GROUPS = 3

ActivityKind = Literal["teach-the-class", "worksheet", "class-activity"]


@dataclass(frozen=True)
class Activity:
    kind: ActivityKind
    text: str | None = None  # the class activity's words; None for the app's own screens


@dataclass(frozen=True)
class PlanGroup:
    skill_id: str
    learner_ids: list[int]
    mistake_id: str | None  # the mistake most of this group keeps making, if any
    mistake_learner_ids: list[int]
    sentence: str
    activities: list[Activity] = field(default_factory=list)


def build_plan(
    skill_map: SkillMap,
    working_on: Mapping[int, str | None],
    mistakes: Mapping[int, Sequence[tuple[str, int]]],
) -> list[PlanGroup]:
    """Up to MAX_GROUPS groups: the skills most learners are working on, biggest first,
    then in teaching order.

    `working_on` maps each learner to the skill they are learning now (None when
    everything is mastered). `mistakes` maps a learner to the mistakes they keep making,
    as (misconception id, problems it was made on).
    """
    order = {s.id: i for i, s in enumerate(skill_map)}
    by_skill: dict[str, list[int]] = {}
    for learner_id, skill_id in sorted(working_on.items()):
        if skill_id is not None:
            by_skill.setdefault(skill_id, []).append(learner_id)
    ranked = sorted(by_skill.items(), key=lambda kv: (-len(kv[1]), order[kv[0]]))
    return [_group(skill_map, skill_id, ids, mistakes) for skill_id, ids in ranked[:MAX_GROUPS]]


def _group(
    skill_map: SkillMap,
    skill_id: str,
    learner_ids: list[int],
    mistakes: Mapping[int, Sequence[tuple[str, int]]],
) -> PlanGroup:
    skill = skill_map.get(skill_id)
    mistake_id, made_by = _main_mistake(learner_ids, mistakes)
    sentence = msg("plan.working-on", count=len(learner_ids), skill=skill.name)
    activities = [Activity("teach-the-class"), Activity("worksheet")]
    if mistake_id is not None:
        m = MISCONCEPTIONS[mistake_id]
        sentence += " " + msg("plan.mistake", count=len(made_by), note=m.teacher_note)
        activities.append(Activity("class-activity", m.class_activity))
    return PlanGroup(skill_id, learner_ids, mistake_id, made_by, sentence, activities)


def _main_mistake(
    learner_ids: list[int], mistakes: Mapping[int, Sequence[tuple[str, int]]]
) -> tuple[str | None, list[int]]:
    """The mistake the most learners in the group make (then the most problems, then by
    id, so ties always break the same way), and who makes it."""
    learners: Counter[str] = Counter()
    problems: Counter[str] = Counter()
    for lid in learner_ids:
        for mid, n in mistakes.get(lid, ()):
            if mid in MISCONCEPTIONS:  # ids renamed or removed since the answer was stored
                learners[mid] += 1
                problems[mid] += n
    if not learners:
        return None, []
    best = min(learners, key=lambda mid: (-learners[mid], -problems[mid], mid))
    made_by = [lid for lid in learner_ids if any(m == best for m, _ in mistakes.get(lid, ()))]
    return best, made_by
