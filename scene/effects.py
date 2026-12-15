"""Explosions, wrecks, landing ripples and the jolt of an impact.

The look of every effect in the world depends only on the time, so the
show can be rewound. Only the jolt of the camera lives in real time.
"""

import math
import random
from bisect import bisect_right
from collections.abc import Sequence

from panda3d.core import (
    ColorBlendAttrib, Geom, GeomNode, GeomTriangles, GeomVertexArrayFormat,
    GeomVertexData, GeomVertexFormat, GeomVertexWriter, NodePath,
    OmniBoundingVolume, Shader, Vec3, Vec4,
)

from ..layout import Point
from ..palette import FAILURE, Color
from ..timeline import TURN_SECONDS, DronePath, Timeline
from .camera import CameraRig
from .drones import apparent_size
from .mesh import WHITE, Mesh, paint
from .tags import Tag

BURST_VERTEX = """#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float age;      // seconds since the blast
attribute vec4 p3d_Vertex;
attribute vec3 way;     // where this cube flies
attribute vec4 traits;  // kind, size, life, delay
varying vec3 tint;

vec3 fire(float part) {
    vec3 color = mix(vec3(1.0, 0.97, 0.85), vec3(1.0, 0.8, 0.25),
                     clamp(part / 0.15, 0.0, 1.0));
    color = mix(color, vec3(1.0, 0.35, 0.08),
                clamp((part - 0.15) / 0.3, 0.0, 1.0));
    color = mix(color, vec3(0.45, 0.07, 0.05),
                clamp((part - 0.45) / 0.35, 0.0, 1.0));
    return mix(color, vec3(0.07, 0.05, 0.08),
               clamp((part - 0.8) / 0.2, 0.0, 1.0));
}

vec3 tumble(vec3 p, float turn) {
    float c = cos(turn), s = sin(turn);
    p = vec3(c * p.x - s * p.y, s * p.x + c * p.y, p.z);
    return vec3(p.x, c * p.y - s * p.z, s * p.y + c * p.z);
}

void main() {
    float part = (age - traits.w) / traits.z;
    float size = 0.0, turn = 0.0;
    vec3 place = vec3(0.0);
    tint = vec3(1.0);
    if (part >= 0.0 && part < 1.0) {
        if (traits.x < 0.5) {           // a spark
            place = way * (1.0 - exp(-2.6 * age)) / 2.6
                    - vec3(0.0, 0.0, 2.6 * age * age);
            size = traits.y * (1.0 - part * part);
            turn = age * 7.0;
            tint = fire(part);
        } else if (traits.x < 1.5) {    // smoke
            place = way * part * 2.6;
            size = traits.y * sin(3.14159 * pow(part, 0.6));
            turn = part * 1.6;
            tint = vec3(0.16, 0.14, 0.19) * (0.75 + 0.5 * p3d_Vertex.z);
        } else {                        // the white-hot core
            size = traits.y * (1.0 - part);
            turn = age * 12.0;
        }
    }
    vec3 corner = tumble(p3d_Vertex.xyz, turn) * size;
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(place + corner, 1.0);
}
"""
BURST_FRAGMENT = """#version 120
varying vec3 tint;
void main() { gl_FragColor = vec4(tint, 1.0); }
"""
BLAST_SECONDS = 3.0
CUBE = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
        (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))


class Burst:
    """Builds the cubes of an explosion, moved by the graphics card."""

    _SPARK, _SMOKE, _CORE = 0.0, 1.0, 2.0

    def __init__(self) -> None:
        """Throw the dice once; every explosion shares the result."""
        columns = GeomVertexArrayFormat()
        columns.addColumn("vertex", 3, Geom.NTFloat32, Geom.CPoint)
        columns.addColumn("way", 3, Geom.NTFloat32, Geom.CVector)
        columns.addColumn("traits", 4, Geom.NTFloat32, Geom.COther)
        shape = GeomVertexFormat()
        shape.addArray(columns)
        self._data = GeomVertexData(
            "burst", GeomVertexFormat.registerFormat(shape), Geom.UHStatic)
        self._vertex = GeomVertexWriter(self._data, "vertex")
        self._way = GeomVertexWriter(self._data, "way")
        self._traits = GeomVertexWriter(self._data, "traits")
        self._faces = GeomTriangles(Geom.UHStatic)
        self._count = 0
        rng = random.Random(42)
        for _ in range(60):
            way = Vec3(rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0.35, 1))
            way.normalize()
            self._cube(way * rng.uniform(5, 20), Vec4(
                self._SPARK, rng.uniform(0.2, 0.5), rng.uniform(0.6, 1.7), 0))
        for _ in range(18):
            drift = Vec3(rng.uniform(-1, 1), rng.uniform(-1, 1),
                         rng.uniform(0.8, 2.6))
            self._cube(drift, Vec4(self._SMOKE, rng.uniform(0.7, 1.3),
                                   2.4, 0.1 + rng.uniform(0, 0.5)))
        self._cube(Vec3(0, 0, 0), Vec4(self._CORE, 3.4, 0.28, 0))

    def attach(self, parent: NodePath) -> NodePath:
        """Hang one explosion under a node."""
        geom = Geom(self._data)
        geom.addPrimitive(self._faces)
        node = GeomNode("burst")
        node.addGeom(geom)
        node.setBounds(OmniBoundingVolume())    # the shader moves it
        node.setFinal(True)
        path: NodePath = parent.attachNewNode(node)
        path.setShader(Shader.make(
            Shader.SL_GLSL, BURST_VERTEX, BURST_FRAGMENT))
        path.setShaderInput("age", 0.0)
        return path

    def _cube(self, way: Vec3, traits: Vec4) -> None:
        """Add one small cube."""
        for face in CUBE:
            for corner in face:
                self._vertex.addData3((corner & 1) - 0.5,
                                      (corner >> 1 & 1) - 0.5,
                                      (corner >> 2) - 0.5)
                self._way.addData3(way)
                self._traits.addData4(traits)
            first = self._count
            self._faces.addVertices(first, first + 2, first + 1)
            self._faces.addVertices(first, first + 3, first + 2)
            self._count += 4


class Explosion:
    """One reusable blast: the burst and its shockwave."""

    def __init__(self, parent: NodePath, burst: Burst) -> None:
        """Prepare a hidden explosion."""
        self._root: NodePath = parent.attachNewNode("explosion")
        self._root.setFogOff()
        self._root.setTwoSided(True)
        self._burst = burst.attach(self._root)
        mesh = Mesh()
        mesh.ring(0.86, 1.0, -0.02, 0.02, Vec4(1, 0.7, 0.4, 1), 56)
        self._shock = mesh.attach(self._root, "shock", glowing=True)
        self._shock.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd))
        self._shock.setDepthWrite(False)
        self._shock.setBin("fixed", 6)
        self._root.hide()

    def show(self, where: Point, age: float, size: float, seed: int) -> None:
        """Show the blast as it looks some seconds after it went off."""
        self._root.show()
        self._root.setPos(Vec3(*where))
        self._root.setScale(size)
        self._root.setH(seed * 137)
        self._burst.setShaderInput("age", age)
        if age < 0.8:
            self._shock.show()
            self._shock.setScale(1 + 13 * (1 - math.exp(-4 * age)))
            self._shock.setColorScale(WHITE * (1 - age / 0.8))
        else:
            self._shock.hide()

    def hide(self) -> None:
        """Put the explosion away."""
        self._root.hide()


class BlastPool:
    """Shows the latest explosions with a fixed number of models."""

    def __init__(self, parent: NodePath, timeline: Timeline,
                 size: int = 12) -> None:
        """Prepare the models and list all blasts in order."""
        self._blasts = sorted(
            (path.blast_time, path.drone, path.position(path.blast_time))
            for path in timeline.paths.values()
            if path.blast_time is not None)
        self._times = [blast[0] for blast in self._blasts]
        self._models: list[Explosion] = []
        if self._blasts:
            burst = Burst()
            self._models = [Explosion(parent, burst)
                            for _ in range(min(size, len(self._blasts)))]
        self.active = 0

    def update(self, time: float, rig: CameraRig) -> None:
        """Show the blasts of the last few seconds."""
        last = bisect_right(self._times, time)
        first = bisect_right(self._times, time - BLAST_SECONDS / TURN_SECONDS)
        recent = self._blasts[max(first, last - len(self._models)):last]
        self.active = len(recent)
        for model, (moment, drone, where) in zip(self._models, recent):
            model.show(where, (time - moment) * TURN_SECONDS,
                       apparent_size(rig, where), drone)
        for model in self._models[self.active:]:
            model.hide()


class Wreck:
    """What remains of a lost drone: a red cross and its name."""

    _DELAY = 0.5        # seconds until the smoke lets it show

    def __init__(self, parent: NodePath, path: DronePath,
                 blast_time: float) -> None:
        """Prepare the hidden marker."""
        self._time = blast_time
        self._where = path.position(blast_time)
        mesh = Mesh()
        mesh.ring(0, 0.3, -0.04, 0.05, paint(FAILURE), 8)
        self.node = mesh.attach(parent, "wreck", glowing=True)
        for heading in (45, 135):
            bar = Mesh()
            bar.box(Vec3(0, 0, 0), Vec3(3.4, 0.34, 0.08), paint(FAILURE))
            bar.attach(self.node, "bar", glowing=True).setH(heading)
        self.node.setFogOff()
        self.node.flattenStrong()
        self.node.setPos(Vec3(*self._where) - Vec3(0, 0, 0.7))
        self.node.hide()
        self.tag = Tag(parent, f"D{path.drone} LOST", FAILURE)

    def update(self, time: float, clock: float, rig: CameraRig) -> None:
        """Show the marker once the drone is gone."""
        age = (time - self._time) * TURN_SECONDS
        if age < 0:
            self.node.hide()
            self.tag.hide()
            return
        size = apparent_size(rig, self._where)
        self.tag.show(self._where, size, rig, 3)
        if age <= self._DELAY:
            self.node.hide()
            return
        self.node.show()
        self.node.setScale(size * min((age - self._DELAY) * 5 + 0.01, 1))
        glow = 0.8 + 0.2 * math.sin(clock * 4)
        self.node.setColorScale(glow, glow, glow, 1)


class Ripple:
    """A ring that spreads over a pad when a drone lands."""

    _TURNS = 0.55

    def __init__(self, parent: NodePath, path: DronePath,
                 pads: dict[str, Point], color: Color) -> None:
        """Prepare the hidden ring."""
        self._times = [moment for moment, _ in path.landings]
        self._places: Sequence[Point] = [
            pads[zone] for _, zone in path.landings]
        mesh = Mesh()
        mesh.ring(0.93, 1.0, 0.08, 0.1, paint(color))
        self.node = mesh.attach(parent, "ripple", glowing=True)
        self.node.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd))
        self.node.setDepthWrite(False)
        self.node.setBin("fixed", 4)
        self.node.hide()

    def update(self, time: float) -> None:
        """Spread the ring of the latest landing."""
        latest = bisect_right(self._times, time) - 1
        since = (time - self._times[latest]) / self._TURNS \
            if latest >= 0 else 1.0
        if since >= 1:
            self.node.hide()
            return
        self.node.show()
        self.node.setPos(Vec3(*self._places[latest]))
        self.node.setScale(2.4 + 4 * since, 2.4 + 4 * since, 1)
        self.node.setColorScale(WHITE * (1 - since) ** 2)


class Impact:
    """How strongly the viewer feels a hit right now."""

    _FLASH = 0.45
    _CALM = 0.5         # seconds between flashes, for sensitive eyes

    def __init__(self, reduced: bool) -> None:
        """Start calm; a reduced impact stays calm."""
        self._reduced = reduced
        self._wait = 0.0
        self.shake = 0.0
        self.glare = 0.0

    def hit(self, strength: float) -> None:
        """Feel a hit: 1 is an explosion, small values only bump."""
        if self._reduced:
            return
        self.shake = max(self.shake, strength)
        if strength >= 1 and self._wait <= 0:
            self.glare, self._wait = self._FLASH, self._CALM

    def update(self, seconds: float) -> None:
        """Calm down again."""
        self.shake = max(0.0, self.shake - seconds * 0.8)
        self.glare = max(0.0, self.glare - seconds * 1.6)
        self._wait = max(0.0, self._wait - seconds)
