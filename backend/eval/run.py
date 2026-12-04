"""Run the evaluation set against the AI model and report how well it follows the rules.

Every job the app gives the model is tried here, and each reply goes through the
same check the app uses before a child sees anything:

- sums: write the sum for a word problem (eval/cases.yaml story_sums). Passes when
  the app would show the right sum (services/story_sums.py).
- questions: answer a sum code doesn't explain (eval/cases.yaml questions). Passes
  when the answer after "=" is right (services/math_verifier.py).
- stories: write a word problem for a generated sum, for every adding and take-away
  skill. Passes services/word_problems.check_story.
- feedback: write a praise or "not yet" line. Passes services/feedback_lines.check_line.

It's slow on a laptop (seconds to a minute per reply), so start small:

    uv run python -m eval.run sums --limit 5
    uv run python -m eval.run                      # every task, about 200 replies
    OLLAMA_MODEL=gemma3:1b OLLAMA_NUM_GPU=0 uv run python -m eval.run --out gemma.jsonl

Each reply is written to --out (one JSON line per reply) as it arrives, so a long
run can be read while it goes and isn't lost if it stops.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import sys
import time
from collections.abc import AsyncIterator
from pathlib import Path

import yaml

from config import settings
from services import feedback_lines, ollama_client, story_sums, word_problems
from services.math_verifier import verify
from services.problems import generate_problem
from services.skill_map import load_skill_map

CASES_PATH = Path(__file__).resolve().parent / "cases.yaml"
STORIES_PER_SKILL = 3
LINES_PER_SITUATION = 10


def load_cases(path: Path = CASES_PATH) -> dict[str, list[dict]]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# Each task yields (input, ask the model, check the reply -> reasons it failed).


async def _sums(cases: dict) -> AsyncIterator:
    for case in cases["story_sums"]:
        story, want = case["story"], case["sum"]

        def check(reply: str, story: str = story, want: str = want) -> list[str]:
            numbers, sign = story_sums.checkable(story)
            got = story_sums.check_model_sum(reply, numbers, sign)
            return [] if got == want else [f"The app would show {got!r}, not {want!r}"]

        yield story, story_sums.ask_for_sum(story), check


async def _questions(cases: dict) -> AsyncIterator:
    for case in cases["questions"]:
        question, want = case["question"], case["answer"]

        def check(reply: str, question: str = question, want: float = want) -> list[str]:
            got = verify(question, reply)["model_answer"]
            if got is None:
                return ["No answer after '='"]
            return [] if got == want else [f"Answered {got:g}"]

        yield question, ollama_client.generate_tutor_response(question, case["grade"]), check


async def _stories(cases: dict, rng: random.Random) -> AsyncIterator:
    for skill in load_skill_map():
        for _ in range(STORIES_PER_SKILL):
            problem = generate_problem(skill, rng)
            if not word_problems.can_write_story(problem):
                break  # a skill's problems are all one kind
            cast = word_problems.pick_cast(rng)
            prompt = word_problems.build_prompt(problem, skill.grade, cast)

            def check(reply: str, problem=problem, cast=cast) -> list[str]:
                return word_problems.check_story(word_problems._clean(reply), problem, cast)

            yield (
                f"{skill.id}: {problem.question}",
                ollama_client.chat(prompt, "Write the word problem."),
                check,
            )


async def _feedback(cases: dict, rng: random.Random) -> AsyncIterator:
    for situation in feedback_lines.SITUATIONS:
        for _ in range(LINES_PER_SITUATION):
            focus = rng.choice(feedback_lines.FOCUSES[situation])
            prompt = feedback_lines.build_prompt(situation, [], focus)

            def check(reply: str, situation: str = situation) -> list[str]:
                return feedback_lines.check_line(feedback_lines._clean(reply), situation)

            yield f"{situation}: {focus}", ollama_client.chat(prompt, "Write the sentence."), check


TASKS = {
    "sums": lambda cases, rng: _sums(cases),
    "questions": lambda cases, rng: _questions(cases),
    "stories": _stories,
    "feedback": _feedback,
}


async def run_task(name: str, cases: dict, rng: random.Random, limit: int | None, out) -> dict:
    """Ask the model about each input of one task; a summary of how it did."""
    passed = failed = timed_out = 0
    seconds = []
    async for given, reply_coro, check in TASKS[name](cases, rng):
        if limit is not None and passed + failed + timed_out >= limit:
            reply_coro.close()
            break
        start = time.monotonic()
        try:
            reply = await reply_coro
        except ollama_client.TutorTimeoutError:
            reply, reasons = None, ["Timed out"]
            timed_out += 1
        else:
            reasons = check(reply)
            passed += not reasons
            failed += bool(reasons)
        seconds.append(time.monotonic() - start)
        record = {"task": name, "input": given, "reply": reply, "reasons": reasons}
        print(json.dumps(record, ensure_ascii=False), file=out, flush=True)
        print(f"  {'ok ' if not reasons else 'NO '} {given[:70]}", flush=True)
    total = passed + failed + timed_out
    return {
        "task": name,
        "passed": passed,
        "total": total,
        "timed_out": timed_out,
        "median_seconds": round(statistics.median(seconds), 1) if seconds else None,
    }


async def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("tasks", nargs="*", help=f"some of {', '.join(TASKS)} (default: all)")
    parser.add_argument("--limit", type=int, help="at most this many replies per task")
    parser.add_argument("--out", type=Path, default=Path("eval-results.jsonl"))
    parser.add_argument("--seed", type=int, default=1, help="for the generated sums")
    args = parser.parse_args(argv)
    if unknown := set(args.tasks) - set(TASKS):
        parser.error(f"unknown task {', '.join(sorted(unknown))}; choose from {', '.join(TASKS)}")

    cases, rng = load_cases(), random.Random(args.seed)
    print(f"Model {settings.OLLAMA_MODEL}, replies to {args.out}")
    summaries = []
    with args.out.open("w", encoding="utf-8") as out:
        for name in args.tasks or TASKS:
            print(f"\n{name}")
            summaries.append(await run_task(name, cases, rng, args.limit, out))
    print(f"\n{settings.OLLAMA_MODEL}")
    for s in summaries:
        share = f"{s['passed'] / s['total']:.0%}" if s["total"] else "-"
        print(
            f"  {s['task']:<10} {s['passed']:>3}/{s['total']:<3} passed ({share}),"
            f" {s['timed_out']} timed out, median {s['median_seconds']} s per reply"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(sys.argv[1:])))
