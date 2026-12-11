"""Content studio: write stories and feedback lines with the AI model, for a content pack.

Run on a machine with Ollama, not on a hub. Each item gets the same checks as the
background writer's (services/word_problems.py, services/feedback_lines.py), and is
saved as it is written, so a stopped run carries on where it left off:

    uv run python -m tools.studio write content/ --stories 20 --lines 30
    uv run python -m tools.studio check content/
    uv run python -m tools.pack build content/ --id kenya-g1 --kind content ...

`write` tops `content/stories/studio.json` up to `--stories` per adding and take-away
skill, and `content/feedback/lines.json` up to `--lines` per situation. `check` runs
the checks a hub runs on import. See docs/PACKS.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
from pathlib import Path

from services import ollama_client, packs
from services.background_writer import story_skills
from services.feedback_lines import SITUATIONS, same_line_key, write_feedback_line
from services.pack_format import PackError
from services.problems import generate_problem
from services.skill_map import SKILLS_DIR, load_skill_map
from services.word_problems import write_word_problem

MAX_MISSES = 10  # tries in a row with nothing new before giving up on one skill or situation


def _read(path: Path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def _save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)  # a stopped run never leaves half a file


async def write_stories(folder: Path, target: int, rng: random.Random) -> None:
    path = folder / "stories" / "studio.json"
    stories: list[dict] = _read(path, [])
    skills_dir = folder / "skills" if (folder / "skills").is_dir() else SKILLS_DIR
    for skill in story_skills(load_skill_map(skills_dir)):
        misses = 0
        while sum(s["skill_id"] == skill.id for s in stories) < target and misses < MAX_MISSES:
            problem = generate_problem(skill, rng)
            story = await write_word_problem(problem, skill.grade)
            if story is None or story in {s["story"] for s in stories}:
                misses += 1
                continue
            misses = 0
            stories.append(
                {"skill_id": skill.id, "kind": problem.kind,
                 "operands": list(problem.operands), "story": story}
            )  # fmt: skip
            _save(path, stories)
        have = sum(s["skill_id"] == skill.id for s in stories)
        print(f"  {skill.id:<40} {have:>4} / {target}")


async def write_lines(folder: Path, target: int) -> None:
    path = folder / "feedback" / "lines.json"
    lines: dict[str, list[str]] = _read(path, {})
    for situation in SITUATIONS:
        mine = lines.setdefault(situation, [])
        misses = 0
        while len(mine) < target and misses < MAX_MISSES:
            line = await write_feedback_line(situation, random.sample(mine, min(10, len(mine))))
            if line is None or same_line_key(line) in {same_line_key(x) for x in mine}:
                misses += 1
                continue
            misses = 0
            mine.append(line)
            _save(path, lines)
        print(f"  {situation:<40} {len(mine):>4} / {target}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m tools.studio", description=__doc__.split("\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    write = commands.add_parser("write", help="write stories and lines with Ollama, then check")
    write.add_argument("folder", type=Path, help="the content pack's folder")
    write.add_argument("--stories", type=int, default=20, help="per skill (default 20)")
    write.add_argument("--lines", type=int, default=30, help="per situation (default 30)")
    check = commands.add_parser("check", help="check a content folder as a hub would")
    check.add_argument("folder", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "write":
            print("Stories")
            asyncio.run(write_stories(args.folder, args.stories, random.Random()))
            print("Feedback lines")
            asyncio.run(write_lines(args.folder, args.lines))
        packs.check_content(args.folder)
    except ollama_client.TutorUnavailableError as e:
        print(f"The AI model can't be used: {e}. Start Ollama and run this again.")
        return 1
    except PackError as e:
        print(f"Not ready for a pack: {e}")
        return 1
    print(f"{args.folder} is ready: pack it with `python -m tools.pack build`.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
