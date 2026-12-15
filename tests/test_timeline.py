"""Tests for the show as a function of time."""

import math

import pytest

from ..layout import PAD_RADIUS, Layout, flat_distance
from ..mapfile import MapParser
from ..timeline import TURN_SECONDS
from .helpers import LINE_MAP, timeline

WIDE_BOTH = LINE_MAP.replace("s-a", "s-a [max_link_capacity=2]").replace(
    "hub: a 1 0", "hub: a 1 0 [max_drones=2]")


def test_flight_hits_each_stop_and_hovers_mid_link() -> None:
    show = timeline("D1-a\nD1-a-r\nD1-r\nD1-e")
    path = show.paths[1]
    pads = Layout(MapParser().parse_text(LINE_MAP)).pads
    for time, zone in ((0, "s"), (1, "a"), (3, "r"), (4, "e"), (99, "e")):
        assert flat_distance(path.position(time), pads[zone]) < PAD_RADIUS
    middle = (pads["a"].x + pads["r"].x) / 2
    assert path.position(2).x == pytest.approx(middle, abs=0.5)


def test_motion_never_jumps() -> None:
    path = timeline("D1-a\nD1-a-r\n\nD1-r\nD1-e").paths[1]
    spots = [path.position(i / 100) for i in range(501)]
    assert max(math.dist(a, b) for a, b in zip(spots, spots[1:])) < 0.5


def test_sharing_drones_stay_apart() -> None:
    show = timeline("", 25)
    spots = [p.position(0) for p in show.paths.values()]
    assert min(math.dist(a, b) for i, a in enumerate(spots)
               for b in spots[i + 1:]) >= 1.3
    pair = timeline("D1-a D2-a", 2, WIDE_BOTH).paths
    assert math.dist(pair[1].position(0.5), pair[2].position(0.5)) >= 1.3


@pytest.mark.parametrize("output, time", [
    ("D1-nowhere", 0.35), ("D1-x", 0.95), ("D1-a\nD1-nowhere", 1.35)])
def test_blast_times(output: str, time: float) -> None:
    assert timeline(output).paths[1].blast_time == pytest.approx(time)


@pytest.mark.parametrize("drones", [1, 25, 300])
def test_stranded_blasts_follow_the_end_within_four_seconds(
        drones: int) -> None:
    show = timeline("", drones)
    times = [p.blast_time or 0.0 for p in show.paths.values()]
    assert min(times) == pytest.approx(0.65)
    assert max(times) * TURN_SECONDS <= 4.0
    assert show.length == pytest.approx(max(times) + 1.5)


def test_statuses() -> None:
    path = timeline("D1-a\nD1-a-r\nD1-r\n\nD1-e").paths[1]
    assert [path.status(t) for t in (0.5, 1.5, 2.5, 3.5, 5)] == [
        "D1 s > a", "D1 a > r crossing 1/2", "D1 a > r crossing 2/2",
        "D1 waiting at r", "D1 delivered at e"]
    assert timeline("D1-a").paths[1].status(9) == "D1 LOST at a"
    assert timeline("").paths[1].status(9) == "D1 LOST at s"
    assert timeline("D1-a\nD1-a-r").paths[1].status(9) == "D1 LOST at a-r"


def test_events_and_messages() -> None:
    good = timeline("D1-a\nD1-a-r\nD1-r\nD1-e")
    names = [event.name for event in good.events]
    assert names[-2:] == ["deliver", "win"] and names.count("tick") == 4
    assert good.length == pytest.approx(4.9)
    bad = timeline("D1-nowhere")
    assert [e.name for e in bad.events][-3:] == ["alarm", "boom", "fail"]
    assert len(bad.messages(0.5)) == 1 and bad.messages(0.1) == []
    assert [fatal for _, fatal in bad.marks] == [True]
    assert bad.marks[0][0] == pytest.approx(0.35)


def test_stranded_drones_are_not_called_lost_before_they_explode() -> None:
    path = timeline("D1-a", 2).paths[2]
    assert path.blast_time is not None
    assert path.status(path.blast_time - 0.1) == "D2 stranded at s"
    assert path.status(path.blast_time) == "D2 LOST at s"
