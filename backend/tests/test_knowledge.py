"""Knowledge estimate (PR-33): the BKT update, pausing a known skill that can't be mastered
today, reviewing shaky skills sooner, parameters from a pack, and simulated learners."""

import random
from datetime import date, timedelta

import pytest

from config import settings
from services import knowledge
from services.knowledge import CONFIDENT, KnowledgeError, Params, p_known
from services.mastery import FirstAnswer, skill_mastery
from services.review import review_plan
from tests.test_review import NAIROBI, _answers, _day, _learner, _next, _solve, clock  # noqa: F401

DEFAULTS = Params()


def test_right_answers_raise_the_estimate_and_wrong_ones_lower_it():
    right = [p_known(_answers(*[(True, _day(1, h)) for h in range(n)]), DEFAULTS) for n in range(4)]
    assert right == sorted(right) and right[0] == DEFAULTS.known
    assert right[2] < CONFIDENT <= right[3]  # three right first answers make it confident
    after_slip = _answers((True, _day(1, 1)), (True, _day(1, 2)), (False, _day(1, 3)))
    assert p_known(after_slip, DEFAULTS) < right[2]


def test_only_the_day_is_missing_when_enough_answers_are_right_but_all_today():
    today = date(2026, 11, 2)
    all_today = _answers(*[(True, _day(2, h)) for h in range(3)])
    assert knowledge.only_the_day_is_missing(all_today, NAIROBI, today)
    with_yesterday = _answers((True, _day(1)), (True, _day(2, 1)), (True, _day(2, 2)))
    assert not knowledge.only_the_day_is_missing(with_yesterday, NAIROBI, today)
    short = _answers((False, _day(1)), (True, _day(2, 1)), (False, _day(2, 2)), (True, _day(2, 3)))
    assert not knowledge.only_the_day_is_missing(short, NAIROBI, today)  # needs more right


def test_the_estimate_fades_so_a_long_review_gap_comes_sooner():
    days = (1, 1, 2, 2, 5, 12, 26)
    solid = [FirstAnswer(True, _day(d, 8 + n)) for n, d in enumerate(days)]
    plan = review_plan("count-to-20", solid, NAIROBI)
    assert plan.due_on == date(2026, 12, 26)  # 30 days, by the schedule
    estimate = p_known(solid, DEFAULTS)
    assert p_known(solid, DEFAULTS, on=date(2026, 12, 26)) < knowledge.REVIEW_SOON < estimate
    (sooner,) = knowledge.sooner([plan], {"count-to-20": solid}, {}, lambda s: DEFAULTS)
    assert date(2026, 11, 27) < sooner.due_on < plan.due_on
    assert p_known(solid, DEFAULTS, on=sooner.due_on) < knowledge.REVIEW_SOON
    # placed by the check and nothing since: the schedule's next day comes first
    placed = review_plan("count-to-20", [], NAIROBI, _day(1))
    assert knowledge.sooner([placed], {}, {"count-to-20": _day(1)}, lambda s: DEFAULTS) == [placed]


# --- In lessons (API) ------------------------------------------------------------------


def test_off_a_known_skill_keeps_coming_on_day_one(db, clock):  # noqa: F811
    lid = _learner()
    for _ in range(4):
        _solve(db, lid, "count-to-20")
    assert _next(lid)["skill_id"] == "count-to-20"


def test_on_a_known_skill_waits_for_tomorrow_then_is_mastered(db, clock, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "ARCX_KNOWLEDGE", True)
    lid = _learner()
    for _ in range(3):
        assert _next(lid)["skill_id"] == "count-to-20"
        _solve(db, lid, "count-to-20")
    done = _next(lid)
    assert done["skill_id"] is None
    assert done["reason"] == "Great work today! Come back tomorrow to finish learning it."
    clock["now"] = _day(2)
    assert _next(lid)["skill_id"] == "count-to-20"
    _solve(db, lid, "count-to-20")  # 4 right of the last 5, on 2 days
    assert _next(lid)["skill_id"] != "count-to-20"


# --- Parameters ------------------------------------------------------------------------


def test_parameters_come_from_the_pack_file_over_the_defaults(tmp_path):
    (tmp_path / "params.yaml").write_text(
        "default: {slip: 0.05}\nskills:\n  count-to-20: {guess: 0.4}\n"
    )
    found = knowledge.load_params(tmp_path)
    assert found[""] == Params(slip=0.05)
    (tmp_path / "params.yaml").write_text("default: {forget: 0}")
    knowledge.load_params.cache_clear()
    assert knowledge.load_params(tmp_path)[""].forget == 0
    assert found["count-to-20"] == Params(slip=0.05, guess=0.4)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("default: {slip: 1.5}", "between 0 and 1"),
        ("default: {speed: 0.5}", "only forget"),
        ("default: {slip: fast}", "between 0 and 1"),
        ("default: {slip: 0.5, guess: 0.6}", r"slip \+ guess"),
        ("other: {}", "only `default` and `skills`"),
    ],
)
def test_bad_parameters_are_refused(tmp_path, text, problem):
    (tmp_path / "params.yaml").write_text(text)
    with pytest.raises(KnowledgeError, match=problem):
        knowledge.load_params(tmp_path)


# --- Simulated learners ----------------------------------------------------------------

DAY_PROBLEMS = 10  # a lesson's problems on the skill, at most


def _simulate(right_chance: float, bkt: bool, seed: int, days: int = 30) -> tuple[int, int]:
    """One learner on one skill: (problems until mastered, review problems after, to day
    `days`). Each day: a review if due, else practice until mastered or, with BKT on,
    until the skill is paused."""
    rng = random.Random(seed)
    answers: list[FirstAnswer] = []
    to_mastery = reviews = 0
    for d in range(days):
        day = date(2026, 11, 1) + timedelta(days=d)
        stamp = f"{day.isoformat()}T08:{{:02d}}:00+00:00".format
        if to_mastery:
            plan = review_plan("s", answers, "UTC")
            if bkt:
                (plan,) = knowledge.sooner([plan], {"s": answers}, {}, lambda s: DEFAULTS)
            if plan.is_due(day):
                answers.append(FirstAnswer(rng.random() < right_chance, stamp(0)))
                reviews += 1
            continue
        for n in range(DAY_PROBLEMS):
            status = skill_mastery(answers, "UTC").status
            if bkt and knowledge.paused(
                {"s": answers}, {"s": status}, "UTC", day, lambda s: DEFAULTS
            ):
                break
            answers.append(FirstAnswer(rng.random() < right_chance, stamp(n)))
            if skill_mastery(answers, "UTC").status == "mastered":
                to_mastery = len(answers)
                break
    return to_mastery, reviews


def _average(right_chance: float, bkt: bool, part: int) -> float:
    runs = [_simulate(right_chance, bkt, seed)[part] for seed in range(200)]
    return sum(runs) / len(runs)


def test_simulated_strong_learners_need_fewer_problems_to_mastery():
    off, on = _average(0.95, False, 0), _average(0.95, True, 0)
    assert on < off * 0.6, (off, on)  # about 11 problems to 4


def test_simulated_weak_learners_get_more_review_and_strong_ones_no_more():
    weak_off, weak_on = _average(0.7, False, 1), _average(0.7, True, 1)
    strong_off, strong_on = _average(0.95, False, 1), _average(0.95, True, 1)
    assert weak_on > weak_off + 0.3, (weak_off, weak_on)
    assert strong_on < strong_off + 0.3, (strong_off, strong_on)


def test_no_simulated_learner_is_kept_from_mastery():
    assert all(_simulate(0.6, True, seed)[0] for seed in range(200))
