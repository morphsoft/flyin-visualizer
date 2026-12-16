"""Connects the keyboard and the mouse to the show."""

import math
from typing import TYPE_CHECKING

from panda3d.core import KeyboardButton, MouseButton

if TYPE_CHECKING:
    from .window import ShowWindow


class Controls:
    """Listens to the viewer."""

    _SCRUB = 0.25       # turns per key press
    _STEADY = 0.02      # a press that moves less than this is a click

    def __init__(self, show: "ShowWindow") -> None:
        """Bind every key and the mouse."""
        self._show = show
        self._grip: tuple[float, float] | None = None
        self._start = (0.0, 0.0)
        self._dragged = False
        self._on_display = False
        self._scrubbing = False
        self._was_playing = False
        for key, action in (
                ("escape", show.userExit), ("v", show.toggle_view),
                ("c", show.next_ride), ("space", show.toggle_play),
                ("r", show.replay),
                ("m", show.sounds.toggle_mute), ("arrow_up", show.faster),
                ("arrow_down", show.slower), ("mouse1", self._mouse_down),
                ("mouse1-up", self._mouse_up)):
            show.accept(key, action)
        for key, turns in (("arrow_left", -self._SCRUB),
                           ("arrow_right", self._SCRUB)):
            show.accept(key, show.player.nudge, [turns])
            show.accept(f"{key}-repeat", show.player.nudge, [turns])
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
        mouse = self._mouse()
        self._show.pointer = mouse
        if mouse and watcher.isButtonDown(MouseButton.one()):
            self.drag(*mouse)

    def press(self, x: float, y: float) -> None:
        """Start a click or a drag; controls react at once."""
        self._grip = self._start = (x, y)
        self._dragged = False
        self._on_display = self._show.hud.contains(x, y)
        self._scrubbing = self._show.hud.on_timeline(x, y)
        if self._on_display:
            self._show.click(x, y)
        if self._scrubbing:
            self._was_playing = self._show.player.playing
            self._show.player.playing = False

    def drag(self, x: float, y: float) -> None:
        """Scrub through time or turn the camera."""
        if not self._grip:
            return
        if self._scrubbing:
            self._show.hud.scrub(x)
        elif not self._on_display:
            self._dragged |= math.dist(self._start, (x, y)) > self._STEADY
            if self._dragged:
                self._show.rig.rotate(x - self._grip[0], y - self._grip[1])
        self._grip = (x, y)

    def release(self, x: float, y: float) -> None:
        """Finish; a press that did not move is a click on the world."""
        if not self._grip:
            return
        self._grip = None
        if self._scrubbing:
            player = self._show.player
            player.playing = self._was_playing and not player.ended
        elif not self._on_display and not self._dragged:
            self._show.click(x, y)

    def _mouse(self) -> tuple[float, float] | None:
        """Return where the mouse is, from -1 to 1, if in the window."""
        watcher = self._show.mouseWatcherNode
        if not watcher or not watcher.hasMouse():
            return None
        return float(watcher.getMouseX()), float(watcher.getMouseY())

    def _mouse_down(self) -> None:
        """React to the left button."""
        mouse = self._mouse()
        if mouse:
            self.press(*mouse)

    def _mouse_up(self) -> None:
        """React to letting go, even outside the window."""
        spot = self._mouse() or self._grip
        if spot:
            self.release(*spot)
