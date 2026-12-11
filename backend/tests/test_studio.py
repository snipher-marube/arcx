"""The content studio writes checked stories and lines into a folder a hub will accept."""

import json

import pytest

from config import Settings
from services import ollama_client
from services.background_writer import story_skills
from services.packs import check_content
from services.skill_map import SKILLS_DIR, load_skill_map
from tools import studio

LINES = {
    "first-try": ["You kept at it and got it!", "You kept at it and got it!", "Good effort!"],
    "after-trying": ["You kept trying and got there!", "Your hard work paid off!"],
    "not-yet": ["Let's look at it again together.", "Have another look with me."],
}


@pytest.fixture
def model(monkeypatch):
    """A stand-in for Ollama: a good story for every sum; LINES in turn, a repeat included."""

    async def story(problem, grade):
        a, b = problem.operands
        if problem.kind == "add":
            return f"Amina has {a} mangoes. She gets {b} more. How many mangoes does she have now?"
        return f"Amina has {a} mangoes. She eats {b} of them. How many mangoes are left?"

    queues = {s: list(lines) for s, lines in LINES.items()}

    async def line(situation, avoid):
        return queues[situation].pop(0) if queues[situation] else None

    monkeypatch.setattr(studio, "write_word_problem", story)
    monkeypatch.setattr(studio, "write_feedback_line", line)


def test_write_tops_up_a_folder_a_hub_accepts(tmp_path, model):
    assert studio.main(["write", str(tmp_path), "--stories", "2", "--lines", "2"]) == 0
    stories = json.loads((tmp_path / "stories" / "studio.json").read_text())
    skills = story_skills(load_skill_map(SKILLS_DIR))
    for skill in skills:
        assert sum(s["skill_id"] == skill.id for s in stories) == 2
    lines = json.loads((tmp_path / "feedback" / "lines.json").read_text())
    assert lines["first-try"] == ["You kept at it and got it!", "Good effort!"]  # no repeat
    check_content(tmp_path)

    before = len(stories)  # a second run only adds what's missing
    assert studio.main(["write", str(tmp_path), "--stories", "2", "--lines", "2"]) == 0
    assert len(json.loads((tmp_path / "stories" / "studio.json").read_text())) == before


def test_check_refuses_what_a_hub_would(tmp_path, capsys):
    (tmp_path / "feedback").mkdir()
    (tmp_path / "feedback" / "lines.json").write_text('{"first-try": ["You are so clever!"]}')
    assert studio.main(["check", str(tmp_path)]) == 1
    assert "Not ready for a pack" in capsys.readouterr().out


def test_without_ollama_the_studio_says_so(tmp_path, monkeypatch, capsys):
    async def down(*a):
        raise ollama_client.TutorUnavailableError("not running")

    monkeypatch.setattr(studio, "write_word_problem", down)
    assert studio.main(["write", str(tmp_path)]) == 1
    assert "Start Ollama" in capsys.readouterr().out


def test_hubs_write_nothing_unless_asked(monkeypatch):
    for name in ("STORY_TARGET_PER_SKILL", "FEEDBACK_TARGET_PER_SITUATION"):
        monkeypatch.delenv(name, raising=False)
    hub = Settings(_env_file=None, ARCX_HOST="0.0.0.0")
    assert (hub.STORY_TARGET_PER_SKILL, hub.FEEDBACK_TARGET_PER_SITUATION) == (0, 0)
    asked = Settings(_env_file=None, ARCX_HOST="0.0.0.0", STORY_TARGET_PER_SKILL=5)
    assert (asked.STORY_TARGET_PER_SKILL, asked.FEEDBACK_TARGET_PER_SITUATION) == (5, 0)
    laptop = Settings(_env_file=None)
    assert (laptop.STORY_TARGET_PER_SKILL, laptop.FEEDBACK_TARGET_PER_SITUATION) == (20, 30)
