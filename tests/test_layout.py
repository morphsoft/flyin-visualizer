"""Tests for placing zones and routing links."""

from pathlib import Path

import pytest

from ..layout import Layout, flat_distance
from ..mapfile import MapParser
from .helpers import MAPS, PDF_MAP


def layout_of(*spots: tuple[int, int]) -> Layout:
    """Lay out a map with zones at the given coordinates."""
    kinds = ["start_hub", "end_hub"] + ["hub"] * (len(spots) - 2)
    lines = [f"{kind}: z{i} {x} {y}"
             for i, (kind, (x, y)) in enumerate(zip(kinds, spots))]
    return Layout(MapParser().parse_text("\n".join(["nb_drones: 1", *lines])))


def closest(layout: Layout) -> float:
    pads = list(layout.pads.values())
    return min(flat_distance(a, b)
               for i, a in enumerate(pads) for b in pads[i + 1:])


@pytest.mark.parametrize("path", MAPS, ids=lambda p: p.stem)
def test_shipped_maps_are_spaced_and_links_avoid_pads(path: Path) -> None:
    zones = MapParser().parse_file(path)
    layout = Layout(zones)
    assert closest(layout) == pytest.approx(12.0)
    for link in zones.links:
        for point in layout.curve(link.first, link.second):
            for name, pad in layout.pads.items():
                if name not in (link.first, link.second):
                    assert flat_distance(point, pad) >= 2.9


def test_pdf_link_bends_around_tunnel() -> None:
    layout = Layout(MapParser().parse_text(PDF_MAP))
    curve = layout.curve("roof2", "goal")
    assert min(flat_distance(p, layout.pads["tunnelB"]) for p in curve) >= 2.9
    assert curve[0] == layout.pads["roof2"]
    assert layout.curve("goal", "roof2") == curve[::-1]


def test_up_is_up_and_long_gaps_shrink() -> None:
    layout = layout_of((0, 0), (1, 0), (1000, 5))
    xs = sorted(p.x for p in layout.pads.values())
    assert xs[1] - xs[0] == pytest.approx(12)
    assert xs[2] - xs[1] == pytest.approx(72)
    assert layout.high.y > layout.low.y


def test_zones_on_the_same_spot_fan_out() -> None:
    assert closest(layout_of((0, 0), (0, 0), (0, 0), (1, 0))) \
        == pytest.approx(12.0)


def test_two_shared_spots_side_by_side_never_touch() -> None:
    layout = layout_of((0, 0), (0, 0), (1, 0), (1, 0))
    assert closest(layout) == pytest.approx(12.0)
    assert layout.high.x - layout.low.x < 200
