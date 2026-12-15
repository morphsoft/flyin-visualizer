"""The show window: opens, plays and closes without harming the host."""

from typing import Literal

from direct.showbase.ShowBase import ShowBase
from direct.task import Task
from panda3d.core import ClockObject, Vec4, loadPrcFileData

from ..errors import GraphicsError
from ..player import Player
from ..show import Settings, ShowData

HAZE = Vec4(0.075, 0.06, 0.16, 1)

loadPrcFileData("", """
window-title Fly-in
print-pipe-types false
notify-level-display error
notify-level-windisplay error
notify-level-x11display error
textures-power-2 none
framebuffer-multisample true
multisamples 4
""")


class ShowWindow(ShowBase):
    """One show, from opening the window to closing it."""

    def __init__(self, data: ShowData, settings: Settings,
                 offscreen: bool = False,
                 size: tuple[int, int] = (1280, 720)) -> None:
        """Open the window and build the world."""
        self.closed = False
        self._leaving = False
        self.data = data
        self.settings = settings
        self.player = Player(data.timeline.length)
        loadPrcFileData("", f"win-size {size[0]} {size[1]}")
        kind: Literal["offscreen", "onscreen"] = \
            "offscreen" if offscreen else "onscreen"
        try:
            super().__init__(windowType=kind)
        except Exception as error:
            raise GraphicsError(
                f"cannot open a 3D window: {error}") from error
        try:
            self._build()
        except BaseException:
            self.close()
            raise

    def _build(self) -> None:
        """Create everything the show needs."""
        self.disableMouse()
        self.setBackgroundColor(HAZE)
        self.accept("escape", self.userExit)
        self.taskMgr.add(self._every_frame, "show-frame")

    # ---------------------------------------------------------- life cycle

    def run_until_closed(self) -> None:
        """Play until the viewer leaves, then give control back."""
        try:
            while not self._leaving:
                self.taskMgr.step()
        finally:
            self.close()

    def userExit(self) -> None:
        """Leave the show; Panda3D calls this when the window is closed."""
        self._leaving = True

    def close(self) -> None:
        """Close the window and free everything. Safe to call twice."""
        if not self.closed:
            self.closed = True
            self.destroy()

    # ------------------------------------------------------------- drawing

    def step(self, frames: int = 1) -> None:
        """Play a number of frames."""
        for _ in range(frames):
            self.taskMgr.step()

    def show_at(self, time: float) -> None:
        """Pause on one moment and draw it."""
        self.player.playing = False
        self.player.seek(time)
        self.step()

    def play_for(self, seconds: float, fps: int = 60) -> None:
        """Play in fixed steps, without waiting in real time."""
        mode, pace = self.clock.getMode(), self.clock.getDt()
        self.clock.setMode(ClockObject.MNonRealTime)
        self.clock.setDt(1 / fps)
        self.step(round(seconds * fps))
        self.clock.setDt(pace)
        self.clock.setMode(mode)

    def _every_frame(self, task: Task.Task) -> int:
        """Advance the show and redraw it."""
        self.player.advance(self.clock.getDt())
        again: int = Task.cont
        return again
