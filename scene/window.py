"""The show window: opens, plays and closes without harming the host."""

from typing import Literal

from direct.showbase.ShowBase import ShowBase
from direct.task import Task
from panda3d.core import (
    AmbientLight, AntialiasAttrib, ClockObject, DirectionalLight,
    PythonTask, Vec4, loadPrcFileData,
)

from ..errors import GraphicsError
from ..palette import Palette
from ..player import Player
from ..show import Settings, ShowData
from .camera import CameraRig
from .controls import Controls
from .network import Network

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
        self._task: PythonTask | None = None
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
        self.render.setAntialias(AntialiasAttrib.MMultisample)
        self._build_lights()
        self.palette = Palette()
        self.network = Network(self.render, self.data, self.palette)
        self.rig = CameraRig(self, self.data.layout)
        self._pointer: tuple[float, float] | None = None
        self._controls = Controls(self)
        self._task = self.taskMgr.add(self._every_frame, "show-frame")

    def _build_lights(self) -> None:
        """Add moonlight and a warm glow from the city."""
        ambient = AmbientLight("ambient")
        ambient.setColor(Vec4(0.20, 0.22, 0.36, 1))
        self.render.setLight(self.render.attachNewNode(ambient))
        for color, heading, pitch in (
                (Vec4(0.55, 0.65, 0.95, 1), -40, -50),
                (Vec4(0.45, 0.22, 0.30, 1), 130, -15)):
            light = DirectionalLight("light")
            light.setColor(color)
            path = self.render.attachNewNode(light)
            path.setHpr(heading, pitch, 0)
            self.render.setLight(path)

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
            if self._task:          # the task list is shared by every show
                self.taskMgr.remove(self._task)
            self.destroy()

    # ------------------------------------------------------------- drawing

    def step(self, frames: int = 1) -> None:
        """Play a number of frames."""
        for _ in range(frames):
            self.taskMgr.step()

    def point_at(self, x: float, y: float) -> None:
        """Remember where the mouse is, from -1 to 1."""
        self._pointer = (x, y)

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
        seconds = self.clock.getDt()
        self.player.advance(seconds)
        self._controls.update(seconds)
        self.rig.update(seconds, None)
        self.network.update(self.clock.getFrameTime(), self.rig.flat)
        self.network.arrange_labels(self.rig, self._pointer)
        again: int = Task.cont
        return again
