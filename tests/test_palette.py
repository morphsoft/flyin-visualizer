"""Tests for zone and drone colors."""

import colorsys
import re

from ..palette import Palette
from .helpers import MAPS


def test_zone_colors() -> None:
    palette = Palette()
    assert palette.zone("black").pale_rim and palette.zone("maroon").pale_rim
    assert not palette.zone("green").pale_rim
    assert palette.zone("rainbow").rainbow
    assert palette.zone("blurple") == Palette().zone("blurple")
    assert palette.zone("blurple") != palette.zone("zorp")
    assert palette.zone(None).color != palette.zone("gray").color


def test_every_shipped_color_is_known() -> None:
    words = set(re.findall(r"color=(\w+)", "".join(
        path.read_text(encoding="utf-8") for path in MAPS)))
    assert words - {"rainbow"} <= set(Palette.KNOWN)


def test_drone_colors_differ_and_avoid_failure_red() -> None:
    colors = [Palette().drone(i) for i in range(1, 26)]
    assert len(set(colors)) == 25
    for color in colors:
        hue, _, value = colorsys.rgb_to_hsv(*color)
        assert 0.07 <= hue <= 0.93 and value >= 0.8
