"""Tests for the misconception wording files and their loader."""

import pytest

from services.answer_checker import MISCONCEPTIONS, possible_mistakes
from services.misconceptions import TARGET, MisconceptionError, load_wording
from services.problems import has_generator
from services.skill_map import load_skill_map

ENTRY = "  feedback: Try again.\n  teacher_note: A note.\n  class_activity: An activity.\n"


def _load(tmp_path, files: dict[str, str], ids=("a",)):
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    return load_wording(ids, tmp_path)


def _problems(tmp_path, files, ids=("a",)) -> str:
    with pytest.raises(MisconceptionError) as e:
        _load(tmp_path, files, ids)
    return "\n".join(e.value.problems)


def test_the_real_files_cover_every_rule():
    wording = load_wording(MISCONCEPTIONS)
    assert wording.keys() == MISCONCEPTIONS.keys()
    assert all(m.class_activity for m in MISCONCEPTIONS.values())


def test_reads_an_entry(tmp_path):
    w = _load(tmp_path, {"x.yaml": "a:\n" + ENTRY})["a"]
    assert w.feedback == "Try again." and w.class_activity == "An activity."


def test_a_rule_without_an_entry_is_reported(tmp_path):
    assert "b: has a rule" in _problems(tmp_path, {"x.yaml": "a:\n" + ENTRY}, ids=("a", "b"))


def test_an_entry_without_a_rule_is_reported(tmp_path):
    files = {"x.yaml": f"a:\n{ENTRY}b:\n{ENTRY}"}
    assert "b: has an entry but no rule" in _problems(tmp_path, files)


def test_an_id_in_two_files_is_reported(tmp_path):
    files = {"x.yaml": "a:\n" + ENTRY, "y.yaml": "a:\n" + ENTRY}
    assert "y.yaml: a: this id is in another file too" in _problems(tmp_path, files)


@pytest.mark.parametrize(
    "entry",
    [
        "  feedback: Try again.\n  teacher_note: A note.\n",  # missing a field
        ENTRY + "  hint: nudge\n",  # an unknown field
        ENTRY.replace("An activity.", '""'),  # empty
    ],
)
def test_a_bad_entry_is_reported(tmp_path, entry):
    assert "x.yaml: a:" in _problems(tmp_path, {"x.yaml": "a:\n" + entry})


def test_broken_yaml_is_reported(tmp_path):
    assert "not valid YAML" in _problems(tmp_path, {"x.yaml": "a: [\n"})


@pytest.mark.parametrize(
    "skill", [s for s in load_skill_map() if has_generator(s.id)], ids=lambda s: s.id
)
def test_every_skill_recognises_enough_mistakes(skill):
    found = [m.id for m in possible_mistakes(skill)]
    assert len(found) >= TARGET, f"{skill.id} recognises only {found}"
