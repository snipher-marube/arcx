"""What the app says about each recognised mistake, from `backend/misconceptions/*.yaml`.

One file per sub-strand, like `skills/`. Each entry is keyed by a misconception id and has:

- `feedback`: said to the child, short and kind
- `teacher_note`: what the mistake means and what helps, for the class view
- `class_activity`: something to do with the whole class

Teachers can change the wording here without touching Python. The rules that detect
each mistake stay in code (`services/answer_checker.py`); every rule's id must have an
entry, and every entry a rule. Print how many mistakes each skill can recognise (it fails
if a skill recognises fewer than TARGET):

    uv run python -m services.misconceptions      (or `make misconceptions`)
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import yaml

MISCONCEPTIONS_DIR = Path(__file__).resolve().parent.parent / "misconceptions"
FIELDS = ("feedback", "teacher_note", "class_activity")
TARGET = 3  # mistakes each skill must recognise; fewer fails CI


@dataclass(frozen=True)
class Wording:
    feedback: str
    teacher_note: str
    class_activity: str


class MisconceptionError(Exception):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("Problems in the misconception files:\n- " + "\n- ".join(problems))


def load_wording(ids: Iterable[str], directory: Path = MISCONCEPTIONS_DIR) -> dict[str, Wording]:
    """Read every file in `directory` and check it covers exactly the rule `ids`."""
    problems: list[str] = []
    found: dict[str, Wording] = {}
    for path in sorted(directory.glob("*.yaml")):
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as e:
            problems.append(f"{path.name}: not valid YAML: {e}")
            continue
        if not isinstance(raw, dict):
            problems.append(f"{path.name}: should be a list of mistake ids")
            continue
        for mid, entry in raw.items():
            where = f"{path.name}: {mid}"
            if mid in found:
                problems.append(f"{where}: this id is in another file too")
            elif not isinstance(entry, dict) or sorted(entry) != sorted(FIELDS):
                problems.append(f"{where}: needs exactly {', '.join(FIELDS)}")
            elif not all(isinstance(entry[f], str) and entry[f].strip() for f in FIELDS):
                problems.append(f"{where}: {', '.join(FIELDS)} must all be filled in")
            else:
                found[mid] = Wording(**entry)
    ids = set(ids)
    problems += [f"{mid}: has a rule in answer_checker.py but no entry" for mid in ids - set(found)]
    problems += [f"{mid}: has an entry but no rule" for mid in set(found) - ids]
    if problems:
        raise MisconceptionError(problems)
    return found


def main() -> None:
    from services.answer_checker import possible_mistakes
    from services.problems import has_generator
    from services.skill_map import load_skill_map

    short = 0
    for skill in load_skill_map():
        if not has_generator(skill.id):
            continue
        ids = [m.id for m in possible_mistakes(skill)]
        if len(ids) < TARGET:
            short += 1
        flag = "  " if len(ids) >= TARGET else "! "
        print(f"{flag}{skill.id:<36} {len(ids)}  {', '.join(ids) or '-'}")
    print(f"\n{short} skills recognise fewer than {TARGET} mistakes (marked !).")
    if short:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
