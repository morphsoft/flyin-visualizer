"""Tests for the drone list and the closing banner."""

import pytest

from ..roster import Roster, banner
from .helpers import judge, timeline


def test_flying_drones_come_first_and_the_rest_are_counted() -> None:
    rows, hidden = Roster(timeline("D20-a", 25), limit=14).rows(0.5)
    assert rows[0].drone == 20 and (len(rows), hidden) == (14, 11)


def test_a_short_list_keeps_its_order() -> None:
    rows, hidden = Roster(timeline("D2-a", 3)).rows(0.5)
    assert [row.drone for row in rows] == [1, 2, 3] and hidden == 0


def test_rows_tell_warnings_and_losses() -> None:
    show = timeline("D1-a\nD1-r\nD1-e", 2)
    states = {row.drone: row.state for row in Roster(show).rows(0.1)[0]}
    assert states == {1: "ok", 2: "ok"}
    states = {
        row.drone: row.state for row in Roster(show).rows(show.length)[0]}
    assert states == {1: "warning", 2: "lost"}


def test_lost_drones_stay_listed_before_waiting_and_delivered() -> None:
    show = timeline("D1-x\nD2-a\nD2-a-r\nD2-r\nD2-e", 4)
    rows, hidden = Roster(show, limit=2).rows(5.02)
    assert rows[0].drone == 1 and rows[0].state == "lost"
    assert rows[1].drone == 3 and hidden == 2


@pytest.mark.parametrize("output, title, mood", [
    ("D1-a\nD1-a-r\nD1-r\nD1-e", "ALL DRONES DELIVERED", "good"),
    ("D1-a\nD1-r\nD1-e", "ALL DRONES DELIVERED", "warning"),
    ("D1-a", "1 OF 1 DRONES LOST", "bad")])
def test_banner(output: str, title: str, mood: str) -> None:
    result = banner(judge(output))
    assert (result[0], result[2]) == (title, mood)


@pytest.mark.parametrize("output, note", [
    ("D1-a\nD1-a-r\nD1-r\nD1-e", "4 turns"),
    ("D1-a\nD1-r\nD1-e", "3 turns, 1 warning"),
    ("D1-a", "1 turn"), ("", "0 turns")])
def test_banner_note(output: str, note: str) -> None:
    assert banner(judge(output))[1] == note


def test_text_line_does_not_spoil_a_clean_run() -> None:
    verdict = judge("D1-a\nD1-a-r\nD1-r\nD1-e\nTotal turns: 4")
    assert banner(verdict)[2] == "good"
