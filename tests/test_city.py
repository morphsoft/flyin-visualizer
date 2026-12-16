"""Tests for the background: the city, the sky and the glow."""

from itertools import count

import pytest
from panda3d.core import PNMImage

from ..layout import Point, flat_distance
from ..scene import window
from ..scene.window import ShowWindow
from .helpers import OpenShow


def test_city_is_bounded_and_repeatable(open_show: OpenShow) -> None:
    first = open_show("01_the_impossible_dream", "success")
    amount = first.city.buildings
    first.close()
    second = open_show("01_the_impossible_dream", "success")
    assert 200 <= amount <= 2500 and second.city.buildings == amount


@pytest.mark.parametrize("name, case", [
    ("pdf_example", "pdf_sample"), ("02_capacity_hell", "success"),
    ("01_the_impossible_dream", "success")])
def test_no_building_pokes_through_a_pad_or_a_link(
        open_show: OpenShow, name: str, case: str) -> None:
    show = open_show(name, case)
    layout = show.data.layout
    path = [point for link in show.data.zones.links
            for point in layout.curve(link.first, link.second)]
    for x, y, wide, tall in show.city.towers:
        spot = Point(x, y, 0)
        for pad in layout.pads.values():
            assert flat_distance(spot, pad) >= 4.5
        for point in path:
            if max(abs(point.x - x), abs(point.y - y)) <= wide / 2:
                assert tall < point.z


def test_low_quality_can_be_switched_on_while_running(
        open_show: OpenShow) -> None:
    show = open_show("line", "stranded", quality="high")
    before = show.city.buildings
    assert show.glow
    show.use_low_quality()
    show.step(3)
    assert 0 < show.city.buildings < before and not show.glow
    show.use_low_quality()      # twice is harmless
    show.step()


def test_low_quality_from_the_start(open_show: OpenShow) -> None:
    show = open_show("line", "stranded", quality="low")
    assert not show.glow


@pytest.mark.parametrize("quality, frame, glowing", [
    ("auto", 0.05, False), ("auto", 0.016, True), ("high", 0.05, True)])
def test_slow_computers_switch_by_themselves(
        open_show: OpenShow, monkeypatch: pytest.MonkeyPatch,
        quality: str, frame: float, glowing: bool) -> None:
    ticks = count()
    monkeypatch.setattr(window, "perf_counter", lambda: next(ticks) * frame)
    show = open_show("line", "stranded", quality=quality)
    show.step(300)
    assert bool(show.glow) is glowing


def picture(show: ShowWindow) -> PNMImage:
    """Photograph the background alone."""
    show.stage.hide()
    show.render2d.hide()
    show.step(2)
    image = PNMImage()
    assert show.win.getScreenshot(image)
    return image


@pytest.mark.parametrize("mode", ["orbit", "top"])
def test_the_background_stays_in_the_background(
        open_show: OpenShow, mode: str) -> None:
    show = open_show("02_capacity_hell", "success")
    if mode == "top":
        show.rig.toggle_top()
    show.rig.settle()
    image = picture(show)
    pixels = [max(image.getXel(x, y)) for x in range(0, 1280, 4)
              for y in range(0, 720, 4)]
    bright = sum(pixel > 0.6 for pixel in pixels) / len(pixels)
    assert bright < 0.005
    assert 0.02 < sum(pixels) / len(pixels) < 0.2


def test_the_background_never_flickers(open_show: OpenShow) -> None:
    show = open_show("02_capacity_hell", "success")
    show.rig.settle()
    show.player.playing = False
    before = picture(show)
    for _ in range(4):
        show.play_for(0.5)
        after = PNMImage()
        assert show.win.getScreenshot(after)
        changed = [abs(after.getBright(x, y) - before.getBright(x, y)) > 0.15
                   for x in range(0, 1280, 4) for y in range(0, 720, 4)]
        assert sum(changed) / len(changed) < 0.01
        before = after
