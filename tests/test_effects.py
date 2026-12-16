"""Tests for explosions, ripples, name tags and impact."""

import pytest

from ..scene.effects import Impact
from .helpers import LINE_MAP, OpenShow, OpenText


def test_blast_can_be_rewound(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    blast = show.data.timeline.paths[2].blast_time
    assert blast is not None
    show.show_at(blast + 0.1)
    assert show.drones[2].node.isHidden() and show.blasts.active >= 1
    show.show_at(0.1)
    assert not show.drones[2].node.isHidden() and show.blasts.active == 0


@pytest.mark.parametrize("reduced, shaken", [(False, True), (True, False)])
def test_shake_only_while_playing_and_unless_reduced(
        open_show: OpenShow, reduced: bool, shaken: bool) -> None:
    show = open_show("line", "not_connected", reduced_effects=reduced)
    show.show_at(1.0)
    assert show.impact.shake == 0
    show.player.replay()
    show.play_for(1.0)
    assert (show.impact.shake > 0) is shaken


def test_crowds_of_lost_drones_share_twelve_explosions(
        open_text: OpenText) -> None:
    show = open_text(LINE_MAP.replace("nb_drones: 2", "nb_drones: 60"), "")
    last = show.data.timeline.last_blast
    assert last is not None
    show.show_at(last + 0.05)
    assert show.blasts.active == 12
    show.show_at(show.data.timeline.length)
    assert all(not wreck.node.isHidden() for wreck in show.wrecks.values())
    assert len(show.wrecks) == 60


def test_a_wreck_names_the_lost_drone(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    show.show_at(0.1)
    assert show.wrecks[2].node.isHidden()
    show.show_at(show.data.timeline.length)
    assert not show.wrecks[2].node.isHidden()
    assert show.wrecks[2].tag.words == "D2 LOST"
    assert show.wrecks[2].tag.shown


def test_landing_sends_out_a_ripple(open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    moment, _ = show.data.timeline.paths[1].landings[0]
    show.show_at(moment - 0.05)
    assert show.ripples[1].node.isHidden()
    show.show_at(moment + 0.1)
    assert not show.ripples[1].node.isHidden()
    show.show_at(moment + 0.8)
    assert show.ripples[1].node.isHidden()


def test_drone_names_never_cover_each_other(open_show: OpenShow) -> None:
    show = open_show("01_the_impossible_dream", "success")
    show.rig.toggle_top()
    show.rig.settle()
    show.select(20)
    for moment in (0.0, 9.5, show.data.timeline.length):
        show.show_at(moment)
        boxes = [box for view in show.drones.values() if view.tag.shown
                 and (box := view.tag.box(show.rig))]
        assert boxes
        assert not any(a.overlaps(b) for i, a in enumerate(boxes)
                       for b in boxes[i + 1:])
        assert show.drones[20].tag.shown


def test_impact_dies_down() -> None:
    impact = Impact(reduced=False)
    impact.hit(1.0)
    assert impact.shake == 1.0 and impact.glare > 0
    for _ in range(200):
        impact.update(0.02)
    assert impact.shake == 0 and impact.glare == 0


def test_a_light_bump_does_not_flash() -> None:
    impact = Impact(reduced=False)
    impact.hit(0.22)
    assert impact.shake == 0.22 and impact.glare == 0


def test_rapid_explosions_flash_at_most_twice_a_second() -> None:
    impact = Impact(reduced=False)
    flashes, before = 0, 0.0
    for frame in range(300):            # five seconds, a blast every 0.1 s
        if frame % 6 == 0:
            impact.hit(1.0)
        flashes += impact.glare > before
        before = impact.glare
        impact.update(1 / 60)
    assert 5 <= flashes <= 10


def test_zone_names_make_room_for_wreck_names(open_show: OpenShow) -> None:
    show = open_show("pdf_example", "crowded_zone")
    show.show_at(1.0)
    assert "tunnelB" in show.network.visible_labels
    show.show_at(show.data.timeline.length)
    assert show.wrecks[2].tag.shown
    assert "tunnelB" not in show.network.visible_labels
