"""Builds every solid shape of the show from colored faces."""

import math

from panda3d.core import (
    Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
    GeomVertexWriter, NodePath, Vec3, Vec4,
)

from ..palette import Color

WHITE = Vec4(1, 1, 1, 1)


def paint(color: Color, strength: float = 1.0) -> Vec4:
    """Turn a color into what Panda3D wants, dimmed if asked."""
    return Vec4(color[0] * strength, color[1] * strength,
                color[2] * strength, 1)


class Mesh:
    """Collects faces, then becomes a single node in the world."""

    def __init__(self) -> None:
        """Start empty."""
        self._data = GeomVertexData(
            "mesh", GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
        self._vertex = GeomVertexWriter(self._data, "vertex")
        self._normal = GeomVertexWriter(self._data, "normal")
        self._color = GeomVertexWriter(self._data, "color")
        self._faces = GeomTriangles(Geom.UHStatic)
        self._count = 0

    def quad(self, a: Vec3, b: Vec3, c: Vec3, d: Vec3, color: Vec4) -> None:
        """Add a four-cornered face, counter-clockwise seen from outside."""
        normal = (b - a).cross(c - a)
        normal.normalize()
        for corner in (a, b, c, d):
            self._vertex.addData3(corner)
            self._normal.addData3(normal)
            self._color.addData4(color)
        first = self._count
        self._faces.addVertices(first, first + 1, first + 2)
        self._faces.addVertices(first, first + 2, first + 3)
        self._count += 4

    def box(self, center: Vec3, size: Vec3, color: Vec4) -> None:
        """Add a box, without its underside."""
        x, y, z = size.x / 2, size.y / 2, size.z / 2
        p = [center + Vec3(sx * x, sy * y, sz * z)
             for sz in (-1, 1)
             for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for a, b, c, d in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6),
                           (3, 0, 4, 7), (4, 5, 6, 7)):
            self.quad(p[a], p[b], p[c], p[d], color)

    def ring(self, inner: float, outer: float, low: float, high: float,
             color: Vec4, sides: int = 48) -> None:
        """Add a ring around the z axis; inner 0 makes a solid disc."""
        for side in range(sides):
            u, v = (Vec3(math.cos(turn), math.sin(turn), 0) for turn in
                    (2 * math.pi * k / sides for k in (side, side + 1)))
            down, up = Vec3(0, 0, low), Vec3(0, 0, high)
            self.quad(u * outer + down, v * outer + down,
                      v * outer + up, u * outer + up, color)
            self.quad(u * inner + up, u * outer + up,
                      v * outer + up, v * inner + up, color)
            if inner:
                self.quad(v * inner + down, u * inner + down,
                          u * inner + up, v * inner + up, color)

    def attach(self, parent: NodePath, name: str = "mesh",
               glowing: bool = False) -> NodePath:
        """Hang the finished shape under a node. Glowing ignores lights."""
        geom = Geom(self._data)
        geom.addPrimitive(self._faces)
        node = GeomNode(name)
        node.addGeom(geom)
        path: NodePath = parent.attachNewNode(node)
        if glowing:
            path.setLightOff()
        return path
