"""Lines that are built once and brought to life by a shader.

Every point of a line knows when the drone passes it. The shader compares
that with the current time, so nothing is rebuilt while the show plays.
"""

import math
from collections.abc import Sequence
from typing import Literal

from panda3d.core import (
    ColorBlendAttrib, Geom, GeomLinestrips, GeomNode, GeomVertexData,
    GeomVertexFormat, GeomVertexWriter, NodePath, Shader, Vec4,
)

from ..layout import Point
from ..palette import Color

VERTEX = """#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;
varying vec2 passing;   // when the drone is here, and how far it has flown
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    passing = p3d_MultiTexCoord0;
}
"""
TRAIL = """#version 120
uniform vec4 tint;
uniform vec4 moment;    // now, arrival, clock, strength of what lies beyond
varying vec2 passing;
void main() {
    float age = (moment.x - passing.x) / 0.72;
    if (age < 0.0 || age > 1.0) discard;
    gl_FragColor = vec4(tint.rgb * (1.0 - age) * (1.0 - age), 1.0);
}
"""
ROUTE = """#version 120
uniform vec4 tint;
uniform vec4 moment;
varying vec2 passing;
void main() {
    if (passing.x < moment.x) discard;
    float light = moment.w;
    if (passing.x <= moment.y) {
        float dash = fract((passing.y - moment.z * 7.0) / 2.4);
        light = dash < 0.55 ? 1.0 : moment.w;
    }
    if (light <= 0.0) discard;
    gl_FragColor = vec4(tint.rgb * light, 1.0);
}
"""


class TimedLine:
    """A drone's path, shown as a fading trail or as the route ahead."""

    def __init__(
            self, parent: NodePath, samples: Sequence[tuple[Point, float]],
            color: Color, style: Literal["trail", "route"]) -> None:
        """Build the line from places and the times they are passed."""
        data = GeomVertexData(
            style, GeomVertexFormat.getV3t2(), Geom.UHStatic)
        places = GeomVertexWriter(data, "vertex")
        passing = GeomVertexWriter(data, "texcoord")
        flown, before = 0.0, samples[0][0]
        for point, time in samples:
            flown += math.dist(before, point)
            places.addData3(*point)
            passing.addData2(time, flown)
            before = point
        node = GeomNode(style)
        if len(samples) > 1:    # a drone that never flies has no line
            strip = GeomLinestrips(Geom.UHStatic)
            strip.addConsecutiveVertices(0, len(samples))
            strip.closePrimitive()
            geom = Geom(data)
            geom.addPrimitive(strip)
            node.addGeom(geom)
        self._color = color
        self._path: NodePath = parent.attachNewNode(node)
        self._path.setShader(Shader.make(
            Shader.SL_GLSL, VERTEX, TRAIL if style == "trail" else ROUTE))
        self._path.setRenderModeThickness(4)
        self._path.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd))
        self._path.setDepthWrite(False)
        if style == "trail":
            self._path.setBin("fixed", 2)
        else:
            self._path.setBin("fixed", 4)
            self._path.setDepthTest(False)

    def update(self, now: float, arrival: float, clock: float,
               strength: float, full: bool) -> None:
        """Show the line as it looks now.

        Strength fades the whole line; full also shows, faintly, what
        lies beyond the arrival.
        """
        if strength < 0.03:
            self._path.hide()
            return
        self._path.show()
        red, green, blue = (part * strength for part in self._color)
        self._path.setShaderInput("tint", Vec4(red, green, blue, 1))
        self._path.setShaderInput(
            "moment", Vec4(now, arrival, clock, 0.22 if full else 0.0))
