"""Floating names for drones and wrecks."""

from collections.abc import Iterable

from panda3d.core import NodePath, TextNode, TransparencyAttrib, Vec3

from ..labels import LabelBox, pick_labels
from ..layout import Point
from ..palette import Color
from .camera import CameraRig
from .mesh import paint


class Tag:
    """A short text that always faces the viewer, above everything."""

    def __init__(self, parent: NodePath, words: str, color: Color) -> None:
        """Write the text, hidden for now."""
        self.words = words
        self.shown = False
        self.priority = 0
        self._place = Point(0, 0, 0)
        self._scale = 1.0
        self._color = color
        self._text = TextNode("tag")
        self._text.setText(words)
        self._text.setAlign(TextNode.ACenter)
        self._text.setTextColor(paint(color))
        self._text.setShadow(0.06, 0.06)
        self._text.setShadowColor(0, 0, 0, 0.9)
        self._path: NodePath = parent.attachNewNode(self._text)
        self._path.setBillboardPointEye()
        self._path.setLightOff()
        self._path.setFogOff()
        self._path.setTransparency(TransparencyAttrib.MAlpha)
        self._path.setBin("fixed", 11)
        self._path.setDepthTest(False)
        self._path.setDepthWrite(False)
        self._path.hide()

    def show(self, above: Point, size: float, rig: CameraRig,
             priority: int, strength: float = 1.0) -> None:
        """Float above something of a given size."""
        big = priority > 1
        self._scale = rig.unit_at(above) * (0.055 if big else 0.042)
        rise = size * 1.2 + self._scale * 0.2
        self._place = Point(above.x, above.y + rise * rig.flat,
                            above.z + rise * (1 - rig.flat) + 1)
        self.priority = priority
        self.shown = True
        box = self.box(rig)
        slide = rig.slide(box) if box else 0.0
        if slide:
            step = rig.sideways(slide, rig.unit_at(self._place))
            self._place = Point(*(Vec3(*self._place) + step))
        self._path.setPos(Vec3(*self._place))
        self._path.setScale(self._scale)
        self._path.setAlphaScale(strength)
        self._path.show()

    def hide(self) -> None:
        """Make the text disappear."""
        self.shown = False
        self._path.hide()

    def recolor(self, color: Color) -> None:
        """Change the color of the text."""
        if color != self._color:
            self._color = color
            self._text.setTextColor(paint(color))

    def box(self, rig: CameraRig, name: str = "") -> LabelBox | None:
        """Return the space the text takes on screen, if it is in view."""
        spot = rig.on_screen(self._place)
        if spot is None:
            return None
        tall = self._scale / rig.unit_at(self._place)
        wide = tall / rig.aspect
        return LabelBox(
            name, spot[0] + self._text.getLeft() * wide,
            spot[0] + self._text.getRight() * wide,
            spot[1] + self._text.getBottom() * tall,
            spot[1] + self._text.getTop() * tall, self.priority)


def thin_out(tags: Iterable[Tag], rig: CameraRig) -> None:
    """Hide the less important of any tags that cover each other."""
    shown = {str(index): tag for index, tag in enumerate(tags) if tag.shown}
    boxes = [box for name, tag in shown.items()
             if (box := tag.box(rig, name))]
    chosen = pick_labels(boxes)
    for name, tag in shown.items():
        if name not in chosen:
            tag.hide()
