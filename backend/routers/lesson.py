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
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

from config import settings
from dependencies import (
    FeedbackStoreDep,
    LearnerStoreDep,
    ProblemStoreDep,
    SkillMapDep,
    StoryStoreDep,
)
from services.answer_checker import RULES, HintStep, check_answer, wrong_answers
from services.explanations import can_explain, explanation
from services.feedback_store import FeedbackStore
from services.hints import hint_ladder
from services.learners import LearnerStore
from services.messages import current_language, speaking
from services.problem_store import (
    AttemptSource,
    DuplicateAttemptError,
    ProblemStore,
    StoredProblem,
)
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
    has_problems: bool = Field(description="False for skills with no problem generator yet")


class MistakeOut(BaseModel):
    id: str
    teacher_note: str


class SolutionOut(BaseModel):
    answer: str = Field(description="The answer as shown: a number, or the right choice's word")


class WrongAnswerOut(BaseModel):
    answers: list[str] = Field(description="Wrong answers that point to this mistake")
    teacher_note: str


class WorksheetProblemOut(BaseModel):
    kind: str
    question: str
    operands: list[int] = Field(description="The problem's numbers, for drawing its visual")
    choices: list[str]
    answer: str
    mistakes: list[WrongAnswerOut]


class NewProblemIn(BaseModel):
    skill_id: str = Field(examples=["add-within-10"])
    learner_id: int | UUID | None = Field(
        default=None,
        description="Record answers in this learner's progress (public_id, or deprecated "
        "integer id). Omit to practise.",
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


class AttemptIn(BaseModel):
    """Where an answer came from. Optional for older clients; send all three."""

    device_id: UUID | None = Field(default=None, description="Random id this device keeps")
    session_id: UUID | None = Field(default=None, description="Random id per app start")
    seq: int | None = Field(
        default=None, ge=0, description="This device's answer counter: one answer, one number"
    )

    @model_validator(mode="after")
    def _device_and_seq_together(self) -> AttemptIn:
        if (self.device_id is None) != (self.seq is None):
            raise ValueError("Send device_id and seq together")
        return self

    def source(self) -> AttemptSource:
        def text(value: UUID | None) -> str | None:
            return None if value is None else str(value)

        return AttemptSource(text(self.device_id), text(self.session_id), self.seq)


ALREADY_SAVED = "This answer was already saved."


class AnswerIn(AttemptIn):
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
            has_problems=has_generator(s.id),
        )
        for s in skill_map
    ]


@router.get(
    "/skills/{skill_id}/mistakes",
    response_model=list[MistakeOut],
    responses={404: {"description": "Unknown skill"}},
)
def skill_mistakes(skill_id: str, skill_map: SkillMapDep) -> list[MistakeOut]:
    """The mistakes the app recognises for a skill, with what helps. For teachers."""
    if skill_id not in skill_map:
        raise HTTPException(404, f"Unknown skill: {skill_id}")
    if skill_id not in _MISTAKES:
        _MISTAKES[skill_id] = _possible_mistakes(skill_map.get(skill_id))
    return [MistakeOut(id=i, teacher_note=note) for i, note in _MISTAKES[skill_id]]


_MISTAKES: dict[str, tuple[tuple[str, str], ...]] = {}  # skills don't change while running


def _possible_mistakes(skill) -> tuple[tuple[str, str], ...]:
    """(id, teacher note) of each mistake a skill's own problems can show, in rule order.

    Rules are filed by problem kind, so "add" rules include regrouping, which can't happen
    in Add within 10: a rule counts only if some wrong answer to a sample problem matches.
    """
    if not has_generator(skill.id):
        return ()
    # shortcut: 30 sample problems and answers below 10000; widen if a rare mistake is missed.
    rng = random.Random(0)
    found: dict[str, str] = {}
    for p in (generate_problem(skill, rng) for _ in range(30)):
        for m, matches in RULES.get(p.kind, []):
            if m.id not in found and any(g != p.answer and matches(p, g) for g in range(10000)):
                found[m.id] = m.teacher_note
    return tuple(found.items())


@router.get(
    "/skills/{skill_id}/worksheet",
    response_model=list[WorksheetProblemOut],
    responses={404: {"description": "Unknown skill, or no problems for this skill yet"}},
)
def worksheet(
    skill_id: str, skill_map: SkillMapDep, count: int = Query(default=10, ge=1, le=30)
) -> list[WorksheetProblemOut]:
    """Problems to print for the class, with an answer key that names the mistake behind
    common wrong answers. Plain sums, never word problems; nothing is saved."""
    if skill_id not in skill_map:
        raise HTTPException(404, f"Unknown skill: {skill_id}")
    if not has_generator(skill_id):
        raise HTTPException(404, f"No problems for skill {skill_id} yet")
    skill = skill_map.get(skill_id)
    problems: dict[tuple, Problem] = {}
    for _ in range(count * 5):  # small skills have few different problems: allow repeats
        p = generate_problem(skill)
        problems.setdefault((p.question, p.operands), p)
        if len(problems) == count:
            break
    picked = list(problems.values())
    while len(picked) < count:
        picked.append(generate_problem(skill))

    def shown(p: Problem, n: int) -> str:
        return p.choices[n] if p.choices else str(n)

    return [
        WorksheetProblemOut(
            kind=p.kind,
            question=p.question,
            operands=list(p.operands),
            choices=list(p.choices),
            answer=shown(p, p.answer),
            mistakes=[
                WrongAnswerOut(answers=[shown(p, g) for g in gs], teacher_note=m.teacher_note)
                for m, gs in wrong_answers(p)
            ],
        )
        for p in picked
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
    learner = None if body.learner_id is None else learners.get(body.learner_id)
    if body.learner_id is not None and learner is None:
        raise HTTPException(404, f"Unknown learner: {body.learner_id}")

    with speaking(learner.language if learner else "en"):
        problem = _pick_problem(body.skill_id, skill_map, stories)
    stored = store.add(problem, learner_id=learner.id if learner else None)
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
    """Sometimes a saved word problem (STORY_SHARE of the time), otherwise a new sum.
    The AI writes its stories in English, so other languages get the sum."""
    if _rng.random() < settings.STORY_SHARE and current_language() == "en":
        story = stories.take(skill_id)
        if story is not None:
            return story.problem
    return generate_problem(skill_map.get(skill_id))


@router.post(
    "/problems/{problem_id}/answer",
    response_model=AnswerOut,
    responses={
        404: {"description": "Problem not found"},
        409: {"description": "This device already sent this seq (the answer is saved)"},
    },
)
def answer_problem(
    problem_id: str,
    body: AnswerIn,
    store: ProblemStoreDep,
    feedback: FeedbackStoreDep,
    learners: LearnerStoreDep,
) -> AnswerOut:
    """Check the child's answer. Wrong answers get kind feedback and a hint step.

    Praise, and "not yet" when no specific mistake is recognised, are varied lines the
    AI wrote earlier (services/feedback_lines.py), or fixed lines until there are some.
    A recognised mistake always gets its own fixed feedback, which names the mistake.
    """
    stored = _get_or_404(store, problem_id)
    with speaking(_language(stored, learners)):
        return _answer(stored, body, store, feedback)


def _answer(
    stored: StoredProblem, body: AnswerIn, store: ProblemStore, feedback: FeedbackStore
) -> AnswerOut:
    problem_id = stored.id
    result = check_answer(stored.problem, body.answer)
    m = result.misconception
    try:
        attempts = store.record_attempt(
            problem_id, body.answer, result.correct, m.id if m else None, body.source()
        )
    except DuplicateAttemptError:
        raise HTTPException(409, ALREADY_SAVED) from None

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
    learners: LearnerStoreDep,
    start: HintStep = "nudge",
) -> list[HintOut]:
    """The hint ladder for a problem, from `start` onwards. Same hints every time."""
    stored = _get_or_404(store, problem_id)
    skill = skill_map.get(stored.problem.skill_id)
    with speaking(_language(stored, learners)):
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


@router.get(
    "/problems/{problem_id}/solution",
    response_model=SolutionOut,
    responses={
        403: {"description": "The problem is a learner's: they must work it out themselves"},
        404: {"description": "Problem not found"},
    },
)
def get_solution(problem_id: str, store: ProblemStoreDep) -> SolutionOut:
    """The answer, for Teach mode on the class screen. Only for problems with no learner."""
    stored = _get_or_404(store, problem_id)
    if stored.learner_id is not None:
        raise HTTPException(403, "This is a learner's problem, so the answer stays hidden.")
    p = stored.problem
    return SolutionOut(answer=p.choices[p.answer] if p.choices else str(p.answer))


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


def _language(stored: StoredProblem, learners: LearnerStore) -> str:
    """The language of the problem's learner. Teach mode problems have none: English."""
    learner = learners.get(stored.learner_id) if stored.learner_id is not None else None
    return learner.language if learner else "en"


def _get_or_404(store: ProblemStore, problem_id: str) -> StoredProblem:
    stored = store.get(problem_id)
    if stored is None:
        raise HTTPException(404, "Problem not found. Ask for a new problem.")
    return stored
