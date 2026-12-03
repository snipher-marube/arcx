"""Tests for the placement check: the adaptive engine, its storage and its API."""

import random
import sqlite3

import pytest
from fastapi.testclient import TestClient

from main import app
from services.db import Database
from services.placement import (
    CORE_SUBSTRANDS,
    MAX_PROBLEMS,
    MAX_WRONG,
    MAX_WRONG_IN_ALL,
    PlacementAnswer,
    placement_state,
)
from services.placement_store import PlacementStore
from services.problem_store import ProblemStore
from services.problems import answered_by_tapping
from services.skill_map import load_skill_map

client = TestClient(app)
SKILL_MAP = load_skill_map()
ALL = {s.id for s in SKILL_MAP}
GRADE = {g: {s.id for s in SKILL_MAP if s.grade == g} for g in (1, 2, 3)}
UP_TO = {g: {s.id for s in SKILL_MAP if s.grade <= g} for g in (1, 2, 3)}


def _tapped(skill_id: str) -> bool:
    return answered_by_tapping(SKILL_MAP.get(skill_id))


def _state(answers):
    return placement_state(SKILL_MAP, answers, needs_two=_tapped)


def _run(knows: set[str], slip_at: int | None = None):
    """Play a whole check as a learner who knows exactly the skills in `knows`,
    with one careless wrong answer at question `slip_at` (counted from 0)."""
    answers: list[PlacementAnswer] = []
    state = _state(answers)
    while not state.finished:
        right = state.next_skill_id in knows and len(answers) != slip_at
        answers.append(PlacementAnswer(state.next_skill_id, right))
        state = _state(answers)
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


def _learners():
    """Learners who know a skill and everything it needs, for every skill; plus
    random mixes of those (a learner can be ahead in one topic and behind in another)."""
    rng = random.Random(7)
    ids = sorted(ALL)
    yield from (_with_prerequisites(sid) for sid in ids)
    for _ in range(400):
        knows: set[str] = set()
        for sid in rng.sample(ids, rng.randint(0, len(ids))):
            knows |= _with_prerequisites(sid)
        yield knows


def test_starts_gently_with_grade_1_numbers():
    first = _state([]).next_skill_id
    assert SKILL_MAP.get(first).grade == 1
    assert SKILL_MAP.get(first).substrand in CORE_SUBSTRANDS
    assert first != next(iter(SKILL_MAP)).id, "not the very easiest: it starts in the middle"


def test_never_places_a_learner_too_high_and_never_marks_a_known_skill_wrong():
    for knows in _learners():
        state, answers = _run(knows)
        assert state.known <= knows, "nothing they don't know counts as mastered"
        assert not state.not_known & knows
        assert len(answers) <= MAX_PROBLEMS


def test_never_places_too_high_even_with_a_slip():
    for knows in [UP_TO[1], UP_TO[2], ALL]:
        for slip_at in range(MAX_PROBLEMS):
            state, answers = _run(knows, slip_at)
            assert state.known <= knows
            slipped = {answers[slip_at].skill_id} if slip_at < len(answers) else set()
            assert state.not_known & knows <= slipped, "a slip marks only that one skill"


@pytest.mark.parametrize("grade", [1, 2, 3])
def test_a_learner_is_placed_at_their_grade(grade):
    state, answers = _run(UP_TO[grade])
    assert len(answers) <= MAX_PROBLEMS
    assert len(state.known) * 4 >= len(UP_TO[grade]) * 3, "most of what they know is found"
    assert len(state.known & UP_TO[1]) >= len(UP_TO[1]) - 1
    assert state.stop_reason != "struggling"


def test_a_learner_who_knows_everything_reaches_grade_3_in_every_topic_asked():
    state, _ = _run(ALL)
    assert len(state.known & GRADE[3]) >= len(GRADE[3]) - 1
    assert state.not_known == frozenset()


def test_every_topic_gets_a_question():
    _, answers = _run(UP_TO[2])
    asked = {SKILL_MAP.get(a.skill_id).substrand for a in answers}
    assert asked >= {s.substrand for s in SKILL_MAP} - CORE_SUBSTRANDS


def test_a_beginner_stops_early_and_knows_nothing():
    state, answers = _run(set())
    assert state.known == frozenset()
    assert state.stop_reason == "struggling"
    assert len(answers) == MAX_WRONG  # every answer was wrong, so it stops quickly


def test_never_asks_a_harder_number_skill_after_a_wrong_answer():
    for knows in _learners():
        _, answers = _run(knows)
        ceiling = 9
        for a in answers:
            skill = SKILL_MAP.get(a.skill_id)
            if skill.substrand in CORE_SUBSTRANDS:
                assert skill.grade <= ceiling, answers
                if not a.correct:
                    ceiling = min(ceiling, skill.grade)


def test_wrong_answers_on_harder_skills_dont_stop_a_learner_who_got_some_right():
    state, answers = _run(UP_TO[1])
    assert state.stop_reason != "struggling"
    assert sum(not a.correct for a in answers) <= MAX_WRONG_IN_ALL


def test_one_right_typed_answer_marks_the_skill_and_its_prerequisites_known():
    first = _state([]).next_skill_id
    assert not _tapped(first)
    state = _state([PlacementAnswer(first, True)])
    assert {first, *SKILL_MAP.get(first).requires} <= state.known
    assert state.next_skill_id != first


def test_a_word_to_tap_needs_two_right_answers():
    tapped = [s.id for s in SKILL_MAP if _tapped(s.id)]
    assert tapped, "some skills are answered by tapping a word"
    for sid in tapped:
        state = placement_state(
            SKILL_MAP, [], can_ask=lambda x, sid=sid: x == sid, needs_two=_tapped
        )
        assert state.next_skill_id is None, "topic questions come after a number skill is known"
    for knows in [UP_TO[1], ALL]:
        _, answers = _run(knows)
        for i, a in enumerate(answers):
            if (
                _tapped(a.skill_id)
                and a.correct
                and (i == 0 or answers[i - 1].skill_id != a.skill_id)
            ):
                assert answers[i + 1].skill_id == a.skill_id, "asked again"


def test_one_wrong_answer_marks_only_that_skill_and_skips_what_builds_on_it():
    first = _state([]).next_skill_id
    state = _state([PlacementAnswer(first, False)])
    assert state.not_known == {first}
    above = {s.id for s in SKILL_MAP if first in _with_prerequisites(s.id)} - {first}
    answers = [PlacementAnswer(first, False)]
    while not state.finished:
        assert state.next_skill_id not in above
        answers.append(PlacementAnswer(state.next_skill_id, True))
        state = _state(answers)
    assert not state.known & above, "left undecided, for the quick check in lessons"


def test_never_asks_more_than_the_maximum():
    # Right once, then wrong, on every skill: the slowest way through.
    answers: list[PlacementAnswer] = []
    state = _state(answers)
    while not state.finished:
        repeat = answers and answers[-1].skill_id == state.next_skill_id
        answers.append(PlacementAnswer(state.next_skill_id, not repeat))
        state = _state(answers)
    assert len(answers) <= MAX_PROBLEMS


def test_skips_skills_it_cannot_ask_about():
    no_problems = "add-within-20"
    state = placement_state(SKILL_MAP, [], can_ask=lambda sid: sid != no_problems)
    assert state.next_skill_id != no_problems


def test_rejects_an_answer_for_the_wrong_skill():
    first = _state([]).next_skill_id
    other = next(s.id for s in SKILL_MAP if s.id != first)
    with pytest.raises(ValueError, match="asked about"):
        _state([PlacementAnswer(other, True)])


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
