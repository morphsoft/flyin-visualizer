"""Connects the keyboard and the mouse to the show."""

from typing import TYPE_CHECKING

from panda3d.core import KeyboardButton, MouseButton

if TYPE_CHECKING:
    from .window import ShowWindow


class Controls:
    """Listens to the viewer."""

    def __init__(self, show: "ShowWindow") -> None:
        """Bind every key and the mouse wheel."""
        self._show = show
        self._grip: tuple[float, float] | None = None
        show.accept("escape", show.userExit)
        show.accept("v", show.rig.toggle_top)
        show.accept("c", show.next_ride)
        show.accept("wheel_up", show.rig.zoom, [0.9])
        show.accept("wheel_down", show.rig.zoom, [1 / 0.9])

    def update(self, seconds: float) -> None:
        """Read the keys and buttons that are held down."""
        watcher = self._show.mouseWatcherNode
        if not watcher:
            return
        held = {key: float(watcher.isButtonDown(KeyboardButton.asciiKey(key)))
                for key in "wasd"}
        right, up = held["d"] - held["a"], held["w"] - held["s"]
        if right or up:
            self._show.rig.pan(right, up, seconds)
        if not watcher.hasMouse():
            self._grip = None
            return
        mouse = (float(watcher.getMouseX()), float(watcher.getMouseY()))
        self._show.point_at(*mouse)
        if watcher.isButtonDown(MouseButton.one()):
            if self._grip:
                self._show.rig.rotate(mouse[0] - self._grip[0],
                                      mouse[1] - self._grip[1])
            self._grip = mouse
        else:
            self._grip = None
