"""Tests for the show window."""

import gc
import time
import weakref

from panda3d.core import PNMImage

from ..flyonvisuals import FlyInVisualizer
from ..scene.window import ShowWindow
from ..show import Settings
from .helpers import DEMO_MAPS, OpenShow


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


def test_closed_shows_do_not_pile_up() -> None:
    engine = FlyInVisualizer(DEMO_MAPS / "line.txt", "D1-a")
    traces = []
    for _ in range(4):
        show = ShowWindow(engine.data, Settings(muted=True), offscreen=True)
        show.step()
        show.close()
        traces.append(weakref.ref(show))
    del show
    gc.collect()
    # Panda3D itself holds on to the latest one
    assert [trace() for trace in traces[:-1]] == [None] * 3


def test_a_later_show_starts_at_its_beginning(open_show: OpenShow) -> None:
    open_show("01_linear_path", "success").close()
    time.sleep(1.5)         # the host works on its next map
    show = open_show("01_linear_path", "success")
    show.step(2)
    assert show.player.time < 0.15


def test_a_stall_does_not_skip_the_flight(open_show: OpenShow) -> None:
    show = open_show("01_linear_path", "success")
    show.step(2)
    before = show.player.time
    time.sleep(1.0)
    show.step(2)        # the clock notices the stall one frame later
    assert show.player.time - before < 0.12


def test_the_window_is_never_see_through(open_show: OpenShow) -> None:
    show = open_show("line", "stranded", quality="low")
    show.rig.toggle_top()
    show.rig.settle()
    show.show_at(2.0)
    picture = PNMImage()
    assert show.win.getScreenshot(picture) and picture.hasAlpha()
    assert min(picture.getAlpha(x, y) for x in range(0, 1280, 8)
               for y in range(0, 720, 8)) == 1
