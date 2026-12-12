"""Item difficulty (PR-34): every generator's problems are tagged, and practice steps
from easier to harder within a skill."""

import random

import pytest
from fastapi.testclient import TestClient

from main import app
from routers import lesson
from services.difficulty import Difficulty, difficulty, problem_at, target_level
from services.mastery import FirstAnswer
from services.problems import generate_problem, has_generator
from services.skill_map import load_skill_map

SKILLS = [s for s in load_skill_map() if has_generator(s.id)]
DRAWS = 60


def _tags(skill):
    rng = random.Random(skill.id)
    return [difficulty(generate_problem(skill, rng), skill) for _ in range(DRAWS)]


@pytest.mark.parametrize("skill", SKILLS, ids=lambda s: s.id)
def test_every_generator_is_tagged(skill):
    for tags in _tags(skill):
        assert isinstance(tags, Difficulty)
        assert tags.size in ("small", "medium", "large", None)
        assert tags.form in ("picture", "symbols", "words")
        assert tags.level in (1, 2, 3)


@pytest.mark.parametrize("skill", SKILLS, ids=lambda s: s.id)
def test_skills_about_amounts_have_levels_to_step_through(skill):
    tags = _tags(skill)
    if all(t.size is None for t in tags):
        return  # shapes, days, clocks: nothing to step
    assert len({t.level for t in tags}) >= 2, skill.id


@pytest.mark.parametrize(
    ("skill_id", "regrouping"),
    [
        ("add-within-10", False),
        ("add-within-20", True),
        ("add-within-100-no-regrouping", False),
        ("add-within-100-with-regrouping", True),
        ("subtract-within-10", False),
        ("subtract-within-20", True),
        ("subtract-within-100-no-regrouping", False),
        ("subtract-within-100-with-regrouping", True),
        ("make-10", False),
        ("add-tens", False),
    ],
)
def test_regrouping_is_tagged_as_each_skill_teaches_it(skill_id, regrouping):
    skill = next(s for s in SKILLS if s.id == skill_id)
    assert {t.regrouping for t in _tags(skill)} == {regrouping}


def test_form_says_what_the_child_reads():
    skills = {s.id: s for s in SKILLS}
    assert {t.form for t in _tags(skills["add-within-10"])} == {"symbols"}
    assert {t.form for t in _tags(skills["count-coins"])} == {"picture"}
    assert {t.form for t in _tags(skills["give-change"])} == {"words"}


def _answers(*correct):
    return [FirstAnswer(c, f"2027-01-0{i + 1}T08:00:00+00:00") for i, c in enumerate(correct)]


@pytest.mark.parametrize(
    ("answers", "level"),
    [
        ((), 1),
        ((True, False), 1),
        ((False, True), 2),
        ((False, True, True), 2),
        ((False, True, True, True), 3),
        ((True, True, True, True, False), 1),
    ],
)
def test_a_right_answer_steps_up_and_a_slip_goes_back_to_easy(answers, level):
    assert target_level(_answers(*answers)) == level


def test_problems_come_at_the_level_aimed_for():
    skill = next(s for s in SKILLS if s.id == "add-within-10")
    for level in (1, 2, 3):
        hits = sum(
            difficulty(problem_at(skill, level, random.Random(i)), skill).level == level
            for i in range(200)
        )
        assert hits >= 190, (level, hits)


def test_a_lesson_aims_at_the_level_the_learner_has_earned(monkeypatch):
    client = TestClient(app)
    asked = []
    real = lesson.problem_at
    monkeypatch.setattr(
        lesson, "problem_at", lambda skill, level: asked.append(level) or real(skill, level)
    )
    me = client.post("/api/learners", json={"nickname": "Amani"}).json()["public_id"]
    new = {"skill_id": "add-within-10", "learner_id": me}
    for _ in range(3):
        p = client.post("/api/lesson/problems", json=new).json()
        a, b = p["operands"]
        res = client.post(f"/api/lesson/problems/{p['id']}/answer", json={"answer": a + b})
        assert res.json()["correct"]
    client.post("/api/lesson/problems", json=new)
    assert asked == [1, 2, 2, 3]
