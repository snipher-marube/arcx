"""The words a child reads, from backend/locales: the helper, and every key the code uses."""

import json
import re
from pathlib import Path

import pytest

from services import messages
from services.messages import msg, names

BACKEND = Path(__file__).resolve().parent.parent


@pytest.fixture
def catalogues(tmp_path, monkeypatch):
    """English and a second language, written to a temporary locales folder."""

    def write(language, entries):
        (tmp_path / f"{language}.json").write_text(json.dumps(entries), encoding="utf-8")

    monkeypatch.setattr(messages, "LOCALES_DIR", tmp_path)
    messages._catalogue.cache_clear()
    yield write
    messages._catalogue.cache_clear()


def test_a_key_is_looked_up_and_its_blanks_filled():
    assert msg("problem.number-after", n=15) == "What number comes after 15?"
    assert names("days")[0] == "Monday"


def test_one_or_other_by_count(catalogues):
    catalogues("en", {"sweets": {"one": "{count} sweet", "other": "{count} sweets"}})
    assert msg("sweets", count=1) == "1 sweet"
    assert msg("sweets", count=3) == "3 sweets"


def test_a_missing_language_or_key_falls_back_to_english(catalogues):
    catalogues("en", {"hello": "Hello", "bye": "Goodbye"})
    catalogues("sw", {"hello": "Habari"})
    assert msg("hello", "sw") == "Habari"
    assert msg("bye", "sw") == "Goodbye"
    assert msg("hello", "xx") == "Hello"


def test_typos_are_errors_not_blank_words():
    with pytest.raises(KeyError, match="problem.numbr-after"):
        msg("problem.numbr-after", n=1)
    with pytest.raises(KeyError, match="needs {n}"):
        msg("problem.number-after")
    with pytest.raises(KeyError, match="group"):
        msg("problem.shop")


# --- Every key the code uses is in en.json ---------------------------------------------


def _keys(node, prefix=""):
    if isinstance(node, dict) and "other" not in node:
        for k, v in node.items():
            yield from _keys(v, f"{prefix}{k}.")
        yield prefix.rstrip(".")  # a group, for f"problem.shop.{item}"
    else:
        yield prefix.rstrip(".")


def test_every_key_the_code_uses_is_in_english():
    catalogue = json.loads((BACKEND / "locales" / "en.json").read_text(encoding="utf-8"))
    keys = set(_keys(catalogue))
    # Any quoted "section.key", wherever it is (a ternary, a variable), and names("days").
    # f"problem.duration.{event}" checks the group problem.duration exists.
    sections = "|".join(re.escape(k) for k, v in catalogue.items() if isinstance(v, dict))
    used_key = re.compile(rf"""f?(["'])((?:{sections})\.[\w.-]+?)(?:\.\{{[^}}]*\}})?\1""")
    used_names = re.compile(r"""names\(\s*(["'])([\w-]+)\1""")
    files = [*(BACKEND / "services").rglob("*.py"), *(BACKEND / "routers").rglob("*.py")]
    used = {
        (path.name, m[2])
        for path in files
        if path.name != "messages.py"
        for pattern in (used_key, used_names)
        for m in pattern.finditer(path.read_text(encoding="utf-8"))
    }
    assert len(used) > 30  # the pattern still finds them
    assert sorted(f"{file}: {key}" for file, key in used if key not in keys) == []
