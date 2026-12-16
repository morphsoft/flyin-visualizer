"""The drones themselves, with their trails, routes and markers."""

import math

from panda3d.core import (
    ColorBlendAttrib, NodePath, Vec3, Vec4,
)

from ..layout import PAD_RADIUS, Point
from ..palette import FAILURE, Color
from ..timeline import SAMPLES_PER_TURN, DronePath
from .camera import CameraRig
from .lines import TimedLine
from .mesh import WHITE, Mesh, paint
from .tags import Tag

DARK = Vec4(0.16, 0.18, 0.25, 1)
STEEL = Vec4(0.5, 0.54, 0.64, 1)


def apparent_size(rig: CameraRig, where: Point) -> float:
    """Return how much to enlarge something so it is seen from afar."""
    return min(max(1.0, rig.unit_at(where) * 0.04), 2.2 + rig.flat)


class HeadingTrack:
    """Which way a drone faces at any time, turning smoothly."""

    _REACH = 5      # samples looked at on each side to smooth a turn

    def __init__(self, path: DronePath) -> None:
        """Work out the heading at every sample of the path."""
        points = [point for point, _ in path.samples]
        ways: list[tuple[float, float] | None] = []
        for a, b in zip(points, points[1:]):
            step = math.hypot(b.x - a.x, b.y - a.y)
            ways.append(((b.x - a.x) / step, (b.y - a.y) / step)
                        if step > 0.02 else None)
        facing = next((way for way in ways if way), (0.0, 1.0))
        sums = [(0.0, 0.0)]
        for way in ways or [None]:
            facing = way or facing
            sums.append((sums[-1][0] + facing[0], sums[-1][1] + facing[1]))
        self._headings = []
        count = len(sums) - 1
        for index in range(count):
            low = max(0, index - self._REACH)
            high = min(count, index + self._REACH + 1)
            x, y = (sums[high][axis] - sums[low][axis] for axis in (0, 1))
            self._headings.append(math.degrees(math.atan2(-x, y)))

    def at(self, time: float) -> float:
        """Return the heading in degrees."""
        spot = min(max(time * SAMPLES_PER_TURN, 0.0),
                   len(self._headings) - 1.0)
        index = min(int(spot), max(len(self._headings) - 2, 0))
        here = self._headings[index]
        there = self._headings[min(index + 1, len(self._headings) - 1)]
        turn = (there - here + 180) % 360 - 180
        return here + turn * (spot - index)


class DroneView:
    """One drone in the world. What it shows depends only on the time."""

    def __init__(
            self, parent: NodePath, path: DronePath, color: Color) -> None:
        """Build the model, the lines and the markers."""
        self.path = path
        self._color = color
        self._headings = HeadingTrack(path)
        self.node: NodePath = parent.attachNewNode(f"drone-{path.drone}")
        self._rotors: list[NodePath] = []
        self._build_model()
        self._trail = TimedLine(parent, path.samples, color, "trail")
        self._route = TimedLine(parent, path.samples, color, "route")
        reach = PAD_RADIUS + 0.45 + path.drone % 3 * 0.3
        self.ring = self._build_ring(parent, reach)
        self._halo = self._build_ring(self.node, 1.5)
        self.tag = Tag(parent, f"D{path.drone}", color)

    def update(self, time: float, clock: float, rig: CameraRig,
               selected: bool) -> None:
        """Pose everything for one moment."""
        here = self.path.position(time)
        size, flat = apparent_size(rig, here), rig.flat
        self._pose(time, clock, here, size)
        worry = self._worry(time)
        if worry:
            self._panic(clock, worry)
        else:
            self.node.setColorScale(WHITE)
        gone = worry is not None and worry >= 1
        if gone:
            self.node.hide()
        else:
            self.node.show()
        flying = self.path.next_stop(time)
        shown = max(flat, 0.8 if selected else 0.0)
        self._trail.update(time, time, clock, 1.0, False)
        self._route.update(time, self.path.arrival_time(time), clock,
                           shown, selected)
        if selected:
            self._halo.show()
        else:
            self._halo.hide()
        if flying and shown > 0.03:
            beat = 1.06 + 0.08 * math.sin(clock * 5 + self.path.drone)
            self.ring.show()
            self.ring.setScale(beat * max(1.0, size * 0.75))
            self.ring.setColorScale(WHITE * shown)
        else:
            self.ring.hide()
        self.tag.recolor(FAILURE if worry else self._color)
        if gone or (shown <= 0.03 and not worry):
            self.tag.hide()
        else:
            self.tag.show(here, size, rig,
                          4 if selected else 2 if worry else
                          1 if flying else 0, 1.0 if worry else shown)

    def place_ring(self, pads: dict[str, Point], time: float) -> None:
        """Put the destination ring around the next stop."""
        stop = self.path.next_stop(time)
        if stop:
            self.ring.setPos(Vec3(*pads[stop]))

    def _worry(self, time: float) -> float | None:
        """Return how close the end is, from 0 to 1, or None if safe."""
        blast, panic = self.path.blast_time, self.path.panic_time
        if blast is None or panic is None or time < panic:
            return None
        return min((time - panic) / max(blast - panic, 0.01), 1.0)

    def _panic(self, clock: float, worry: float) -> None:
        """Shiver and blink red."""
        self.node.setPos(self.node.getPos() + Vec3(
            math.sin(clock * 61), math.sin(clock * 53),
            math.sin(clock * 47)) * (0.22 * worry))
        self.node.setR(math.sin(clock * 23) * 30 * worry)
        self.node.setColorScale(
            Vec4(1, 0.15, 0.15, 1) if math.sin(clock * 16) > 0 else WHITE)

    def _pose(self, time: float, clock: float, here: Point,
              size: float) -> None:
        """Place the model, lean it into its motion and spin the rotors."""
        soon = self.path.position(time + 0.02)
        speed = math.hypot(soon.x - here.x, soon.y - here.y) / 0.02
        bob = math.sin(clock * 2.4 + self.path.drone * 1.7) * 0.08
        self.node.setPos(here.x, here.y, here.z + bob)
        self.node.setHpr(
            self._headings.at(time), -min(speed * 1.2, 26),
            math.sin(clock * 1.7 + self.path.drone) * 2)
        self.node.setScale(size)
        for index, rotor in enumerate(self._rotors):
            rotor.setH(clock * (1500 if index % 2 else -1500))

    # ------------------------------------------------------------- building

    def _build_model(self) -> None:
        """Assemble body, arms, lights and rotors."""
        color = paint(self._color)
        frame: NodePath = self.node.attachNewNode("frame")
        body = Mesh()
        body.box(Vec3(0, 0, 0), Vec3(0.5, 0.8, 0.22), STEEL)
        body.attach(frame, "body")
        for heading in (45, 135):
            arm = Mesh()
            arm.box(Vec3(0, 0, 0.02), Vec3(1.7, 0.09, 0.08), DARK)
            arm.attach(frame, "arm").setH(heading)
        lights = Mesh()
        lights.box(Vec3(0, 0.41, 0), Vec3(0.34, 0.04, 0.09), color)
        lights.box(Vec3(0, 0, -0.13), Vec3(0.3, 0.55, 0.04), color)
        lights.box(Vec3(0, -0.05, 0.14), Vec3(0.38, 0.6, 0.12), color)
        lights.attach(frame, "lights", glowing=True)
        for x, y in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            place = Vec3(x * 0.6, y * 0.6, 0.12)
            rim = Mesh()
            rim.ring(0.33, 0.42, -0.03, 0.03, color, 24)
            rim.attach(frame, "rim", glowing=True).setPos(place)
            blades = Mesh()
            blades.box(Vec3(0, 0, 0), Vec3(0.68, 0.07, 0.02), STEEL)
            rotor = blades.attach(self.node, "blades")
            rotor.setPos(place)
            self._rotors.append(rotor)
        frame.flattenStrong()   # everything that never moves on its own

    def _build_ring(self, parent: NodePath, radius: float) -> NodePath:
        """Make a thin glowing ring."""
        mesh = Mesh()
        mesh.ring(radius, radius + 0.22, 0.1, 0.14, paint(self._color), 40)
        ring = mesh.attach(parent, "ring", glowing=True)
        ring.setFogOff()
        ring.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd))
        ring.setDepthWrite(False)
        ring.setBin("fixed", 3)
        return ring
