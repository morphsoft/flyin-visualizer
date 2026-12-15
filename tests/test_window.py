"""Tests for the show window."""

from .helpers import OpenShow


def test_three_shows_in_one_process(open_show: OpenShow) -> None:
    for _ in range(3):
        show = open_show("line", "stranded")
        show.step(5)
        assert show.player.time > 0
        show.close()


def test_drawing_a_moment_pauses_there(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    show.show_at(1.5)
    show.step(5)
    assert show.player.time == 1.5 and not show.player.playing


def test_escape_closes_without_ending_the_program(
        open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    show.messenger.send("escape")
    show.run_until_closed()
    assert show.closed
