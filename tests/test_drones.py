"""Tests for the drones in the world."""

import math

from panda3d.core import GeomNode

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
