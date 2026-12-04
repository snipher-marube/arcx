"""The evaluation set (eval/cases.yaml) is well formed, and eval/run.py scores replies."""

import asyncio
import io
import random

import pytest

from eval import run
from services import ollama_client, story_sums
from services.math_verifier import extract_expression, verify
from services.typed_sums import explain_typed_sum

CASES = run.load_cases()


def test_at_least_100_cases_across_grades_1_to_3():
    all_cases = CASES["story_sums"] + CASES["questions"]
    assert len(all_cases) >= 100
    assert {c["grade"] for c in all_cases} == {1, 2, 3}


@pytest.mark.parametrize("case", CASES["story_sums"], ids=lambda c: c["story"][:40])
def test_story_case_is_checked_by_the_app(case):
    # The app asks the model only for stories it can check, and the right sum must pass.
    found = story_sums.checkable(case["story"])
    assert found is not None, "The app would never ask the model about this story"
    assert story_sums.check_model_sum(case["sum"], *found) == case["sum"]


@pytest.mark.parametrize("case", CASES["questions"], ids=lambda c: c["question"])
def test_question_goes_to_the_model_and_has_the_right_answer(case):
    expression = extract_expression(case["question"])
    assert expression is not None and explain_typed_sum(expression) is None
    assert verify(case["question"], f"= {case['answer']}")["is_correct"]


def test_run_scores_sums_and_writes_each_reply(monkeypatch):
    replies = iter(["3 + 4", "9 + 2"])  # the second has the wrong sign

    async def fake_chat(*_args, **_kwargs):
        return next(replies)

    monkeypatch.setattr(story_sums, "chat", fake_chat)
    out = io.StringIO()
    summary = asyncio.run(run.run_task("sums", CASES, random.Random(1), 2, out))
    assert summary["passed"] == 1 and summary["total"] == 2
    assert len(out.getvalue().splitlines()) == 2


def test_run_counts_timeouts(monkeypatch):
    async def slow_chat(*_args, **_kwargs):
        raise ollama_client.TutorTimeoutError("too slow")

    monkeypatch.setattr(ollama_client, "chat", slow_chat)
    summary = asyncio.run(run.run_task("feedback", CASES, random.Random(1), 3, io.StringIO()))
    assert summary == {**summary, "passed": 0, "total": 3, "timed_out": 3}
