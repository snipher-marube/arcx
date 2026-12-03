"""Lesson API: the teaching engine over HTTP.

Flow for one problem:
  1. POST /api/lesson/problems            {"skill_id": ...}  -> a problem, without its answer
  2. POST /api/lesson/problems/{id}/answer {"answer": ...}   -> correct? feedback, hint step
  3. GET  /api/lesson/problems/{id}/hints?start=...          -> the hint ladder

Pass a `learner_id` when asking for a problem to record the answers in that learner's
progress. Without it, the problem is anonymous practice. No AI runs here: some adding and
take-away problems are word problems the AI wrote earlier (services/background_writer.py),
but their sums and answers come from the problem generator.
See docs/PEDAGOGY.md and docs/API.md.
"""

from __future__ import annotations

import random

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from config import settings
from dependencies import (
    FeedbackStoreDep,
    LearnerStoreDep,
    ProblemStoreDep,
    SkillMapDep,
    StoryStoreDep,
)
from services.answer_checker import HintStep, check_answer
from services.explanations import can_explain, explanation
from services.hints import hint_ladder
from services.problem_store import ProblemStore, StoredProblem
from services.problems import Problem, generate_problem, has_generator, is_story
from services.story_store import StoryStore

router = APIRouter(prefix="/api/lesson", tags=["lesson"])


# --- Models -----------------------------------------------------------------------


class SkillOut(BaseModel):
    id: str
    name: str
    grade: int
    strand: str
    substrand: str
    requires: list[str]
    description: str
    examples: list[str]


class NewProblemIn(BaseModel):
    skill_id: str = Field(examples=["add-within-10"])
    learner_id: int | None = Field(
        default=None, description="Record answers in this learner's progress. Omit to practise."
    )


class ProblemOut(BaseModel):
    id: str
    skill_id: str
    kind: str
    question: str
    operands: list[int] = Field(
        description="The numbers the screen shows (for visuals). The answer is never included."
    )
    choices: list[str] = Field(
        default_factory=list,
        description="Words to tap instead of typing a number. Answer with the position of "
        "the chosen word (0 for the first). Empty for number answers.",
    )
    story: bool = Field(
        default=False, description="True when `question` is a word problem, not a plain sum"
    )
    can_explain: bool = Field(
        default=False, description='True when "Explain it another way" can be offered'
    )


class ExplanationOut(BaseModel):
    text: str | None = Field(
        description="The problem taught a second way, different from the first hint. Never "
        "the answer. None for problems that can't be explained this way: show the hints."
    )


class AnswerIn(BaseModel):
    answer: int = Field(ge=0, le=10_000)


class AnswerOut(BaseModel):
    correct: bool
    feedback: str = Field(description="Short, kind words to show and read aloud to the child")
    misconception: str | None = Field(
        description="Id of the recognised mistake, if any (for teachers, not shown to the child)"
    )
    next_hint: HintStep | None = Field(
        description="Hint-ladder step to offer next. None when the answer is correct."
    )
    attempts: int


class VisualOut(BaseModel):
    type: str
    params: dict[str, int | list[int]]


class WorkedExampleOut(BaseModel):
    kind: str
    question: str
    operands: list[int] = Field(description="The example's numbers, for drawing its visual")
    steps: list[str]


class HintOut(BaseModel):
    step: HintStep
    text: str
    visual: VisualOut | None
    example: WorkedExampleOut | None


# --- Routes -----------------------------------------------------------------------


@router.get("/skills", response_model=list[SkillOut])
async def list_skills(skill_map: SkillMapDep) -> list[SkillOut]:
    """All skills, in teaching order (prerequisites first)."""
    return [
        SkillOut(
            id=s.id,
            name=s.name,
            grade=s.grade,
            strand=s.strand,
            substrand=s.substrand,
            requires=list(s.requires),
            description=s.description,
            examples=list(s.examples),
        )
        for s in skill_map
    ]


@router.post(
    "/problems",
    response_model=ProblemOut,
    status_code=201,
    responses={404: {"description": "Unknown skill or learner, or no problems for this skill yet"}},
)
def new_problem(
    body: NewProblemIn,
    skill_map: SkillMapDep,
    store: ProblemStoreDep,
    learners: LearnerStoreDep,
    stories: StoryStoreDep,
) -> ProblemOut:
    """A new problem for a skill. The answer stays on the server."""
    if body.skill_id not in skill_map:
        raise HTTPException(404, f"Unknown skill: {body.skill_id}")
    if not has_generator(body.skill_id):
        raise HTTPException(404, f"No problems for skill {body.skill_id} yet")
    if body.learner_id is not None and learners.get(body.learner_id) is None:
        raise HTTPException(404, f"Unknown learner: {body.learner_id}")

    problem = _pick_problem(body.skill_id, skill_map, stories)
    stored = store.add(problem, learner_id=body.learner_id)
    p = stored.problem
    return ProblemOut(
        id=stored.id,
        skill_id=p.skill_id,
        kind=p.kind,
        question=p.question,
        operands=list(p.operands),
        choices=list(p.choices),
        story=is_story(p),
        can_explain=can_explain(p),
    )


_rng = random.Random()


def _pick_problem(skill_id: str, skill_map, stories: StoryStore) -> Problem:
    """Sometimes a saved word problem (STORY_SHARE of the time), otherwise a new sum."""
    if _rng.random() < settings.STORY_SHARE:
        story = stories.take(skill_id)
        if story is not None:
            return story.problem
    return generate_problem(skill_map.get(skill_id))


@router.post(
    "/problems/{problem_id}/answer",
    response_model=AnswerOut,
    responses={404: {"description": "Problem not found"}},
)
def answer_problem(
    problem_id: str, body: AnswerIn, store: ProblemStoreDep, feedback: FeedbackStoreDep
) -> AnswerOut:
    """Check the child's answer. Wrong answers get kind feedback and a hint step.

    Praise, and "not yet" when no specific mistake is recognised, are varied lines the
    AI wrote earlier (services/feedback_lines.py), or fixed lines until there are some.
    A recognised mistake always gets its own fixed feedback, which names the mistake.
    """
    stored = _get_or_404(store, problem_id)
    result = check_answer(stored.problem, body.answer)
    m = result.misconception
    attempts = store.record_attempt(problem_id, body.answer, result.correct, m.id if m else None)

    if result.correct:
        return AnswerOut(
            correct=True,
            feedback=feedback.take("first-try" if attempts == 1 else "after-trying"),
            misconception=None,
            next_hint=None,
            attempts=attempts,
        )
    return AnswerOut(
        correct=False,
        feedback=m.feedback if m else feedback.take("not-yet"),
        misconception=m.id if m else None,
        next_hint=m.hint if m else "nudge",
        attempts=attempts,
    )


@router.get(
    "/problems/{problem_id}/hints",
    response_model=list[HintOut],
    responses={404: {"description": "Problem not found"}},
)
def get_hints(
    problem_id: str,
    store: ProblemStoreDep,
    skill_map: SkillMapDep,
    start: HintStep = "nudge",
) -> list[HintOut]:
    """The hint ladder for a problem, from `start` onwards. Same hints every time."""
    stored = _get_or_404(store, problem_id)
    skill = skill_map.get(stored.problem.skill_id)
    ladder = hint_ladder(stored.problem, skill, random.Random(stored.seed), start=start)
    return [
        HintOut(
            step=h.step,
            text=h.text,
            visual=VisualOut(type=h.visual.type, params=h.visual.params) if h.visual else None,
            example=(
                WorkedExampleOut(
                    kind=h.example.problem.kind,
                    question=h.example.problem.question,
                    operands=list(h.example.problem.operands),
                    steps=list(h.example.steps),
                )
                if h.example
                else None
            ),
        )
        for h in ladder
    ]


@router.post(
    "/problems/{problem_id}/explain",
    response_model=ExplanationOut,
    responses={404: {"description": "Problem not found"}},
)
def explain_problem(problem_id: str, store: ProblemStoreDep) -> ExplanationOut:
    """The problem taught a second way, for a child who is still stuck. Written in code.

    Only the problem's own numbers and their tens and ones, so never the answer.
    """
    stored = _get_or_404(store, problem_id)
    return ExplanationOut(text=explanation(stored.problem))


def _get_or_404(store: ProblemStore, problem_id: str) -> StoredProblem:
    stored = store.get(problem_id)
    if stored is None:
        raise HTTPException(404, "Problem not found. Ask for a new problem.")
    return stored
