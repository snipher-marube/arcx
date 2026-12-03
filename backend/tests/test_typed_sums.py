"""Sums typed in "Ask a question" are explained in code, and always right."""

import re

import pytest

from services.typed_sums import explain_typed_sum


def _says_answer(text: str, answer: int) -> bool:
    return re.search(rf"= {answer}\.$", text) is not None


@pytest.mark.parametrize(
    "typed, answer, method",
    [
        ("3 + 4", 7, "Count on"),
        ("7 + 5", 12, "make 10"),
        ("38 + 27", 65, "Ones:"),
        ("9 - 4", 5, "Count back"),
        ("13 - 5", 8, "to get to 10"),
        ("63 - 28", 35, "Break 1 ten"),
    ],
)
def test_lesson_shaped_sums_get_the_lesson_method(typed, answer, method):
    text = explain_typed_sum(typed)
    assert method in text and _says_answer(text, answer), text


@pytest.mark.parametrize(
    "typed, answer",
    [
        ("20 - 8", 12),
        ("15 - 3", 12),
        ("23 + 4", 27),
        ("250 + 125", 375),
        ("0 + 5", 5),
        ("99 + 1", 100),
    ],
)
def test_other_sums_get_just_the_answer_never_a_method_that_doesnt_fit(typed, answer):
    assert explain_typed_sum(typed) == f"{typed} = {answer}."


def test_every_sum_to_100_says_its_right_answer_and_no_negative_numbers():
    for a in range(0, 101):
        for b in range(0, 101):
            for sign, answer in (("+", a + b), ("-", a - b)):
                text = explain_typed_sum(f"{a} {sign} {b}")
                if answer < 0:
                    assert "can't take away" in text
                    continue
                assert _says_answer(text, answer), (a, sign, b, text)
                assert not re.search(r"−\s*-|-\d", text), (a, sign, b, text)


@pytest.mark.parametrize("typed", ["3 * 4", "1 + 2 + 3", "1.5 + 2", "5000 + 1", "12 / 4"])
def test_anything_else_is_not_a_typed_sum(typed):
    assert explain_typed_sum(typed) is None
