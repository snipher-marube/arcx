"""Tests for the placement check: the adaptive engine, its storage and its API."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from main import app
from services.db import Database
from services.placement import (
    MAX_PROBLEMS,
    MAX_WRONG,
    PlacementAnswer,
    placement_state,
)
from services.placement_store import PlacementStore
from services.problem_store import ProblemStore
from services.skill_map import load_skill_map

client = TestClient(app)
SKILL_MAP = load_skill_map()
ALL = {s.id for s in SKILL_MAP}


def _run(knows: set[str]):
    """Play a whole check as a learner who knows exactly the skills in `knows`."""
    answers: list[PlacementAnswer] = []
    state = placement_state(SKILL_MAP, answers)
    while not state.finished:
        answers.append(PlacementAnswer(state.next_skill_id, state.next_skill_id in knows))
        state = placement_state(SKILL_MAP, answers)
    return state, answers


# --- The engine -----------------------------------------------------------------


def _with_prerequisites(skill_id: str) -> set[str]:
    out, todo = set(), [skill_id]
    while todo:
        sid = todo.pop()
        if sid not in out:
            out.add(sid)
            todo.extend(SKILL_MAP.get(sid).requires)
    return out


def test_starts_in_the_middle_not_at_either_end():
    order = [s.id for s in SKILL_MAP]
    first = placement_state(SKILL_MAP, []).next_skill_id
    assert first not in (order[0], order[-1])
    assert SKILL_MAP.get(first).grade == 1  # a gentle start


@pytest.mark.parametrize("top_skill", [s.id for s in SKILL_MAP])
def test_never_places_a_learner_too_high(top_skill):
    knows = _with_prerequisites(top_skill)
    state, answers = _run(knows)
    assert state.known <= knows
    assert len(answers) <= MAX_PROBLEMS
    if state.stop_reason == "all-decided":
        assert state.known == knows


def test_a_learner_who_knows_everything_is_placed_high():
    state, answers = _run(ALL)
    assert len(answers) <= MAX_PROBLEMS
    grade_1 = {s.id for s in SKILL_MAP if s.grade == 1}
    assert len(state.known & grade_1) >= len(grade_1) - 2
    grade_2 = {s.id for s in SKILL_MAP if s.grade == 2}
    # shortcut: 10 questions settle less as skills that nothing builds on are added
    # (lines, patterns, ...); below 40%, check placement per strand instead.
    assert len(state.known & grade_2) * 5 >= len(grade_2) * 2, "at least 40% of Grade 2"
    # The check is short: the rest is left undecided for the quick check in lessons,
    # never marked as not known.
    assert state.not_known == frozenset()


def test_a_beginner_stops_early_and_knows_nothing():
    state, answers = _run(set())
    assert state.known == frozenset()
    assert state.stop_reason == "struggling"
    assert len(answers) == MAX_WRONG  # every answer was wrong, so it stops quickly


def test_a_grade_1_learner_is_placed_at_grade_2():
    grade_1 = {s.id for s in SKILL_MAP if s.grade == 1}
    state, _ = _run(grade_1)
    # Most of Grade 1: skills nothing else builds on (coins, shapes, days) may be
    # left for the quick check.
    assert state.known <= grade_1 and len(state.known) * 3 >= len(grade_1) * 2
    assert not state.known & {s.id for s in SKILL_MAP if s.grade == 2}
    # A Grade 1 skill it didn't reach is left undecided, for the quick check in lessons.
    assert not (grade_1 - state.known) & state.not_known


def test_two_right_answers_mark_the_skill_and_its_prerequisites_known():
    first = placement_state(SKILL_MAP, []).next_skill_id
    one_right = placement_state(SKILL_MAP, [PlacementAnswer(first, True)])
    assert one_right.next_skill_id == first  # asks the same skill again
    assert one_right.known == frozenset()

    two_right = placement_state(SKILL_MAP, [PlacementAnswer(first, True)] * 2)
    assert first in two_right.known
    for req in SKILL_MAP.get(first).requires:
        assert req in two_right.known


def test_one_wrong_answer_marks_the_skill_and_what_builds_on_it_not_known():
    first = placement_state(SKILL_MAP, []).next_skill_id
    state = placement_state(SKILL_MAP, [PlacementAnswer(first, False)])
    assert first in state.not_known
    for skill in SKILL_MAP:
        if first in skill.requires:
            assert skill.id in state.not_known
    assert state.next_skill_id != first


def test_never_asks_more_than_the_maximum():
    # Right once, then wrong, on every skill: the slowest way through.
    answers: list[PlacementAnswer] = []
    state = placement_state(SKILL_MAP, answers)
    while not state.finished:
        repeat = answers and answers[-1].skill_id == state.next_skill_id
        answers.append(PlacementAnswer(state.next_skill_id, not repeat))
        state = placement_state(SKILL_MAP, answers)
    assert len(answers) <= MAX_PROBLEMS


def test_skips_skills_it_cannot_ask_about():
    no_problems = "add-within-20"
    state = placement_state(SKILL_MAP, [], can_ask=lambda sid: sid != no_problems)
    assert state.next_skill_id != no_problems


def test_rejects_an_answer_for_the_wrong_skill():
    first = placement_state(SKILL_MAP, []).next_skill_id
    other = next(s.id for s in SKILL_MAP if s.id != first)
    with pytest.raises(ValueError, match="asked about"):
        placement_state(SKILL_MAP, [PlacementAnswer(other, True)])


# --- The API --------------------------------------------------------------------


def _learner(nickname="Simba"):
    return client.post("/api/learners", json={"nickname": nickname}).json()["id"]


def _answer_for(db, problem_id):
    return ProblemStore(db).get(problem_id).problem.answer


def _play(db, learner_id, knows: set[str]):
    """Take the check through the API, answering right only for skills in `knows`."""
    step = client.post(f"/api/learners/{learner_id}/placement")
    assert step.status_code == 201
    step = step.json()
    numbers = []
    while not step["finished"]:
        problem = step["problem"]
        numbers.append(step["problem_number"])
        right = _answer_for(db, problem["id"])
        answer = right if problem["skill_id"] in knows else right + 1
        res = client.post(
            f"/api/placement/{step['placement_id']}/answer",
            json={"problem_id": problem["id"], "answer": answer},
        )
        assert res.status_code == 200
        step = res.json()
    return step, numbers


def test_first_problem_never_includes_the_answer():
    step = client.post(f"/api/learners/{_learner()}/placement").json()
    assert step["finished"] is False and step["problem_number"] == 1
    assert "answer" not in step["problem"]


def test_full_check_places_the_learner_and_sets_the_next_skill(db):
    learner_id = _learner()
    grade_1 = {s.id for s in SKILL_MAP if s.grade == 1}
    step, numbers = _play(db, learner_id, grade_1)

    assert numbers == list(range(1, len(numbers) + 1))
    result = step["result"]
    assert set(result["known_skills"]) <= grade_1
    assert client.get(f"/api/learners/{learner_id}/placement").json() == result

    # Grade 1 skills the check didn't reach need only the quick check: two right answers.
    next_url = f"/api/learners/{learner_id}/next-skill"
    unreached = grade_1 - set(result["known_skills"])
    while (skill_id := client.get(next_url).json()["skill_id"]) in unreached:
        unreached.discard(skill_id)
        for _ in range(2):
            problem = client.post(
                "/api/lesson/problems", json={"skill_id": skill_id, "learner_id": learner_id}
            ).json()
            answer = {"answer": _answer_for(db, problem["id"])}
            client.post(f"/api/lesson/problems/{problem['id']}/answer", json=answer)
    assert not unreached
    assert client.get(next_url).json()["skill_id"] == "place-value-tens-ones"


def test_placement_problems_do_not_count_as_practice(db):
    learner_id = _learner()
    _play(db, learner_id, ALL)
    assert client.get(f"/api/learners/{learner_id}/progress").json() == []


def test_a_rerun_replaces_the_earlier_result(db):
    learner_id = _learner()
    _play(db, learner_id, ALL)
    _play(db, learner_id, set())
    result = client.get(f"/api/learners/{learner_id}/placement").json()
    assert result["known_skills"] == []
    assert result["stop_reason"] == "struggling"
    assert client.get(f"/api/learners/{learner_id}/next-skill").json()["skill_id"] == "count-to-20"


def test_must_answer_the_current_problem(db):
    step = client.post(f"/api/learners/{_learner()}/placement").json()
    url = f"/api/placement/{step['placement_id']}/answer"
    problem_id = step["problem"]["id"]

    assert client.post(url, json={"problem_id": "nope", "answer": 1}).status_code == 409
    assert client.post(url, json={"problem_id": problem_id, "answer": 1}).status_code == 200
    # The same problem can't be answered twice.
    assert client.post(url, json={"problem_id": problem_id, "answer": 1}).status_code == 409


def test_cannot_answer_a_finished_check(db):
    learner_id = _learner()
    step, _ = _play(db, learner_id, set())
    res = client.post(
        f"/api/placement/{step['placement_id']}/answer", json={"problem_id": "x", "answer": 1}
    )
    assert res.status_code == 409


def test_not_found_cases():
    assert client.post("/api/learners/999/placement").status_code == 404
    assert client.get("/api/learners/999/placement").status_code == 404
    assert client.get(f"/api/learners/{_learner()}/placement").status_code == 404  # none yet
    res = client.post("/api/placement/999/answer", json={"problem_id": "x", "answer": 1})
    assert res.status_code == 404


def test_reset_progress_removes_placement_checks(db):
    learner_id = _learner()
    _play(db, learner_id, ALL)
    assert client.delete(f"/api/learners/{learner_id}/progress").status_code == 204
    assert client.get(f"/api/learners/{learner_id}/placement").status_code == 404
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM placement_problems").fetchone()[0] == 0


def test_deleting_the_learner_removes_placement_checks(db):
    learner_id = _learner()
    _play(db, learner_id, ALL)
    assert client.delete(f"/api/learners/{learner_id}").status_code == 204
    with db.connect() as conn:
        for table in ("placements", "placement_problems", "problems", "attempts"):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_an_older_database_gets_the_new_column_and_keeps_its_checks(tmp_path):
    """Databases made by older versions lack later columns, and keep all their data."""
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(
            """CREATE TABLE learners (id INTEGER PRIMARY KEY, nickname TEXT NOT NULL UNIQUE,
                   avatar TEXT, created_at TEXT NOT NULL);
               CREATE TABLE placements (id INTEGER PRIMARY KEY, learner_id INTEGER NOT NULL,
                   started_at TEXT NOT NULL, finished_at TEXT, stop_reason TEXT,
                   known_skills TEXT);
               INSERT INTO learners VALUES (1, 'Simba', NULL, '2026-11-01T08:00:00+00:00');
               INSERT INTO placements VALUES (1, 1, '2026-11-01T08:00:00+00:00',
                   '2026-11-01T08:05:00+00:00', 'all-decided', '["count-to-20"]');
               CREATE TABLE problems (id TEXT PRIMARY KEY, learner_id INTEGER,
                   skill_id TEXT NOT NULL, kind TEXT NOT NULL, question TEXT NOT NULL,
                   operands TEXT NOT NULL, answer INTEGER NOT NULL, seed INTEGER NOT NULL,
                   solved INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
               INSERT INTO problems VALUES ('p1', 1, 'add-within-10', 'add', '3 + 4 = ?',
                   '[3, 4]', 7, 1, 1, '2026-11-01T08:10:00+00:00');"""
        )
    old_db = Database(path)
    old_db.init()
    placement = PlacementStore(old_db).latest_finished(1)
    assert placement.known_skills == ("count-to-20",)
    assert placement.undecided_skills == ()
    problem = ProblemStore(old_db).get("p1").problem  # schema 6 added problems.choices
    assert (problem.answer, problem.choices) == (7, ())
