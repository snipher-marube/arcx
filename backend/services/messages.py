"""The words a child reads or hears, from `backend/locales/<language>.json`.

    msg("problem.number-after", n=15)        -> "What number comes after 15?"
    msg("problem.count-money")               -> "How many shillings are there altogether?"
    names("days")                            -> ("Monday", ..., "Sunday")

Keys are grouped by topic. `{name}` blanks are filled from the keyword arguments; an
entry with "one" and "other" picks by `count`. A key missing from a language falls
back to English, and a key missing from English is an error, so a typo fails a test.
Same format as the web app's catalogue (frontend/src/locales/en.json).

Only English exists for now; Kiswahili comes in PR-11 and the learner's own
language in PR-10d. Feedback for a recognised mistake moves to PR-12's
misconceptions files, and the AI model's own wording isn't here: its prompts are
in backend/prompts/.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"
DEFAULT = "en"
_BLANK = re.compile(r"\{(\w+)\}")


@cache
def _catalogue(language: str) -> dict:
    path = LOCALES_DIR / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _lookup(catalogue: dict, key: str):
    node = catalogue
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def _entry(key: str, language: str):
    entry = _lookup(_catalogue(language), key)
    if entry is None:
        entry = _lookup(_catalogue(DEFAULT), key)
    if entry is None:
        raise KeyError(f'No text for "{key}" in backend/locales/{DEFAULT}.json')
    return entry


def msg(key: str, language: str = DEFAULT, /, **params: object) -> str:
    entry = _entry(key, language)
    if isinstance(entry, dict) and "other" in entry:
        entry = entry["one"] if params.get("count") == 1 else entry["other"]
    if not isinstance(entry, str):
        raise KeyError(f'"{key}" is a group, not a text')

    def fill(m: re.Match) -> str:
        if m[1] not in params:
            raise KeyError(f'"{key}" needs {{{m[1]}}}')
        return str(params[m[1]])

    return _BLANK.sub(fill, entry)


def names(key: str, language: str = DEFAULT) -> tuple[str, ...]:
    """A list of words, in order: days of the week, shape names."""
    entry = _entry(key, language)
    if not isinstance(entry, list):
        raise KeyError(f'"{key}" is not a list')
    return tuple(entry)
