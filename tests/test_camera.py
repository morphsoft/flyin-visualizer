"""Tests for the cameras."""

import pytest

from ..layout import Point
from .helpers import OpenShow


@pytest.mark.parametrize("size", [(1280, 720), (700, 900), (1900, 500)])
@pytest.mark.parametrize("mode", ["orbit", "top"])
@pytest.mark.parametrize("name, case", [
    ("pdf_example", "pdf_sample"), ("01_the_impossible_dream", "success")])
def test_whole_map_is_visible(
        open_show: OpenShow, name: str, case: str, mode: str,
        size: tuple[int, int]) -> None:
    show = open_show(name, case, size=size)
    if mode == "top":
        show.rig.toggle_top()
    show.rig.settle()
    for pad in show.data.layout.pads.values():
        spot = show.rig.on_screen(pad)
        assert spot and abs(spot[0]) < 0.97 and abs(spot[1]) < 0.97


def test_top_view_is_flat_and_north_up(open_show: OpenShow) -> None:
    show = open_show("pdf_example", "pdf_sample")
    rig, pads = show.rig, show.data.layout.pads
    rig.toggle_top()
    rig.settle()
    rig.rotate(0.5, 0.5)
    rig.settle()
    hub, goal = (rig.on_screen(pads[n]) for n in ("hub", "goal"))
    assert hub and goal and goal[0] > hub[0] and goal[1] > hub[1]
    assert rig.flat == pytest.approx(1.0)


def test_panning_stops_at_the_map_edge(open_show: OpenShow) -> None:
    show = open_show("pdf_example", "pdf_sample")
    for _ in range(500):
        show.rig.pan(1, 1, 0.1)
    show.rig.settle()
    low, high = show.data.layout.low, show.data.layout.high
    assert low.x <= show.rig.center.x <= high.x
    assert low.y <= show.rig.center.y <= high.y


def test_pointing_at_a_zone_always_shows_its_name(
        open_show: OpenShow) -> None:
    show = open_show("01_the_impossible_dream", "success")
    show.rig.toggle_top()
    show.rig.settle()
    show.step()
    assert "impossible_goal" in show.network.visible_labels
    for name, pad in show.data.layout.pads.items():
        spot = show.rig.on_screen(pad)
        assert spot
        show.point_at(*spot)
        show.step()
        assert name in show.network.visible_labels


def test_riding_follows_behind_and_keeps_the_drone_in_view(
        open_show: OpenShow) -> None:
    show = open_show("pdf_example", "pdf_sample")
    target = show.render.attachNewNode("stand-in")
    target.setPosHpr(20, 20, 10, 90, 0, 0)
    show.rig.ride()
    show.rig.update(0.1, target)
    show.rig.settle()
    spot = show.rig.on_screen(Point(20, 20, 10))
    assert spot and abs(spot[0]) < 0.2 and abs(spot[1]) < 0.5
    assert show.camera.getX(show.render) > 20   # heading 90 looks along -x
    assert show.rig.flat == pytest.approx(0.0, abs=0.01)


def test_zoom_has_limits_and_each_view_remembers_its_own(
        open_show: OpenShow) -> None:
    rig = open_show("pdf_example", "pdf_sample").rig
    rig.settle()
    start = rig.width
    for _ in range(100):
        rig.zoom(0.9)
    rig.settle()
    near = rig.width
    assert start / 20 < near < start / 2
    rig.toggle_top()
    rig.settle()
    top = rig.width
    rig.toggle_top()
    rig.settle()
    assert rig.width == pytest.approx(near) and top > near
