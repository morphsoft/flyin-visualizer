"""One camera that can orbit, fly up into a flat 2D view, or ride along."""

import math
from typing import Literal, NamedTuple

from direct.showbase.ShowBase import ShowBase
from panda3d.core import NodePath, Point2, Vec3

from ..layout import Layout, Point

Mode = Literal["orbit", "top", "ride"]
WIDE, NARROW = 55.0, 6.0    # lens angles for 3D and for 2D


class View(NamedTuple):
    """A camera shot. Width is half of what is visible at the center."""

    center: Vec3
    heading: float
    pitch: float
    width: float
    lens: float


class CameraRig:
    """Glides between shots.

    The 2D view is this same camera very far away with a very narrow
    lens: that removes perspective and lets it fly there smoothly.
    """

    _HEADINGS = (-30.0, -15.0, 15.0, 30.0, 45.0, -45.0)
    _MARGIN = (0.9, 0.7)            # share of the screen the map may fill
    _ZOOM = (0.12, 1.6)
    _NAME_ROOM = 6.0                # space kept above pads for their names

    def __init__(self, base: ShowBase, layout: Layout) -> None:
        """Start with the whole map in the orbit view."""
        self._base = base
        self._layout = layout
        self._middle = Vec3((layout.low.x + layout.high.x) / 2,
                            (layout.low.y + layout.high.y) / 2, 8)
        self._reach = 150 + math.dist(layout.low, layout.high)
        self.mode: Mode = "orbit"
        self._aspect = 0.0
        self._fit = {"orbit": 1.0, "top": 1.0, "ride": 4.6}
        self._zooms = {"orbit": 1.0, "top": 1.0, "ride": 1.0}
        self._heading, self._pitch = 0.0, 30.0
        self._pan = Vec3(0, 0, 0)
        self._target: NodePath | None = None
        self._refit(choose_heading=True)
        self._view = self._wanted()
        self._apply()

    # ------------------------------------------------------------- reading

    @property
    def flat(self) -> float:
        """Return 0 in 3D, 1 in 2D and values between while flying."""
        part = math.log(WIDE / self._view.lens) / math.log(WIDE / NARROW)
        return min(max(part, 0.0), 1.0)

    @property
    def center(self) -> Point:
        """Return the point the camera looks at."""
        spot = self._view.center
        return Point(spot.x, spot.y, spot.z)

    @property
    def width(self) -> float:
        """Return half the visible width around the center."""
        return self._view.width

    @property
    def aspect(self) -> float:
        """Return the window's width divided by its height."""
        return float(self._base.getAspectRatio())

    def on_screen(self, point: Point) -> tuple[float, float] | None:
        """Find a point on screen, from -1 to 1, or None if out of view."""
        base, spot = self._base, Point2()
        near = base.cam.getRelativePoint(base.render, Vec3(*point))
        if not base.camLens.project(near, spot):
            return None
        return float(spot.x), float(spot.y)

    def unit_at(self, point: Point) -> float:
        """Return how many world units half the screen's height spans."""
        away = (self._base.camera.getPos(self._base.render)
                - Vec3(*point)).length()
        half = math.tan(math.radians(self._view.lens / 2))
        return float(away * half / self.aspect)

    # ------------------------------------------------------------- steering

    def toggle_top(self) -> None:
        """Switch between the 2D view and the orbit."""
        self.mode = "orbit" if self.mode == "top" else "top"

    def orbit(self) -> None:
        """Go to the orbit view."""
        self.mode = "orbit"

    def ride(self) -> None:
        """Follow the target given to update."""
        self.mode = "ride"

    def zoom(self, factor: float) -> None:
        """Move closer (below 1) or further (above 1), within limits."""
        low, high = self._ZOOM
        self._zooms[self.mode] = min(
            max(self._zooms[self.mode] * factor, low), high)

    def rotate(self, dx: float, dy: float) -> None:
        """Turn around the map; the other views do not rotate."""
        if self.mode == "orbit":
            self._heading -= dx * 120
            self._pitch = min(max(self._pitch - dy * 70, 4.0), 88.0)

    def pan(self, right: float, up: float, seconds: float) -> None:
        """Slide over the map, never past its edge."""
        if self.mode == "ride":
            return
        turn = math.radians(self._view.heading)
        ahead = Vec3(-math.sin(turn), math.cos(turn), 0)
        side = Vec3(ahead.y, -ahead.x, 0)
        self._pan += (side * right + ahead * up) \
            * (self._view.width * 0.9 * seconds)
        low, high = self._layout.low, self._layout.high
        reach_x, reach_y = (high.x - low.x) / 2, (high.y - low.y) / 2
        self._pan = Vec3(min(max(self._pan.x, -reach_x), reach_x),
                         min(max(self._pan.y, -reach_y), reach_y), 0)

    def update(self, seconds: float, target: NodePath | None) -> None:
        """Glide towards the wanted shot."""
        self._target = target
        if abs(self.aspect - self._aspect) > 0.001:
            self._refit()
        goal, now = self._wanted(), self._view
        pace = 7.0 if self.mode == "ride" else 4.5
        blend = 1 - math.exp(-min(seconds, 0.1) * pace)
        turn = (goal.heading - now.heading + 180) % 360 - 180
        self._view = View(
            now.center + (goal.center - now.center) * blend,
            now.heading + turn * blend,
            now.pitch + (goal.pitch - now.pitch) * blend,
            now.width * (goal.width / now.width) ** blend,
            now.lens * (goal.lens / now.lens) ** blend)
        self._apply()

    def settle(self) -> None:
        """Finish the current flight at once."""
        self._view = self._wanted()
        self._apply()

    def rattle(self, strength: float, clock: float) -> None:
        """Shake the current shot; the next update undoes it."""
        if strength <= 0:
            return
        camera, force = self._base.camera, strength ** 2
        size = force * self._view.width * 0.03
        camera.setPos(camera, Vec3(
            math.sin(clock * 71) + math.sin(clock * 43), 0,
            math.sin(clock * 67) + math.sin(clock * 37)) * size)
        camera.setR(math.sin(clock * 59) * 2.5 * force)

    # ------------------------------------------------------------- the math

    def _wanted(self) -> View:
        """Describe the shot the current mode asks for."""
        width = self._fit[self.mode] * self._zooms[self.mode]
        if self.mode == "top":
            return View(self._middle + self._pan, 0, 90, width, NARROW)
        if self.mode == "ride" and self._target:
            node, world = self._target, self._base.render
            heading = float(node.getH(world))
            turn = math.radians(heading)
            ahead = Vec3(-math.sin(turn), math.cos(turn), 0)
            return View(Vec3(node.getPos(world)) + ahead * 2
                        + Vec3(0, 0, 0.1), heading, 7, width, WIDE)
        return View(self._middle + self._pan, self._heading, self._pitch,
                    self._fit["orbit"] * self._zooms["orbit"], WIDE)

    def _apply(self) -> None:
        """Move the real camera to the current view."""
        base, view = self._base, self._view
        away = view.width / math.tan(math.radians(view.lens / 2))
        h, p = math.radians(view.heading), math.radians(view.pitch)
        base.camera.setPos(view.center + Vec3(
            math.sin(h) * math.cos(p), -math.cos(h) * math.cos(p),
            math.sin(p)) * away)
        base.camera.setHpr(view.heading, -view.pitch, 0)
        base.camLens.setFov(view.lens)
        base.camLens.setNearFar(
            max(0.2, away - self._reach), away + self._reach * 4)

    def _refit(self, choose_heading: bool = False) -> None:
        """Work out how wide each view must be to show the whole map."""
        self._aspect = self.aspect
        self._fit["top"] = self._width_for(0, 90, NARROW)
        if choose_heading:
            self._heading = min(self._HEADINGS, key=lambda heading:
                                self._width_for(heading, 30, WIDE))
        self._fit["orbit"] = self._width_for(self._heading, 30, WIDE)

    def _width_for(self, heading: float, pitch: float, lens: float) -> float:
        """Find the smallest width that keeps every pad on screen."""
        low, high = 1.0, 20.0 * self._reach
        for _ in range(40):
            middle = (low + high) / 2
            if self._shows_all(heading, pitch, lens, middle):
                high = middle
            else:
                low = middle
        return high

    def _shows_all(self, heading: float, pitch: float, lens: float,
                   width: float) -> bool:
        """Tell whether a shot of the map's middle contains every pad."""
        h, p = math.radians(heading), math.radians(pitch)
        right = Vec3(math.cos(h), math.sin(h), 0)
        back = Vec3(math.sin(h) * math.cos(p), -math.cos(h) * math.cos(p),
                    math.sin(p))
        up = back.cross(right)
        half = math.tan(math.radians(lens / 2))
        for pad in self._layout.pads.values():
            for rise in (0.0, self._NAME_ROOM):
                spot = Vec3(*pad) + up * rise - self._middle
                depth = (width / half - spot.dot(back)) * half
                if depth <= 0 \
                        or abs(spot.dot(right)) + 3 > depth * self._MARGIN[0] \
                        or abs(spot.dot(up)) + 3 \
                        > depth / self._aspect * self._MARGIN[1]:
                    return False
        return True
