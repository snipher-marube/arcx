"""Tests for the hint ladder.

The most important rule: hints help the child think, they never give the answer away.
"""

import random
import re

import pytest

from services.answer_checker import check_answer
from services.hints import STEPS, hint_ladder, strategy
from services.problems import DAYS, Problem, answer_text, generate_problem
from services.skill_map import load_skill_map

SKILL_MAP = load_skill_map()
VISUAL_TYPES = {
    "objects",
    "ten-frame",
    "number-line",
    "base-ten",
    "coins",
    "jumps",
    "clock",
    "week",
    "shape",
    "cut-shape",
    "lines",
    "pattern",
}


def _numbers_in(text: str) -> set[int]:
    return {int(n) for n in re.findall(r"\d+", text)}


def _ladders(skill, runs=300):
    rng = random.Random(11)
    for _ in range(runs):
        problem = generate_problem(skill, rng)
        yield problem, hint_ladder(problem, skill, rng)


@pytest.mark.parametrize("skill", list(SKILL_MAP), ids=lambda s: s.id)
def test_ladder_has_three_steps_in_order(skill):
    for _, ladder in _ladders(skill, runs=50):
        assert [h.step for h in ladder] == list(STEPS)
        assert all(h.text.strip() for h in ladder)


@pytest.mark.parametrize("skill", list(SKILL_MAP), ids=lambda s: s.id)
def test_nudge_and_picture_never_say_the_answer(skill):
    for problem, ladder in _ladders(skill):
        already_shown = _numbers_in(problem.question) | set(problem.operands)
        if problem.kind == "read-clock":  # where the long hand points is on screen too
            already_shown.add(problem.operands[1] // 5 or 12)
        if problem.answer in already_shown:
            continue  # e.g. "5 + ? = 10": the 5 is in the question anyway
        for hint in ladder[:2]:
            assert problem.answer not in _numbers_in(hint.text), (problem, hint.text)


@pytest.mark.parametrize("skill", list(SKILL_MAP), ids=lambda s: s.id)
def test_picture_has_a_known_visual(skill):
    for _, ladder in _ladders(skill, runs=50):
        visual = ladder[1].visual
        assert visual is not None and visual.type in VISUAL_TYPES
        numbers = [n for v in visual.params.values() for n in (v if isinstance(v, list) else [v])]
        assert all(isinstance(n, int) and n >= 0 for n in numbers)


@pytest.mark.parametrize("skill", list(SKILL_MAP), ids=lambda s: s.id)
def test_worked_example_is_a_different_problem_of_the_same_kind(skill):
    for problem, ladder in _ladders(skill):
        example = ladder[2].example
        assert example is not None
        assert example.problem.skill_id == problem.skill_id
        assert example.problem.kind == problem.kind
        assert answer_text(example.problem) != answer_text(problem), "would give it away"
        assert answer_text(example.problem) in example.steps[-1], "should finish solved"


def test_worked_example_uses_the_same_strategy():
    """A child stuck on a make-10 sum should see a make-10 example, not counting on."""
    skill = SKILL_MAP.get("add-within-20")
    problem = Problem(skill.id, "add", "8 + 5 = ?", (8, 5), 13)
    example = hint_ladder(problem, skill, random.Random(1))[2].example
    assert "make 10" in example.steps[0]


def test_start_skips_earlier_steps():
    skill = SKILL_MAP.get("add-within-10")
    problem = generate_problem(skill, random.Random(1))
    assert [h.step for h in hint_ladder(problem, skill, start="picture")] == [
        "picture",
        "worked-example",
    ]
    assert [h.step for h in hint_ladder(problem, skill, start="worked-example")] == [
        "worked-example"
    ]


def test_answer_checker_suggestion_sets_the_start():
    skill = SKILL_MAP.get("add-within-100-with-regrouping")
    problem = Problem(skill.id, "add", "27 + 15 = ?", (27, 15), 42)
    mistake = check_answer(problem, 32).misconception  # forgot to regroup
    ladder = hint_ladder(problem, skill, random.Random(1), start=mistake.hint)
    assert ladder[0].step == "picture"
    assert ladder[0].visual.type == "base-ten"


def test_same_seed_gives_same_ladder():
    skill = SKILL_MAP.get("make-10")
    problem = generate_problem(skill, random.Random(1))
    assert hint_ladder(problem, skill, random.Random(9)) == hint_ladder(
        problem, skill, random.Random(9)
    )


@pytest.mark.parametrize(
    ("problem", "nudge"),
    [
        (Problem("add-within-10", "add", "", (6, 3), 9), "Start at 6. Count on 3 more."),
        (Problem("add-within-10", "add", "", (2, 7), 9), "Start at 7. Count on 2 more."),
        (Problem("make-10", "missing-addend", "", (4, 10), 6), "Start at 4. Count up to 10."),
        (Problem("count-to-100", "number-after", "", (39,), 40), "Say 39, then count up"),
        (Problem("subtract-within-10", "subtract", "", (7, 3), 4), "Start at 7. Count back 3."),
        (
            Problem("subtract-within-20", "subtract", "", (13, 5), 8),
            "Go back to 10 first. How many do you take from 13",
        ),
        (
            Problem("subtract-tens", "subtract", "", (70, 30), 40),
            "Think in tens: 7 tens take away 3 tens.",
        ),
        (
            Problem("subtract-within-100-with-regrouping", "subtract", "", (52, 17), 35),
            "Are there enough ones",
        ),
    ],
)
def test_nudges_use_the_problems_own_numbers(problem, nudge):
    skill = SKILL_MAP.get(problem.skill_id)
    assert hint_ladder(problem, skill, random.Random(1))[0].text.startswith(nudge)


def test_subtraction_worked_example_for_regrouping():
    problem = Problem(
        "subtract-within-100-with-regrouping", "subtract", "52 − 17 = ?", (52, 17), 35
    )
    skill = SKILL_MAP.get(problem.skill_id)
    example = hint_ladder(problem, skill, random.Random(3))[-1].example
    a, b = example.problem.operands
    assert a % 10 < b % 10  # the example needs a ten broken too
    assert example.problem.answer != 35
    assert "Break 1 ten into 10 ones" in example.steps[1]
    assert example.steps[-1] == f"So {a} − {b} = {a - b}."


def test_take_away_pictures():
    def visual(skill_id, a, b):
        problem = Problem(skill_id, "subtract", "", (a, b), a - b)
        return hint_ladder(problem, SKILL_MAP.get(skill_id), random.Random(1))[1].visual

    assert visual("subtract-within-10", 7, 3).params == {"count": 7, "take": 3}
    assert visual("subtract-within-20", 13, 5).params == {"filled": 13, "size": 10, "take": 5}
    assert visual("subtract-within-100-with-regrouping", 52, 17).params == {
        "tens": 5,
        "ones": 2,
        "take_tens": 1,
        "take_ones": 7,
    }


def test_coin_hints_count_on_from_the_biggest_coin():
    problem = Problem("count-coins", "count-money", "?", (1, 10, 5, 1), 17)
    skill = SKILL_MAP.get(problem.skill_id)
    nudge, picture, _ = hint_ladder(problem, skill, random.Random(1))
    assert "KSh 10" in nudge.text
    assert picture.visual.type == "coins"
    assert picture.visual.params == {"coins": [10, 5, 1, 1]}

    example = Problem("count-coins", "count-money", "?", (5, 10, 1), 16)
    from services.hints import _steps

    assert _steps(example) == (
        "Start with the biggest coin: KSh 10.",
        "Count on KSh 5: that makes KSh 15.",
        "Count on KSh 1: that makes KSh 16.",
        "So there are 16 shillings altogether.",
    )


def test_money_hints_say_note_and_count_on_same_coins_together():
    problem = Problem("count-money-to-100", "count-money", "?", (1, 20, 50, 1, 20), 92)
    skill = SKILL_MAP.get(problem.skill_id)
    nudge = hint_ladder(problem, skill, random.Random(1))[0]
    assert nudge.text.startswith("Start with the biggest note, KSh 50.")

    from services.hints import _steps

    assert _steps(problem) == (
        "Start with the biggest note: KSh 50.",
        "Count on 2 KSh 20 coins: 70, 90.",
        "Count on 2 KSh 1 coins: 91, 92.",
        "So there are 92 shillings altogether.",
    )


def test_change_hints_count_up_from_the_price():
    from services.hints import _steps

    problem = Problem("give-change", "change", "?", (37, 100), 63)
    skill = SKILL_MAP.get(problem.skill_id)
    nudge, picture, _ = hint_ladder(problem, skill, random.Random(1))
    assert nudge.text == "Start at KSh 37. Count up to KSh 100. How much did you count up?"
    assert picture.visual.params == {"stops": [37, 40, 100]}
    assert _steps(problem) == (
        "Start at KSh 37.",
        "Count up 3 to KSh 40.",
        "Count up 60 to KSh 100.",
        "3 + 60 = 63.",
        "So the change is KSh 63.",
    )
    example = hint_ladder(problem, skill, random.Random(1))[-1].example
    assert len(example.steps) == 5, "a two-jump problem gets a two-jump example"
    # From KSh 15 to KSh 20 is one jump: the next ten is the money paid.
    one_jump = Problem("give-change", "change", "?", (15, 20), 5)
    assert _steps(one_jump) == (
        "Start at KSh 15.",
        "Count up 5 to KSh 20.",
        "So the change is KSh 5.",
    )


def test_clock_hints_point_to_the_short_hand():
    from services.hints import _steps

    problem = Problem("tell-time-hour-half", "read-clock", "?", (4, 30), 4)
    skill = SKILL_MAP.get(problem.skill_id)
    nudge, picture, worked = hint_ladder(problem, skill, random.Random(1))
    assert "half past" in nudge.text
    assert picture.visual.params == {"hour": 4, "minute": 30, "highlight_hour": 1}
    assert worked.example.problem.operands[1] == 30, "half past gets a half past example"
    assert _steps(problem)[-1] == "So it's half past 4."


def test_quarter_to_names_the_hour_the_short_hand_is_nearly_at():
    from services.hints import _steps

    problem = Problem("tell-time-quarters", "read-clock", "?", (12, 45), 1)
    skill = SKILL_MAP.get(problem.skill_id)
    nudge, _, worked = hint_ladder(problem, skill, random.Random(1))
    assert "quarter to" in nudge.text and "nearly at" in nudge.text
    assert worked.example.problem.operands[1] == 45
    assert _steps(problem) == (
        "The long hand points to 9, so it's quarter to.",
        "The short hand is nearly at 1.",
        "So it's quarter to 1.",
    )


def test_duration_hints_jump_to_12_first():
    from services.hints import _steps

    problem = Problem("time-durations", "duration-hours", "?", (8, 1), 5)
    skill = SKILL_MAP.get(problem.skill_id)
    nudge, picture, worked = hint_ladder(problem, skill, random.Random(1))
    assert nudge.text == "Start at 8 o'clock. Count on one hour at a time to 1 o'clock."
    assert picture.visual.params == {"stops": [8, 12, 1], "oclock": 1}
    start, end = worked.example.problem.operands
    assert end < start, "an example that goes past 12 too"
    assert _steps(problem) == (
        "Start at 8 o'clock.",
        "Count on 4 hours to 12 o'clock.",
        "Count on 1 hour to 1 o'clock.",
        "4 + 1 = 5.",
        "So it's 5 hours.",
    )
    one_hour = Problem("time-durations", "duration-hours", "?", (11, 12), 1)
    assert _steps(one_hour) == (
        "Start at 11 o'clock.",
        "Count on 1 hour to 12 o'clock.",
        "So it's 1 hour.",
    )


def test_day_hints_never_name_the_answer_before_the_worked_example():
    rng = random.Random(5)
    skill = SKILL_MAP.get("days-of-week")
    for _ in range(100):
        problem = generate_problem(skill, rng)
        nudge, picture, _ = hint_ladder(problem, skill, rng)
        for hint in (nudge, picture):
            assert answer_text(problem) not in hint.text, (problem, hint.text)
        assert picture.visual.params["blank"] == DAYS.index(answer_text(problem))
        example = hint_ladder(problem, skill, rng)[2].example
        assert answer_text(problem) not in " ".join((example.problem.question, *example.steps))


def test_shape_hints_never_name_the_shape_before_the_worked_example():
    rng = random.Random(8)
    skill = SKILL_MAP.get("name-shapes")
    for _ in range(100):
        problem = generate_problem(skill, rng)
        nudge, picture, example = hint_ladder(problem, skill, rng)
        for text in (nudge.text, picture.text, " ".join(example.example.steps)):
            assert answer_text(problem) not in text, (problem, text)
        assert picture.visual.params == {
            "shape": problem.operands[0],
            "turn": problem.operands[1],
            "corners": 1,
        }


@pytest.mark.parametrize("skill_id", ["count-sides-corners", "describe-shapes"])
def test_new_shape_hints_never_give_the_answer_before_the_worked_example(skill_id):
    rng = random.Random(9)
    skill = SKILL_MAP.get(skill_id)
    for _ in range(100):
        problem = generate_problem(skill, rng)
        nudge, picture, example = hint_ladder(problem, skill, rng)
        assert picture.visual.type == "shape" and picture.visual.params["corners"] == 1
        texts = [nudge.text, picture.text]
        if problem.choices:  # a word answer must not appear in the example either
            texts += [example.example.problem.question, *example.example.steps]
        for text in texts:
            assert answer_text(problem) not in text, (problem, text)
        assert answer_text(example.example.problem) != answer_text(problem)


def test_fraction_hints_share_the_things_and_teach_half_then_half_again():
    rng = random.Random(10)
    skill = SKILL_MAP.get("halves-and-quarters")
    for _ in range(100):
        problem = generate_problem(skill, rng)
        total, parts = problem.operands
        nudge, picture, example = hint_ladder(problem, skill, rng)
        assert picture.visual.params == {"total": total, "parts": parts}
        for text in (nudge.text, picture.text):
            # The whole and "N equal groups" are in the question; the answer must not be.
            rest = text.replace(str(total), "").replace(f"{parts} equal", "")
            assert not re.search(rf"\b{problem.answer}\b", rest), text
        worked = example.example.problem
        assert worked.operands[1] == parts, "the example uses the same method"
        if parts == 4:
            assert example.example.steps[0].startswith("Half of")


def test_equal_parts_hints_number_the_parts_and_never_name_the_answer_early():
    rng = random.Random(11)
    skill = SKILL_MAP.get("equal-parts")
    for _ in range(100):
        problem = generate_problem(skill, rng)
        shape, parts, equal = problem.operands
        nudge, picture, example = hint_ladder(problem, skill, rng)
        assert picture.visual.params == {
            "shape": shape,
            "parts": parts,
            "equal": equal,
            "numbers": 1,
        }
        for text in (nudge.text, picture.text, *example.example.steps):
            assert answer_text(problem) not in text, (problem, text)


@pytest.mark.parametrize("skill_id", ["lines", "number-patterns", "number-patterns-up-and-down"])
def test_line_and_pattern_hints_never_give_the_answer_before_the_worked_example(skill_id):
    rng = random.Random(12)
    skill = SKILL_MAP.get(skill_id)
    for _ in range(100):
        problem = generate_problem(skill, rng)
        nudge, picture, example = hint_ladder(problem, skill, rng)
        for text in (nudge.text, picture.text):
            assert not re.search(rf"(?<![\d−+]){problem.answer}(?!\d)", text), (problem, text)
        if problem.kind == "pattern":
            assert problem.answer not in picture.visual.params["terms"]
            assert strategy(example.example.problem) == strategy(problem), "same direction"


def test_line_steps_say_one_line_not_one_lines():
    skill = SKILL_MAP.get("lines")
    one_curved = Problem(
        "lines", "count-lines", "How many curved lines are there?", (0b0010, 4, 1), 1
    )
    steps = " ".join(hint_ladder(one_curved, skill, random.Random(1))[2].example.steps)
    assert "1 lines" not in steps and " 1 are" not in steps
    example = hint_ladder(one_curved, skill, random.Random(1))[2].example
    if example.problem.answer == 1:
        assert "There is 1" in example.steps[-1]
