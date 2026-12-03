"""Placement check: a short, adaptive check that finds where a new learner really is.

This is "teach at the right level, not the right grade" from docs/PEDAGOGY.md.
It runs in two parts, so every topic gets a look, not only the biggest one:

1. **The number skills** (counting, adding, taking away, tens and ones), like a
   friendly game of "higher or lower". It asks about a skill near the middle of the
   number skills not decided yet: the one whose answer settles the most, right or
   wrong (on a tie, the easier one). The first question is always from Grade 1, so
   it starts gently. After a wrong answer it never goes above that grade, and asks
   below it while there is anything there. At most CORE_PROBLEMS questions, or
   MAX_WRONG wrong answers.
2. **One question for each other topic** (money, time, shapes, fractions, patterns).
   It starts at the highest grade of the number skills the learner knows, or a grade
   above when they got none of the number skills up to it wrong: the number skills only go up to
   Grade 2, so only the topics can show a learner is at Grade 3. After a wrong topic
   answer the later topics are asked a grade lower. Then, while there is room: one
   easier question in each topic answered wrong, and one harder in each answered right.
   Any room left goes to skills not reached yet whose prerequisites they have shown.

The rules for every question:

- A **right answer** shows the learner knows that skill and every skill it needs.
  For a word to tap (one of three), 2 right answers in a row are needed, so a lucky
  guess isn't enough; one right answer to a typed number is.
- A **wrong answer** shows they don't know that skill yet. The skills that build on
  it aren't asked about, and are left undecided: a slip costs a quick check, not a
  re-teach of everything above it.
- It stops after MAX_PROBLEMS questions, MAX_WRONG_IN_ALL wrong answers, or when
  there is nothing more to ask. A child who gets none of the first MAX_WRONG right
  stops there ("struggling") and simply starts at the beginning.

Skills marked as known count as mastered. Skills answered wrong are taught as usual.
The rest are undecided: taught with the quick check in lessons (services/mastery.py),
two right answers and it's done. Nothing is skipped by guessing.

The function here is pure: give it the answers so far, and it says what to ask
next. Storage and the API are in services/placement_store.py and routers/placement.py.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from services.skill_map import SkillMap

MAX_PROBLEMS = 12  # never more than this many questions in all
CORE_PROBLEMS = 5  # at most this many on the number skills, so other topics get a turn
MAX_WRONG = 3  # wrong answers that end the number skills, or the check if none were right
MAX_WRONG_IN_ALL = 5  # the check ends after this many wrong answers: enough hard questions
CORE_SUBSTRANDS = frozenset({"whole-numbers", "addition", "subtraction"})

StopReason = Literal["all-decided", "enough-problems", "struggling"]


@dataclass(frozen=True)
class PlacementAnswer:
    skill_id: str
    correct: bool


@dataclass(frozen=True)
class PlacementState:
    next_skill_id: str | None  # the skill to ask about next; None when finished
    known: frozenset[str]  # skills shown to be known (count as mastered)
    not_known: frozenset[str]  # skills answered wrong: taught as usual
    problems: int  # problems answered so far
    stop_reason: StopReason | None  # why it finished; None while still running

    @property
    def finished(self) -> bool:
        return self.stop_reason is not None


def placement_state(
    skill_map: SkillMap,
    answers: Sequence[PlacementAnswer],
    can_ask: Callable[[str], bool] = lambda _skill_id: True,
    needs_two: Callable[[str], bool] = lambda _skill_id: False,
) -> PlacementState:
    """Replay the answers so far and decide what happens next.

    `can_ask` says which skills have problems to ask (skills without a problem
    generator are never asked about). `needs_two` says which skills need 2 right
    answers in a row (answered by tapping a word, so easy to guess). Raises
    ValueError if an answer is for a different skill than the check would have
    asked about.
    """
    check = _Check(skill_map, can_ask, needs_two)
    for i, answer in enumerate(answers):
        expected = check.next_skill()
        if expected is None or answer.skill_id != expected:
            raise ValueError(
                f"Answer {i + 1} is for {answer.skill_id!r}, but the check asked about {expected!r}"
            )
        check.record(answer.correct)

    def state(next_skill_id: str | None, stop: StopReason | None) -> PlacementState:
        known, wrong = frozenset(check.known), frozenset(check.wrong)
        return PlacementState(next_skill_id, known, wrong, len(answers), stop)

    if check.wrong_in_a_row >= MAX_WRONG and not check.known:
        return state(None, "struggling")
    nxt = check.next_skill()
    if nxt is None:
        return state(None, "all-decided")
    if len(answers) >= MAX_PROBLEMS or check.wrong_count >= MAX_WRONG_IN_ALL:
        return state(None, "enough-problems")
    return state(nxt, None)


class _Check:
    """The check's progress, built up one answer at a time."""

    def __init__(
        self,
        skill_map: SkillMap,
        can_ask: Callable[[str], bool],
        needs_two: Callable[[str], bool],
    ) -> None:
        self.map = skill_map
        self.can_ask = can_ask
        self.needs_two = needs_two
        self.order = [s.id for s in skill_map]
        self.below = _closure(skill_map, lambda sid: skill_map.get(sid).requires)
        self.above = _closure(skill_map, lambda sid: _dependants(skill_map, sid))
        self.core = {s.id for s in skill_map if s.substrand in CORE_SUBSTRANDS}
        # The other topics, in teaching order of their first skill.
        topics: dict[str, list[str]] = {}
        for s in skill_map:
            if s.id not in self.core:
                topics.setdefault(s.substrand, []).append(s.id)
        self.topics = list(topics.values())
        self.topic_of = {sid: i for i, topic in enumerate(self.topics) for sid in topic}

        self.known: set[str] = set()
        self.wrong: set[str] = set()  # answered wrong
        self.ruled_out: set[str] = set()  # answered wrong, or builds on one: not asked
        self.wrong_count = 0
        self.wrong_in_a_row = 0
        self.core_asked = 0
        self.core_wrong = 0
        self.asking: str | None = None  # a tap-a-word skill waiting for its second answer
        self.ceiling: int | None = None  # the lowest grade answered wrong on number skills
        self.level: int | None = None  # the grade to ask topics at; set after the numbers
        self.first: dict[int, tuple[bool, int]] = {}  # topic -> (right?, grade) first time
        self.second: set[int] = set()  # topics asked a second time

    # --- Answers -----------------------------------------------------------------

    def record(self, correct: bool) -> None:
        sid = self.next_skill()
        assert sid is not None
        in_core = sid in self.core
        self.core_asked += in_core
        if correct and self.needs_two(sid) and self.asking != sid:
            self.wrong_in_a_row = 0
            self.asking = sid  # right once: ask it again
            return
        self.asking = None
        grade = self.map.get(sid).grade
        if correct:
            self.wrong_in_a_row = 0
            self.known.update({sid, *self.below[sid]})
        else:
            self.wrong_in_a_row += 1
            self.wrong_count += 1
            self.wrong.add(sid)
            self.ruled_out.update({sid, *self.above[sid]})
            if in_core:
                self.core_wrong += 1
                self.ceiling = grade if self.ceiling is None else min(self.ceiling, grade)
        topic = self.topic_of.get(sid)
        if topic is not None:
            if topic in self.first:
                self.second.add(topic)
            else:
                self.first[topic] = (correct, grade)
            if not correct and self.level is not None:
                self.level = min(self.level, grade - 1)  # later topics a grade lower

    # --- What to ask next -----------------------------------------------------------

    def open(self, sid: str) -> bool:
        return sid not in self.known and sid not in self.ruled_out and self.can_ask(sid)

    def next_skill(self) -> str | None:
        if self.asking:
            return self.asking
        if self.level is None:
            nxt = self._core_question()
            if nxt is not None:
                return nxt
            self.level = self._starting_level()
        return self._topic_question() or self._spare_question()

    def _core_question(self) -> str | None:
        if self.core_asked >= CORE_PROBLEMS or self.core_wrong >= MAX_WRONG:
            return None
        candidates = [s for s in self.order if s in self.core and self.open(s)]
        if not candidates:
            return None
        if self.core_asked == 0:
            # A gentle start: the first question is always from the lowest grade.
            lowest = min(self.map.get(s).grade for s in candidates)
            candidates = [s for s in candidates if self.map.get(s).grade == lowest]
        elif self.ceiling is not None:
            # Move down: after a wrong answer, ask below that grade while there is any,
            # then at that grade; never above it.
            lower = [s for s in candidates if self.map.get(s).grade < self.ceiling]
            candidates = lower or [s for s in candidates if self.map.get(s).grade == self.ceiling]
            if not candidates:
                return None
        open_core = {s for s in self.core if self.open(s)}

        def settles(sid: str) -> int:
            return min(1 + len(self.below[sid] & open_core), 1 + len(self.above[sid] & open_core))

        # max() keeps the first of equal scores, so ties go to the easier skill.
        return max(candidates, key=settles)

    def _starting_level(self) -> int:
        """The highest grade of number skills known; one more if no number skill up to
        that grade was answered wrong (they may be further on in other topics too)."""
        top = max((self.map.get(s).grade for s in self.known & self.core), default=0)
        if top == 0:
            return 0  # no number skills known: start at the beginning
        cleared = self.ceiling is None or self.ceiling > top
        return min(top + cleared, max(s.grade for s in self.map))

    def _topic_question(self) -> str | None:
        if not self.known & self.core:
            return None
        level = self.level or 0
        # First, each topic at the learner's level.
        for i, topic in enumerate(self.topics):
            if i not in self.first:
                nxt = self._best(topic, lambda g: g <= level, highest=True)
                if nxt is not None:
                    return nxt
        # Then, while there's room: easier where it was wrong, harder where it was right.
        for want_right in (False, True):
            for i, topic in enumerate(self.topics):
                if i in self.second or i not in self.first:
                    continue
                right, grade = self.first[i]
                if right != want_right:
                    continue
                if right:
                    nxt = self._best(topic, lambda g, at=grade: g > at, highest=False)
                else:
                    nxt = self._best(topic, lambda g, at=grade: g < at, highest=True)
                if nxt is not None:
                    return nxt
        return None

    def _spare_question(self) -> str | None:
        """Room left once every topic has had its turns: a number skill not reached
        yet, then any skill whose prerequisites they have shown. Easier ones first."""
        if not self.known & self.core or self.core_wrong >= MAX_WRONG:
            return None
        ceiling = self.ceiling or 9

        def is_ready(sid: str) -> bool:
            skill = self.map.get(sid)
            if sid in self.core and skill.grade > ceiling:
                return False  # never a harder number skill after a wrong one
            return self.open(sid) and all(r in self.known for r in skill.requires)

        ready = [s for s in self.order if is_ready(s)]
        return min(ready, key=lambda s: (s not in self.core, self.map.get(s).grade), default=None)

    def _best(self, topic: list[str], grade_ok: Callable[[int], bool], highest: bool) -> str | None:
        """The topic skill to ask: highest (or lowest) grade allowed, then the one that
        settles the most skills in the topic if right, then the earlier one."""
        candidates = [s for s in topic if self.open(s) and grade_ok(self.map.get(s).grade)]
        if not candidates:
            return None

        def rank(sid: str) -> tuple[int, int]:
            grade = self.map.get(sid).grade
            return (grade if highest else -grade, len(self.below[sid] & set(topic)))

        return max(candidates, key=rank)


def _dependants(skill_map: SkillMap, skill_id: str) -> Iterable[str]:
    return (s.id for s in skill_map if skill_id in s.requires)


def _closure(skill_map: SkillMap, step: Callable[[str], Iterable[str]]) -> dict[str, set[str]]:
    """For each skill, every skill reachable by repeating `step` (not including itself)."""
    out: dict[str, set[str]] = {}
    for skill in skill_map:
        seen: set[str] = set()
        todo = list(step(skill.id))
        while todo:
            sid = todo.pop()
            if sid not in seen:
                seen.add(sid)
                todo.extend(step(sid))
        out[skill.id] = seen
    return out
