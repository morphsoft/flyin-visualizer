"""Decides where zones stand in the world and how links run between them."""

import math
from collections import defaultdict
from collections.abc import Sequence
from typing import NamedTuple

from .mapfile import ZoneMap, ZoneType

CLOSEST = 12.0      # distance between the two nearest pads
LONGEST_GAP = 6.0   # longer empty gaps are shortened to this many steps
CLEARANCE = 2.9     # how far links stay from pads they don't belong to
PAD_RADIUS = 2.5
HEIGHTS = {
    ZoneType.NORMAL: 8.0,
    ZoneType.RESTRICTED: 12.5,
    ZoneType.PRIORITY: 6.5,
    ZoneType.BLOCKED: 4.0,
}


class Point(NamedTuple):
    """A place in the world; z points up."""

    x: float
    y: float
    z: float


def flat_distance(a: Point, b: Point) -> float:
    """Measure the distance seen from above, ignoring height."""
    return math.hypot(a.x - b.x, a.y - b.y)


class Layout:
    """Pad positions and link curves for one map."""

    _STEPS = 40
    _BENDS = (0, *(sign * size for size in range(1, 31) for sign in (1, -1)))

    def __init__(self, zones: ZoneMap) -> None:
        """Place every zone of the map."""
        names = list(zones.zones)
        spots = [(float(z.x), float(z.y)) for z in zones.zones.values()]
        step = self._closest(spots) or 1.0
        xs = self._shorten([x for x, _ in spots], step * LONGEST_GAP)
        ys = self._shorten([y for _, y in spots], step * LONGEST_GAP)
        spots = self._fan_out(list(zip(xs, ys)), step * 0.35)
        scale = CLOSEST / (self._closest(spots) or 1.0)
        self.pads: dict[str, Point] = {
            name: Point(x * scale, y * scale, HEIGHTS[zones.zones[name].kind])
            for name, (x, y) in zip(names, spots)}
        pads = self.pads.values()
        self.low = Point(min(p.x for p in pads), min(p.y for p in pads),
                         min(p.z for p in pads))
        self.high = Point(max(p.x for p in pads), max(p.y for p in pads),
                          max(p.z for p in pads))
        self._curves: dict[tuple[str, str], tuple[Point, ...]] = {}

    def curve(self, origin: str, target: str) -> tuple[Point, ...]:
        """Return the points of a link, bending around other pads."""
        first, last = sorted((origin, target))
        if (first, last) not in self._curves:
            self._curves[first, last] = self._route(first, last)
        points = self._curves[first, last]
        return points if origin == first else points[::-1]

    # ------------------------------------------------------------- placing

    @staticmethod
    def _closest(spots: Sequence[tuple[float, float]]) -> float:
        """Return the smallest distance above zero, or 0 if there is none."""
        distances = (math.dist(a, b) for i, a in enumerate(spots)
                     for b in spots[i + 1:] if a != b)
        return min(distances, default=0.0)

    @staticmethod
    def _shorten(values: list[float], longest: float) -> list[float]:
        """Close long empty gaps while keeping the order."""
        ordered = sorted(set(values))
        moved = {ordered[0]: ordered[0]}
        for before, after in zip(ordered, ordered[1:]):
            moved[after] = moved[before] + min(after - before, longest)
        return [moved[value] for value in values]

    @staticmethod
    def _fan_out(spots: list[tuple[float, float]],
                 radius: float) -> list[tuple[float, float]]:
        """Arrange zones that share one spot in a circle around it."""
        sharing: dict[tuple[float, float], list[int]] = defaultdict(list)
        for index, spot in enumerate(spots):
            sharing[spot].append(index)
        placed = list(spots)
        for (x, y), group in sharing.items():
            if len(group) == 1:
                continue
            for turn, index in enumerate(group):
                angle = 2 * math.pi * turn / len(group)
                placed[index] = (x + radius * math.cos(angle),
                                 y + radius * math.sin(angle))
        return placed

    # ------------------------------------------------------------- routing

    def _route(self, first: str, last: str) -> tuple[Point, ...]:
        """Try gentle bends first; keep the first one that is clear."""
        a, b = self.pads[first], self.pads[last]
        length = flat_distance(a, b)
        side = ((a.y - b.y) / length, (b.x - a.x) / length)
        others = [pad for name, pad in self.pads.items()
                  if name not in (first, last)]
        best: tuple[Point, ...] = ()
        widest = -1.0
        for bend in self._BENDS:
            points = self._bow(a, b, side, float(bend))
            room = min((flat_distance(point, other)
                        for point in points for other in others),
                       default=math.inf)
            if room >= CLEARANCE:
                return points
            if room > widest:
                best, widest = points, room
        return best

    def _bow(self, a: Point, b: Point, side: tuple[float, float],
             bend: float) -> tuple[Point, ...]:
        """Draw an arc from a to b, pushed sideways by the bend."""
        points = []
        for step in range(self._STEPS + 1):
            part = step / self._STEPS
            push = 2 * part * (1 - part) * bend
            points.append(Point(
                a.x + (b.x - a.x) * part + side[0] * push,
                a.y + (b.y - a.y) * part + side[1] * push,
                a.z + (b.z - a.z) * part))
        points[-1] = b
        return tuple(points)
