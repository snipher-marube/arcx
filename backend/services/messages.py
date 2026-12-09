"""The words a child reads or hears, from `backend/locales/<language>.json`.

    msg("problem.number-after", n=15)        -> "What number comes after 15?"
    msg("problem.count-money")               -> "How many shillings are there altogether?"
    names("days")                            -> ("Monday", ..., "Sunday")

Keys are grouped by topic; most are for children, and `plan` is the weekly plan's
sentences for teachers. `{name}` blanks are filled from the keyword arguments; an
entry with "one" and "other" picks by `count`. A key missing from a language falls
back to English, and a key missing from English is an error, so a typo fails a test.
Same format as the web app's catalogue (frontend/src/locales/en.json).

The language is the learner's (`learners.language`): a route that knows the learner
wraps its work in `with speaking(learner.language):`, and every msg() and names()
inside uses it. Without that, English. Only English exists for now; Kiswahili
comes in PR-11. Feedback for a recognised mistake is in backend/misconceptions/
(services/misconceptions.py), and the AI model's own wording isn't here: its prompts are
in backend/prompts/.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from pathlib import Path

LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"
DEFAULT = "en"
_BLANK = re.compile(r"\{(\w+)\}")
_language: ContextVar[str] = ContextVar("language", default=DEFAULT)


def languages() -> list[str]:
    """The languages with a catalogue: what a learner can choose."""
    return sorted(p.stem for p in LOCALES_DIR.glob("*.json"))


def current_language() -> str:
    return _language.get()


@contextmanager
def speaking(language: str) -> Iterator[None]:
    """msg() and names() use `language` inside this block (per request, thread-safe)."""
    token = _language.set(language)
    try:
        yield
    finally:
        _language.reset(token)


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


def msg(key: str, language: str | None = None, /, **params: object) -> str:
    entry = _entry(key, language or _language.get())
    if isinstance(entry, dict) and "other" in entry:
        entry = entry["one"] if params.get("count") == 1 else entry["other"]
    if not isinstance(entry, str):
        raise KeyError(f'"{key}" is a group, not a text')

    def fill(m: re.Match) -> str:
        if m[1] not in params:
            raise KeyError(f'"{key}" needs {{{m[1]}}}')
        return str(params[m[1]])

    return _BLANK.sub(fill, entry)


def names(key: str, language: str | None = None) -> tuple[str, ...]:
    """A list of words, in order: days of the week, shape names."""
    entry = _entry(key, language or _language.get())
    if not isinstance(entry, list):
        raise KeyError(f'"{key}" is not a list')
    return tuple(entry)
