from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from config import settings
from services.math_verifier import extract_expression, verify
from services.ollama_client import (
    TutorTimeoutError,
    TutorUnavailableError,
    generate_tutor_response,
)
from services.story_sums import explain_story
from services.topic_guard import has_numbers, not_sure_reply, off_topic_reply
from services.typed_sums import explain_typed_sum

router = APIRouter(prefix="/api/tutor", tags=["tutor"])


# Long enough for a Lower Primary word problem, short enough to keep the model fast.
MAX_QUESTION_LENGTH = 500

Question = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_LENGTH),
]


class TutorRequest(BaseModel):
    question: Question = Field(
        description="The learner's question. Surrounding spaces are trimmed.",
        examples=["Wanjiru has 5 mangoes and buys 3 more. How many does she have?"],
    )
    grade: int = Field(
        default_factory=lambda: settings.GRADE_LEVEL,
        ge=1,
        le=3,
        description="Grade level (Lower Primary: 1-3). Defaults to GRADE_LEVEL.",
    )


class TutorResponse(BaseModel):
    reply: str = Field(
        description=(
            "What to show the child: the explanation only when code confirmed its answer, "
            "otherwise a fixed reply from backend/prompts/, so a child never sees "
            "maths that wasn't checked."
        )
    )
    explanation: str
    model_answer: float | None
    correct_answer: float | None
    is_correct: bool | None
    verification_note: str


@router.post(
    "/ask",
    response_model=TutorResponse,
    responses={
        503: {"description": "The local AI model is not running or not installed"},
        504: {"description": "The model took longer than OLLAMA_TIMEOUT to answer"},
    },
)
async def ask_tutor(req: TutorRequest):
    # Child safety: a question with no numbers isn't sent to the model at all.
    if not has_numbers(req.question):
        return TutorResponse(
            reply=off_topic_reply(),
            explanation=off_topic_reply(),
            model_answer=None,
            correct_answer=None,
            is_correct=None,
            verification_note="No numbers in the question, so the model was not asked",
        )
    expression = extract_expression(req.question)
    if expression is None:
        # A word problem: the model writes the sum, and code checks it against the
        # story before working it out. The model's own words are never shown.
        try:
            steps = await explain_story(req.question)
        except TutorUnavailableError as e:
            raise HTTPException(status_code=503, detail=str(e)) from e
        except TutorTimeoutError as e:
            raise HTTPException(status_code=504, detail=str(e)) from e
        return TutorResponse(
            reply=steps or not_sure_reply(),
            explanation=steps or "",
            model_answer=None,
            correct_answer=None,
            is_correct=None,
            verification_note=(
                "A word problem: the model wrote the sum, code checked and explained it"
                if steps
                else "A word problem code can't check, so no answer is shown"
            ),
        )
    # Adding and take-away are explained in code: instant, and always right. The
    # model was slow (about a minute on a laptop) and its steps could be muddled.
    steps = explain_typed_sum(expression)
    if steps is not None:
        return TutorResponse(
            reply=steps,
            explanation=steps,
            model_answer=None,
            correct_answer=None,
            is_correct=None,
            verification_note="An adding or take-away sum: explained in code, not by the model",
        )
    try:
        explanation = await generate_tutor_response(req.question, req.grade)
    except TutorUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except TutorTimeoutError as e:
        raise HTTPException(status_code=504, detail=str(e)) from e
    result = verify(req.question, explanation)
    return TutorResponse(
        reply=explanation if result["is_correct"] else not_sure_reply(),
        explanation=explanation,
        model_answer=result["model_answer"],
        correct_answer=result["correct_answer"],
        is_correct=result["is_correct"],
        verification_note=result["reason"],
    )
