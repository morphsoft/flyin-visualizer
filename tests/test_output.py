"""Tests for reading simulation output."""

from collections.abc import Sequence

import pytest

from ..output import Move, OutputParser


TWO = ((Move(1, "roof1"), Move(2, "corridorA")), (Move(1, "hub-roof1"),))


@pytest.mark.parametrize("output", [
    "D1-roof1 D2-corridorA\nD1-hub-roof1",
    "D1-roof1 D2-corridorA\r\nD1-hub-roof1\r\n\r\n",
    ["D1-roof1 D2-corridorA\n", "D1-hub-roof1\n"],
    ("D1-roof1 D2-corridorA", "D1-hub-roof1", ""),
    "\x1b[31mD1-roof1\x1b[0m \x1b[1;32mD2-corridorA\x1b[0m\nD1-hub-roof1",
    "Turn 1: D1-roof1 D2-corridorA\nTurn 2: D1-hub-roof1",
    ["D1-roof1 D2-corridorA\nD1-hub-roof1"],
])
def test_same_flight_in_every_wrapping(output: str | Sequence[str]) -> None:
    assert OutputParser().parse(output).turns == TWO


def test_blank_line_is_a_turn_but_text_is_not() -> None:
    log = OutputParser().parse("D1-a\n\nD1-b\nTotal turns: 3\n\n")
    assert log.turns == ((Move(1, "a"),), (), (Move(1, "b"),))
    assert len(log.notes) == 1 and "Total turns: 3" in log.notes[0]


def test_blank_lines_around_the_flight_are_not_turns() -> None:
    log = OutputParser().parse("Result:\n\nD1-a\n\nTotal turns: 1\n")
    assert log.turns == ((Move(1, "a"),),)


def test_empty_output() -> None:
    assert OutputParser().parse("").turns == ()
    assert OutputParser().parse([]).turns == ()
