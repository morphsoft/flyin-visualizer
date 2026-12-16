"""The sleeping city below and the sky above.

It is a background: muted colors, dim lights and slow motion, so that
nothing here competes with the drones.
"""

import math
import random
from typing import NamedTuple

from panda3d.core import Fog, LineSegs, NodePath, Vec3, Vec4

from ..layout import Point, flat_distance
from ..show import ShowData
from .mesh import WHITE, Mesh

HAZE = Vec4(0.110, 0.128, 0.175, 1)


class Tower(NamedTuple):
    """One building: its middle, its width and its height."""

    x: float
    y: float
    wide: float
    tall: float


class City:
    """Buildings, street traffic and rooftop lamps around one map."""

    _MARGIN = 100.0         # how far the city reaches past the map
    _STEP = 6.0             # distance between streets, at least
    _MOST = 2500            # buildings
    _CLEARANCE = 4.5        # free space around pads
    _LOOP = 60.0            # traffic repeats after this distance
    _WALL = Vec4(0.150, 0.165, 0.215, 1)
    _GROUND = Vec4(0.046, 0.051, 0.072, 1)
    _WARM = Vec4(0.62, 0.52, 0.38, 1)
    _COOL = Vec4(0.42, 0.49, 0.60, 1)
    _LAMP = Vec4(0.50, 0.27, 0.25, 1)
    _CAR = Vec4(0.40, 0.38, 0.34, 1)
    _SIDES = (Vec3(0, -1, 0), Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(-1, 0, 0))

    def __init__(self, parent: NodePath, data: ShowData, seed: int) -> None:
        """Build a city that fits the map; a seed always gives the same."""
        self._root: NodePath = parent.attachNewNode("city")
        self._data = data
        rng = random.Random(seed)
        self._measure()
        self._thinned = False
        planned = self._plan(rng)
        # the few that stay in low quality, and the rest
        self._groups = [planned[::3], [
            tower for index, tower in enumerate(planned) if index % 3]]
        self._extras: NodePath = self._root.attachNewNode("extras")
        self._lamps: list[NodePath] = []
        for towers, parent_node in zip(
                self._groups, (self._root, self._extras)):
            self._build_towers(towers, parent_node, rng)
        self._traffic: list[tuple[NodePath, Vec3]] = []
        self._build_traffic(rng)
        ground = Mesh()
        far = 8 * (self._high.x - self._low.x + self._high.y - self._low.y)
        ground.quad(Vec3(-far, -far, 0), Vec3(far, -far, 0),
                    Vec3(far, far, 0), Vec3(-far, far, 0), self._GROUND)
        ground.attach(self._root, "ground", glowing=True)

    @property
    def towers(self) -> list[Tower]:
        """Return every building that is standing."""
        return self._groups[0] + ([] if self._thinned else self._groups[1])

    @property
    def buildings(self) -> int:
        """Count the buildings."""
        return len(self.towers)

    def thin_out(self) -> None:
        """Keep a third of the buildings and stop the traffic."""
        self._thinned = True
        self._extras.hide()
        for cars, _ in self._traffic:
            cars.hide()

    def update(self, clock: float, flat: float) -> None:
        """Let the traffic crawl and the lamps breathe; fade for 2D."""
        self._root.setColorScale(WHITE * (1 - 0.5 * flat))
        for index, lamps in enumerate(self._lamps):
            breath = 0.75 + 0.25 * math.sin(clock * 0.9 + index * 2)
            lamps.setColorScale(WHITE * breath)
        if not self._thinned:
            for cars, pace in self._traffic:
                speed = pace.length()
                cars.setPos(pace / speed * (speed * clock % self._LOOP))

    # ------------------------------------------------------------ planning

    def _measure(self) -> None:
        """Find the space the map takes, with its links."""
        layout = self._data.layout
        self._links = [
            point for link in self._data.zones.links
            for point in layout.curve(link.first, link.second)]
        spots = [*layout.pads.values(), *self._links]
        self._low = Point(min(p.x for p in spots), min(p.y for p in spots),
                          layout.low.z)
        self._high = Point(max(p.x for p in spots), max(p.y for p in spots),
                           layout.high.z)
        wide = self._high.x - self._low.x + 2 * self._MARGIN
        deep = self._high.y - self._low.y + 2 * self._MARGIN
        self._step = max(self._STEP, math.sqrt(wide * deep / self._MOST))
        while (wide // self._step + 1) * (deep // self._step + 1) \
                > self._MOST:
            self._step *= 1.02
        self._columns = int(wide // self._step) + 1
        self._rows = int(deep // self._step) + 1

    def _plan(self, rng: random.Random) -> list[Tower]:
        """Choose a place and a size for every building."""
        towers = []
        step, pads = self._step, self._data.layout.pads.values()
        for column in range(self._columns):
            for row in range(self._rows):
                x, y = (edge - self._MARGIN + index * step
                        + step * rng.uniform(-0.07, 0.07)
                        for edge, index in ((self._low.x, column),
                                            (self._low.y, row)))
                wide = step * rng.uniform(0.45, 0.65)
                low = rng.uniform(1.0, 3.2)
                growth = rng.uniform(0.04, 0.2)
                spot = Point(x, y, 0)
                if rng.random() < 0.1 or any(
                        flat_distance(spot, pad) < self._CLEARANCE + wide / 2
                        for pad in pads):
                    continue
                away = max(self._low.x - x, x - self._high.x,
                           self._low.y - y, y - self._high.y, 0.0)
                towers.append(Tower(
                    x, y, wide, low + min(max(0.0, away - 6), 55) * growth))
        return towers

    # ------------------------------------------------------------ building

    def _build_towers(self, towers: list[Tower], parent: NodePath,
                      rng: random.Random) -> None:
        """Raise buildings with a few lit windows."""
        walls, windows, lamps = Mesh(), Mesh(), Mesh()
        for x, y, wide, tall in towers:
            shade = self._WALL * rng.uniform(0.85, 1.15)
            base = tall * (rng.uniform(0.7, 0.85) if rng.random() < 0.4
                           else 1.0)
            walls.box(Vec3(x, y, base / 2), Vec3(wide, wide, base), shade)
            if base < tall:
                walls.box(Vec3(x, y, (base + tall) / 2),
                          Vec3(wide * 0.6, wide * 0.6, tall - base), shade)
            self._light_windows(windows, rng, Tower(x, y, wide, base))
            if tall > 8 and rng.random() < 0.15:
                lamps.box(Vec3(x, y, tall + 0.15), Vec3(0.25, 0.25, 0.3),
                          self._LAMP)
        walls.attach(parent, "walls")
        windows.attach(parent, "windows", glowing=True)
        self._lamps.append(lamps.attach(parent, "lamps", glowing=True))

    def _light_windows(self, mesh: Mesh, rng: random.Random,
                       tower: Tower) -> None:
        """Light a few windows, all in one color per building."""
        tone = self._WARM if rng.random() < 0.55 else self._COOL
        half, share = tower.wide / 2 + 0.02, rng.uniform(0.02, 0.2)
        for level in range(int((tower.tall - 0.3) / 0.9)):
            for out in self._SIDES:
                for column in (-0.28, 0.0, 0.28):
                    if rng.random() > share:
                        continue
                    right = Vec3(-out.y, out.x, 0)
                    middle = Vec3(tower.x, tower.y, 0.55 + level * 0.9) \
                        + out * half + right * (column * tower.wide)
                    r, u = right * (tower.wide * 0.085), Vec3(0, 0, 0.2)
                    mesh.quad(middle - r - u, middle + r - u,
                              middle + r + u, middle - r + u,
                              tone * rng.uniform(0.5, 1.0))

    def _build_traffic(self, rng: random.Random) -> None:
        """Put a few cars on the streets, moving in four slow streams."""
        step, margin = self._step, self._MARGIN
        for along, lanes, start, length in (
                (Vec3(1, 0, 0), self._rows, self._low.x - margin,
                 self._columns * step),
                (Vec3(0, 1, 0), self._columns, self._low.y - margin,
                 self._rows * step)):
            across = Vec3(along.y, along.x, 0)
            first = (self._low.y if along.x else self._low.x) - margin
            for way in (1, -1):
                cars = Mesh()
                for lane in range(lanes):
                    side = first + (lane + 0.5) * step + way * 0.3
                    for spot in (rng.uniform(0, self._LOOP)
                                 for _ in range(2)):
                        place = start + spot - (way > 0) * self._LOOP
                        while place < start + length:
                            cars.box(along * place + across * side
                                     + Vec3(0, 0, 0.12),
                                     along * 0.6 + across * 0.16
                                     + Vec3(0, 0, 0.1), self._CAR)
                            place += self._LOOP
                self._traffic.append(
                    (cars.attach(self._root, "cars", glowing=True),
                     along * (way * rng.uniform(1.4, 2.2))))


class Sky:
    """A dim gradient, a few stars, a soft moon and distant haze."""

    _STARS = 260

    def __init__(self, parent: NodePath, data: ShowData, seed: int) -> None:
        """Build a sky large enough for the map."""
        rng = random.Random(seed)
        low, high = data.layout.low, data.layout.high
        self._size = math.dist(low, high)
        radius = 3 * (150 + self._size)
        root: NodePath = parent.attachNewNode("sky")
        root.setPos((low.x + high.x) / 2, (low.y + high.y) / 2, 0)
        self._build_dome(root, radius)
        self._build_stars(root, radius * 0.92, rng)
        moon = Mesh()
        moon.ring(0, radius * 0.03, 0, 0.1, Vec4(0.50, 0.53, 0.58, 1), 64)
        disc = moon.attach(root, "moon", glowing=True)
        disc.setPos(-radius * 0.42, radius * 0.7, radius * 0.27)
        disc.lookAt(0, 0, 0)
        disc.setP(disc.getP() - 90)
        root.setLightOff()
        root.setFogOff()
        self._fog = Fog("haze")
        self._fog.setColor(HAZE)
        parent.setFog(self._fog)

    def update(self, distance: float, flat: float) -> None:
        """Keep the map clear of the haze, however far the camera is."""
        self._fog.setLinearRange(
            distance + self._size * 0.6 + 2000 * flat,
            distance + self._size + 260 + 4000 * flat)

    @staticmethod
    def _build_dome(root: NodePath, radius: float) -> None:
        """Fade from the haze at the horizon to a darker sky."""
        dome, sides, rows = Mesh(), 40, 24
        for row in range(rows):
            low, high = (radius * (-0.04 + 0.7 * (k / rows) ** 1.5)
                         for k in (row, row + 1))
            tone = HAZE * (0.3 + 0.7 * (1 - row / rows) ** 3)
            for side in range(sides):
                u, v = (Vec3(math.cos(turn), math.sin(turn), 0) * radius
                        for turn in (2 * math.pi * k / sides
                                     for k in (side, side + 1)))
                floor, top = Vec3(0, 0, low), Vec3(0, 0, high)
                dome.quad(v + floor, u + floor, u + top, v + top, tone)
        dome.attach(root, "dome", glowing=True)

    def _build_stars(self, root: NodePath, radius: float,
                     rng: random.Random) -> None:
        """Sprinkle faint stars well above the horizon."""
        pen = LineSegs("stars")
        pen.setThickness(1.5)
        for _ in range(self._STARS):
            turn, z = rng.uniform(0, 2 * math.pi), rng.uniform(0.07, 0.55)
            side = math.sqrt(1 - z * z)
            spot = Vec3(math.cos(turn) * side, math.sin(turn) * side, z) \
                * radius
            pen.setColor(WHITE * rng.uniform(0.12, 0.42))
            pen.moveTo(spot)
            pen.drawTo(spot + Vec3(0, 0, radius * 0.002))
        root.attachNewNode(pen.create())
