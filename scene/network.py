"""The landing pads, the links between them and the zone names."""

from collections import defaultdict

from panda3d.core import LineSegs, NodePath, TextNode, Vec3, Vec4

from ..layout import PAD_RADIUS, Point, flat_distance
from ..mapfile import Link, Zone, ZoneType
from ..palette import Palette
from ..show import ShowData
from .mesh import WHITE, Mesh, paint


class Network:
    """Everything the map file describes, standing in the world."""

    _STONE = Vec4(0.17, 0.19, 0.30, 1)
    _DECK = Vec4(0.24, 0.27, 0.40, 1)
    _PALE = Vec4(0.75, 0.8, 0.95, 1)
    _CROSS = Vec4(0.75, 0.2, 0.25, 1)
    _LINE = (0.25, 0.42, 0.75, 1)

    def __init__(
            self, parent: NodePath, data: ShowData, palette: Palette) -> None:
        """Build all pads, links and names."""
        self._data = data
        self._palette = palette
        self._root: NodePath = parent.attachNewNode("network")
        self._rainbows: list[NodePath] = []
        self.labels: dict[str, NodePath] = {}
        for zone in data.zones.zones.values():
            self._build_pad(zone, data.layout.pads[zone.name])
        self._build_links()

    def update(self, clock: float, flat: float) -> None:
        """Animate rainbow pads and place names for the current view."""
        for rainbow in self._rainbows:
            rainbow.setColorScale(paint(self._palette.rainbow(clock)))
        for label in self.labels.values():
            label.setPos(0, -4.4 * flat, 4.2 - 2.2 * flat)

    def _build_pad(self, zone: Zone, place: Point) -> None:
        """Raise one landing pad on its tower."""
        pad: NodePath = self._root.attachNewNode(f"pad-{zone.name}")
        pad.setPos(Vec3(*place))
        edge = PAD_RADIUS - 0.2
        solid = Mesh()
        solid.ring(0, 1.1, -place.z, -0.3, self._STONE, 24)
        solid.ring(0, edge, -0.35, 0, self._DECK)
        solid.attach(pad)
        look = self._palette.zone(zone.color)
        color = WHITE if look.rainbow else paint(
            look.color, 0.45 if zone.kind is ZoneType.BLOCKED else 1.0)
        shine = Mesh()
        shine.ring(edge, PAD_RADIUS, -0.25, 0.06, color)
        shine.ring(0.95, 1.1, 0.0, 0.03, color * 0.8)
        if zone.kind is ZoneType.RESTRICTED:
            shine.ring(1.6, 1.7, 0.0, 0.03, color)
        glow = shine.attach(
            pad, "rainbow" if look.rainbow else "rim", glowing=True)
        if look.rainbow:
            self._rainbows.append(glow)
        if look.pale_rim:
            rim = Mesh()
            rim.ring(PAD_RADIUS, PAD_RADIUS + 0.08, -0.1, 0.07, self._PALE)
            rim.attach(pad, "pale-rim", glowing=True)
        if zone.kind is ZoneType.BLOCKED:
            for heading in (45, 135):
                bar = Mesh()
                bar.box(Vec3(0, 0, 0.05), Vec3(4.2, 0.3, 0.04), self._CROSS)
                bar.attach(pad, "cross", glowing=True).setH(heading)
        self.labels[zone.name] = self._build_label(zone, pad)

    @staticmethod
    def _build_label(zone: Zone, pad: NodePath) -> NodePath:
        """Write the zone's name, its room and its kind."""
        words = zone.name
        if zone.capacity is not None and zone.capacity > 1:
            words += f"  x{zone.capacity}"
        if zone.kind is not ZoneType.NORMAL:
            words += f"\n{zone.kind.value}"
        text = TextNode("label")
        text.setText(words)
        text.setAlign(TextNode.ACenter)
        text.setTextColor(0.86, 0.9, 1.0, 1)
        text.setShadow(0.05, 0.05)
        text.setShadowColor(0, 0, 0, 0.8)
        label: NodePath = pad.attachNewNode(text)
        label.setBillboardPointEye()
        label.setLightOff()
        label.setFogOff()
        label.setDepthTest(False)
        label.setDepthWrite(False)
        label.setBin("fixed", 10)
        return label

    def _build_links(self) -> None:
        """Draw every link, thicker when it holds more drones."""
        groups: dict[int, list[Link]] = defaultdict(list)
        for link in self._data.zones.links:
            groups[min(2 + link.capacity, 6)].append(link)
        for thickness, links in groups.items():
            pen = LineSegs("links")
            pen.setThickness(thickness)
            pen.setColor(*self._LINE)
            for link in links:
                curve = self._data.layout.curve(link.first, link.second)
                edge = PAD_RADIUS - 0.05
                shown = [p for p in curve
                         if flat_distance(p, curve[0]) > edge
                         and flat_distance(p, curve[-1]) > edge]
                for draw, point in zip(
                        [pen.moveTo] + [pen.drawTo] * len(shown), shown):
                    draw(Vec3(*point))
            lines: NodePath = self._root.attachNewNode(pen.create())
            lines.setLightOff()
            lines.setFogOff()
