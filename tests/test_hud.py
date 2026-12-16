"""Tests for the on-screen display, the keyboard and the mouse."""

import pytest
from panda3d.core import NodePath

from ..scene.hud import Words
from ..scene.window import ShowWindow
from .helpers import LINE_MAP, OpenShow, OpenText


def test_clicks_on_controls_stay_on_controls(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    show.select(1)
    show.click(*show.hud.position("play"))
    assert show.selected == 1 and not show.player.playing
    show.click(0.9, 0.6)            # empty sky
    assert show.selected is None


def test_buttons_do_what_they_say(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    show.click(*show.hud.position("faster"))
    assert show.player.speed == 2
    show.click(*show.hud.position("slower"))
    assert show.player.speed == 1
    show.click(*show.hud.position("view"))
    assert show.rig.mode == "top"


def test_clicking_the_timeline_jumps_there(open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    show.click(*show.hud.position("timeline"))      # its middle
    assert show.player.time == pytest.approx(
        show.data.timeline.length / 2, rel=0.01)


def test_dragging_the_timeline_scrubs_and_never_turns_the_camera(
        open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    show.rig.settle()
    x, y = show.hud.position("timeline")
    before = show.camera.getHpr()
    show.controls.press(x, y)
    show.controls.drag(x + 0.1, y + 0.4)
    assert show.player.time > show.data.timeline.length / 2
    assert not show.player.playing
    show.controls.release(x + 0.1, y + 0.4)
    assert show.player.playing
    show.rig.settle()
    assert show.camera.getHpr() == before


def test_turning_the_camera_keeps_the_selection(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    show.select(1)
    show.rig.settle()
    before = show.camera.getH()
    show.controls.press(0.5, 0.5)
    show.controls.drag(0.7, 0.5)
    show.controls.release(0.7, 0.5)
    show.rig.settle()
    assert show.selected == 1 and show.camera.getH() != before
    show.controls.press(0.9, 0.6)
    show.controls.release(0.9, 0.6)
    assert show.selected is None


def test_clicking_a_row_selects_its_drone(open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    show.show_at(2.5)
    show.click(*show.hud.position("row 2"))
    assert show.selected == 3       # the third row


def test_keys(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    for key in ("space", "arrow_up", "arrow_right", "arrow_right-repeat"):
        show.messenger.send(key)
    assert not show.player.playing
    assert show.player.speed == 2 and show.player.time == 0.5
    show.messenger.send("arrow_left")
    show.messenger.send("arrow_down")
    assert show.player.speed == 1 and show.player.time == 0.25
    show.messenger.send("r")
    assert show.player.playing and show.player.time == 0


def test_the_show_waits_at_the_end(open_show: OpenShow) -> None:
    show = open_show("line", "stranded")
    assert show.hud.read("banner") == ""
    show.show_at(show.data.timeline.length)
    show.player.playing = True
    show.play_for(3.0)
    assert show.player.ended and not show.player.playing
    assert show.hud.read("banner") == "1 OF 2 DRONES LOST"
    assert "SPACE" in show.hud.read("note")
    assert show.hud.read("play") == "replay"
    show.click(*show.hud.position("play"))
    assert show.player.playing and show.player.time == 0


def test_problems_and_skipped_lines_are_explained(
        open_text: OpenText) -> None:
    show = open_text(LINE_MAP, "hello\nD1-e D2-a\nD2-s\nD2-a\nD2-s")
    show.show_at(0.1)
    assert "hello" in show.hud.read("messages")
    show.show_at(0.5)
    assert "D1" in show.hud.read("messages")
    show.show_at(3.5)
    assert "hello" not in show.hud.read("messages")


def test_at_most_three_messages_at_a_time(open_text: OpenText) -> None:
    show = open_text(LINE_MAP.replace("nb_drones: 2", "nb_drones: 9"),
                     " ".join(f"D{n}-e" for n in range(1, 10)))
    show.show_at(0.5)
    assert 1 <= len(show.hud.read("messages").split("\n")) <= 3


@pytest.mark.parametrize("size", [(1280, 720), (700, 900), (1900, 600)])
def test_texts_fit_and_never_overlap(
        open_show: OpenShow, size: tuple[int, int]) -> None:
    show = open_show("01_the_impossible_dream", "success", size=size)
    for moment in (9.5, 20.0, show.data.timeline.length):
        show.show_at(moment)
        assert_tidy(show)


def assert_tidy(show: ShowWindow) -> None:
    """Check that every text is on screen and clear of the others."""
    boxes = show.hud.text_boxes()
    assert len(boxes) > 10
    for index, box in enumerate(boxes):
        assert -1 <= box.left and box.right <= 1, box
        assert -1 <= box.bottom and box.top <= 1, box
        for other in boxes[index + 1:]:
            assert not box.overlaps(other), (box, other)


@pytest.mark.parametrize("size", [(1280, 720), (700, 900), (1900, 600)])
@pytest.mark.parametrize("mode", ["orbit", "top"])
@pytest.mark.parametrize("name, case", [
    ("line", "stranded"), ("pdf_example", "pdf_sample"),
    ("01_the_impossible_dream", "success")])
def test_the_display_never_covers_the_map(
        open_show: OpenShow, name: str, case: str, mode: str,
        size: tuple[int, int]) -> None:
    show = open_show(name, case, size=size)
    if mode == "top":
        show.rig.toggle_top()
    show.rig.settle()
    show.step()
    for pad in show.data.layout.pads.values():
        spot = show.rig.on_screen(pad)
        assert spot and not show.hud.covers(*spot)


def test_names_at_the_edge_stay_inside_the_window(
        open_show: OpenShow) -> None:
    show = open_show(
        "01_the_impossible_dream", "success", size=(700, 900))
    show.rig.toggle_top()
    show.rig.settle()
    show.show_at(9.5)
    boxes = [*show.network.boxes.values(), *(
        view.tag.box(show.rig) for view in show.drones.values()
        if view.tag.shown)]
    assert "impossible_goal" in show.network.boxes and len(boxes) > 5
    for box in boxes:
        assert box and -1 <= box.left and box.right <= 1, box


def test_empty_words_take_no_space() -> None:
    words = Words(NodePath("nowhere"), 0.1)
    words.place(0.5, 0.25)
    assert words.edges() == (0.5, 0.5, 0.25, 0.25)
    words.write("now")
    words.write("")
    assert words.edges() == (0.5, 0.5, 0.25, 0.25)
