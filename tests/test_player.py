"""Tests for the playhead and the slow-computer check."""

import pytest

from ..player import Player, SpeedWatch


def test_plays_then_stays_at_the_end() -> None:
    player = Player(2.0)
    before, after = player.advance(1.1)
    assert before == 0.0 and after == pytest.approx(0.5)
    player.advance(60)
    assert (player.time, player.ended, player.playing) == (2.0, True, False)
    assert player.advance(60) == (2.0, 2.0)


def test_space_replays_only_at_the_end() -> None:
    player = Player(2.0)
    player.toggle()
    assert not player.playing
    player.toggle()
    player.advance(60)
    player.toggle()
    assert (player.time, player.playing) == (0.0, True)


def test_seeking_is_clamped_silent_and_keeps_the_state() -> None:
    player = Player(2.0)
    player.advance(60)
    player.nudge(-0.25)
    assert (player.time, player.playing) == (1.75, False)
    player.seek(-5)
    assert player.time == 0.0 and player.advance(1) == (0.0, 0.0)


def test_speed_steps() -> None:
    player = Player(9)
    for _ in range(9):
        player.faster()
    assert player.speed == 4.0
    for _ in range(9):
        player.slower()
    assert player.speed == 0.25


def test_speed_watch_fires_once_and_ignores_hiccups() -> None:
    slow, fast = SpeedWatch(), SpeedWatch()
    assert sum(slow.feed(1 / 20) for _ in range(400)) == 1
    assert not any(fast.feed(1 / 60) for _ in range(900))
    hiccup = SpeedWatch()
    assert not any(hiccup.feed(s) for s in [2.0] + [1 / 60] * 600)


def test_speed_watch_catches_the_slowest_computers() -> None:
    watch = SpeedWatch()
    assert any(watch.feed(1.0) for _ in range(8))


def test_speed_watch_forgives_separate_stalls() -> None:
    watch = SpeedWatch()
    for _ in range(4):
        assert not watch.feed(2.0)
        assert not any(watch.feed(1 / 60) for _ in range(60))
