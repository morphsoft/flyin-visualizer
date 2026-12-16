"""Tests for the drones in the world."""

import math

from panda3d.core import GeomNode, Vec3

from ..layout import Point
from ..scene.window import ShowWindow
from .helpers import OpenShow


def test_drones_stand_where_the_timeline_says(open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    show.show_at(3.5)
    for number, view in show.drones.items():
        wanted = show.data.timeline.paths[number].position(3.5)
        assert math.dist(view.node.getPos(), wanted) < 0.2


def test_clicking_a_drone_selects_it(open_show: OpenShow) -> None:
    show = open_show("pdf_example", "pdf_sample")
    show.rig.toggle_top()
    show.rig.settle()
    show.show_at(0.5)
    spot = show.rig.on_screen(show.data.timeline.paths[2].position(0.5))
    assert spot and show.pick(*spot) == 2
    assert show.pick(-0.95, 0.95) is None


def test_ride_cycles_from_the_selected_drone(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    show.select(2)
    show.messenger.send("c")
    assert (show.rig.mode, show.ridden) == ("ride", 2)
    show.messenger.send("c")
    assert show.rig.mode == "orbit"


def test_trail_and_route_are_built_once(open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    show.rig.toggle_top()
    show.rig.settle()
    show.show_at(2.0)
    before = line_stamps(show)
    assert len(before) == 2 * len(show.drones)
    for moment in (3.0, 4.5, 1.0):
        show.show_at(moment)
    assert line_stamps(show) == before


def line_stamps(show: ShowWindow) -> list[int]:
    """Read when the points of each trail and route were last written."""
    stamps = []
    for style in ("trail", "route"):
        for path in show.render.findAllMatches(f"**/{style}"):
            node = path.node()
            assert isinstance(node, GeomNode)
            data = node.getGeom(0).getVertexData()
            stamps.append(int(data.getModified().getSeq()))
    return stamps


def test_delivered_and_waiting_drones_have_no_destination_ring(
        open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    show.rig.toggle_top()
    show.rig.settle()
    show.show_at(0.5)
    assert not show.drones[1].ring.isHidden()   # flying
    assert show.drones[2].ring.isHidden()       # never moves


def test_clicking_any_part_of_a_close_drone_selects_it(
        open_show: OpenShow) -> None:
    show = open_show("pdf_example", "pdf_sample")
    show.select(2)
    show.messenger.send("c")
    show.show_at(0.5)
    show.rig.settle()
    show.step()
    rotor = show.render.getRelativePoint(
        show.drones[2].node, Vec3(0.6, 0.6, 0.12))
    spot = show.rig.on_screen(Point(rotor.x, rotor.y, rotor.z))
    assert spot and show.pick(*spot) == 2


def test_no_drone_fills_the_screen_while_riding(open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    show.select(1)
    show.messenger.send("c")
    for step in range(120):
        show.show_at(step / 8)
        show.rig.settle()
        show.step()
        for number, view in show.drones.items():
            if number == show.ridden or view.node.isHidden():
                continue
            away = view.node.getPos(show.camera).length()
            assert view.node.getScale().x < away / 4, (step / 8, number)
    assert not show.drones[1].node.isHidden()
