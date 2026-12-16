"""Tests for the pads and links in the world."""

from panda3d.core import NodePath, TextNode

from ..layout import Point
from .helpers import LINE_MAP, OpenShow, OpenText


def test_every_zone_has_a_pad_in_place_and_a_name(
        open_show: OpenShow) -> None:
    show = open_show("01_the_impossible_dream", "success")
    assert set(show.network.labels) == set(show.data.zones.zones)
    for name, pad in show.data.layout.pads.items():
        node = show.render.find(f"**/pad-{name}")
        assert tuple(node.getPos(show.render)) == tuple(pad)


def test_capacity_is_written_on_roomy_zones(open_text: OpenText) -> None:
    show = open_text(LINE_MAP.replace(
        "hub: a 1 0", "hub: a 1 0 [max_drones=3]"), "")
    assert label_text(show.network.labels["a"]) == "a  x3"
    assert label_text(show.network.labels["r"]) == "r\nrestricted"
    assert label_text(show.network.labels["s"]) == "s"


def test_rainbow_pads_change_color(open_show: OpenShow) -> None:
    show = open_show("01_the_impossible_dream", "success")
    rim = show.render.find("**/pad-impossible_goal/**/rainbow")
    show.network.update(0.0, 0.0)
    before = rim.getColorScale()
    show.network.update(2.0, 0.0)
    assert rim.getColorScale() != before


def label_text(label: NodePath) -> str:
    """Read the words of a label."""
    node = label.node()
    assert isinstance(node, TextNode)
    return str(node.getText())


def test_names_keep_their_size_while_riding(open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    show.select(1)
    show.messenger.send("c")
    for step in range(30):
        show.show_at(step / 4)
        show.rig.settle()
        show.step()
        for name in show.network.visible_labels:
            label = show.network.labels[name]
            place = label.getPos(show.render)
            unit = show.rig.unit_at(Point(place.x, place.y, place.z))
            assert 0.03 < label.getScale().x / unit < 0.05, (step, name)
