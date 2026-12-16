"""The show window: opens, plays and closes without harming the host."""

import math
from bisect import bisect_left
from collections import Counter
from time import perf_counter
from typing import Literal
from zlib import crc32

from direct.showbase.ShowBase import ShowBase
from direct.task import Task
from panda3d.core import (
    AmbientLight, AntialiasAttrib, CardMaker, ClockObject, ColorWriteAttrib,
    DirectionalLight, NodePath, PythonTask, TransparencyAttrib, Vec4,
    loadPrcFileData,
)

from ..errors import GraphicsError
from ..palette import Palette
from ..player import Player, SpeedWatch
from ..show import Settings, ShowData
from .camera import CameraRig
from .city import HAZE, City, Sky
from .controls import Controls
from .drones import DroneView, apparent_size
from .effects import BlastPool, Impact, Ripple, Wreck
from .glow import Glow
from .hud import Hud, free_areas
from .network import Network
from .sounds import SoundBox
from .tags import thin_out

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

    _JOLTS = {"boom": 1.0, "deliver": 0.22}
    _LONGEST_FRAME = 0.1    # seconds of show that one frame may play
    _CHORUS = 3         # how often one sound may start in the same frame

    def __init__(self, data: ShowData, settings: Settings,
                 offscreen: bool = False,
                 size: tuple[int, int] = (1280, 720)) -> None:
        """Open the window and build the world."""
        self.closed = False
        self._leaving = False
        self._task: PythonTask | None = None
        self.glow: Glow | None = None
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
        for world in (self.render, self.render2d):
            # some desktops show a window through where its alpha is low
            world.setAttrib(ColorWriteAttrib.make(
                ColorWriteAttrib.CRed | ColorWriteAttrib.CGreen
                | ColorWriteAttrib.CBlue))
        self._build_lights()
        self.stage: NodePath = self.render.attachNewNode("stage")
        self.palette = Palette()
        self.network = Network(self.stage, self.data, self.palette)
        drones = len(self.data.timeline.paths)
        self.rig = CameraRig(self, self.data.layout,
                             lambda aspect: free_areas(aspect, drones))
        self.drones = {
            number: DroneView(self.stage, path, self.palette.drone(number))
            for number, path in self.data.timeline.paths.items()}
        self._build_background()
        self._build_effects()
        self.sounds = SoundBox(self, self.settings.muted)
        self.selected: int | None = None
        self.ridden = 0
        self.pointer: tuple[float, float] | None = None
        self.hud = Hud(self)
        self.controls = Controls(self)
        self._task = self.taskMgr.add(self._every_frame, "show-frame")

    def _build_background(self) -> None:
        """Surround the map with a city, a sky and a soft glow."""
        seed = crc32(" ".join(self.data.zones.zones).encode())
        self.city = City(self.render, self.data, seed)
        self._sky = Sky(self.render, self.data, seed)
        self._speed_watch: SpeedWatch | None = None
        self._last_frame = perf_counter()
        if self.settings.quality == "low":
            self.city.thin_out()
            return
        glow = Glow(self)
        self.glow = glow if glow.works else None
        if self.settings.quality == "auto":
            self._speed_watch = SpeedWatch()

    def use_low_quality(self) -> None:
        """Give up the glow and most of the city to run faster."""
        self._speed_watch = None
        self.city.thin_out()
        if self.glow:
            self.glow.remove()
            self.glow = None

    def _build_effects(self) -> None:
        """Prepare explosions, wrecks, ripples and the flash."""
        timeline, pads = self.data.timeline, self.data.layout.pads
        self.impact = Impact(self.settings.reduced_effects)
        self.blasts = BlastPool(self.stage, timeline)
        self.wrecks = {
            number: Wreck(self.stage, path, path.blast_time)
            for number, path in timeline.paths.items()
            if path.blast_time is not None}
        self.ripples = {
            number: Ripple(self.stage, path, pads,
                           self.palette.drone(number))
            for number, path in timeline.paths.items()}
        card = CardMaker("flash")
        card.setFrameFullscreenQuad()
        self._flash: NodePath = self.render2d.attachNewNode(card.generate())
        self._flash.setTransparency(TransparencyAttrib.MAlpha)
        self._flash.hide()

    def _build_lights(self) -> None:
        """Add moonlight and a warm glow from the city."""
        ambient = AmbientLight("ambient")
        ambient.setColor(Vec4(0.24, 0.25, 0.31, 1))
        self.render.setLight(self.render.attachNewNode(ambient))
        for color, heading, pitch in (
                (Vec4(0.58, 0.64, 0.80, 1), -40, -50),
                (Vec4(0.30, 0.26, 0.27, 1), 130, -15)):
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
            if hasattr(self, "sounds"):
                self.sounds.close()
            if self.glow:
                self.glow.remove()
                self.glow = None
            if self._task:          # the task list is shared by every show
                self.taskMgr.remove(self._task)
                self._task = None   # it would keep this show in memory
            self.destroy()

    # ------------------------------------------------------------- drawing

    def step(self, frames: int = 1) -> None:
        """Play a number of frames."""
        for _ in range(frames):
            self.taskMgr.step()

    def point_at(self, x: float, y: float) -> None:
        """Remember where the mouse is, from -1 to 1."""
        self.pointer = (x, y)

    def select(self, drone: int | None) -> None:
        """Highlight one drone and its full route, or none."""
        self.selected = drone

    def pick(self, x: float, y: float) -> int | None:
        """Return the drone nearest to a point on screen, if any is close."""
        found, nearest = None, 1.0
        for number, view in self.drones.items():
            blast = view.path.blast_time
            if blast is not None and self.player.time >= blast:
                continue
            place = view.path.position(self.player.time)
            spot = self.rig.on_screen(place)
            if spot is None:
                continue
            reach = max(0.06, 1.3 * apparent_size(self.rig, place)
                        / self.rig.unit_at(place))
            away = math.hypot((spot[0] - x) * self.rig.aspect,
                              spot[1] - y) / reach
            if away < nearest:
                found, nearest = number, away
        return found

    def click(self, x: float, y: float) -> None:
        """Use the control, or select the drone, at a point on screen."""
        if not self.hud.press(x, y):
            self.select(self.pick(x, y))

    def toggle_play(self) -> None:
        """Pause or resume; at the end, replay."""
        self.sounds.play("click")
        self.player.toggle()

    def replay(self) -> None:
        """Start again from the first turn."""
        self.sounds.play("click")
        self.player.replay()

    def faster(self) -> None:
        """Speed up."""
        self.sounds.play("click")
        self.player.faster()

    def slower(self) -> None:
        """Slow down."""
        self.sounds.play("click")
        self.player.slower()

    def toggle_view(self) -> None:
        """Switch between 2D and 3D."""
        self.sounds.play("click")
        self.rig.toggle_top()

    def next_ride(self) -> None:
        """Ride the selected drone, then each next one, then orbit."""
        numbers = list(self.drones)
        if self.rig.mode != "ride":
            self.ridden = self.selected or numbers[0]
            self.rig.ride()
        elif self.ridden == numbers[-1]:
            self.rig.orbit()
        else:
            self.ridden = numbers[numbers.index(self.ridden) + 1]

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

    def _ride_target(self) -> NodePath | None:
        """Return the drone being ridden."""
        view = self.drones.get(self.ridden)
        return view.node if view else None

    def _draw_drones(self, clock: float) -> None:
        """Pose every drone for the current moment."""
        time, pads = self.player.time, self.data.layout.pads
        for number, view in self.drones.items():
            view.update(time, clock, self.rig, number == self.selected)
            view.place_ring(pads, time)

    def _clear_the_lens(self) -> None:
        """Shrink drones that are about to fly through the camera."""
        for number, view in self.drones.items():
            if self.rig.mode == "ride" and number == self.ridden:
                continue
            away = view.node.getPos(self.camera).length()
            if away < 3:
                view.node.hide()
            elif away < 7:
                view.node.setScale(view.node.getScale() * ((away - 3) / 4))

    def _draw_background(self, clock: float) -> None:
        """Animate the city, and simplify it on slow computers."""
        now = perf_counter()
        watch, seconds = self._speed_watch, now - self._last_frame
        self._last_frame = now
        if watch and watch.feed(seconds):
            self.use_low_quality()
        self.city.update(clock, self.rig.flat)
        self._sky.update(self.rig.distance, self.rig.flat)
        if self.glow:
            self.glow.update(self.rig.aspect)

    def _draw_effects(self, clock: float) -> None:
        """Show explosions, wrecks and ripples for the current moment."""
        time = self.player.time
        self.blasts.update(time, self.rig)
        for wreck in self.wrecks.values():
            wreck.update(time, clock, self.rig)
        for ripple in self.ripples.values():
            ripple.update(time)
        thin_out([view.tag for view in self.drones.values()]
                 + [wreck.tag for wreck in self.wrecks.values()], self.rig)

    def _feel(self, before: float, after: float, seconds: float) -> None:
        """Hear and feel the events that were just played."""
        self.impact.update(seconds)
        heard: Counter[str] = Counter()
        events = self.data.timeline.events
        for event in events[bisect_left(events, (before,)):
                            bisect_left(events, (after,))]:
            self.impact.hit(self._JOLTS.get(event.name, 0.0))
            heard[event.name] += 1
            if heard[event.name] <= self._CHORUS:
                self.sounds.play(
                    event.name, 0.9 + 0.2 * (event.drone * 0.618 % 1))
        volume = 0.0
        if self.player.playing:
            volume = 0.22 if self.rig.mode == "ride" else 0.06
        self.sounds.set_hum(volume, 0.85 + 0.15 * self.player.speed)

    def _jolt(self, clock: float) -> None:
        """Shake the camera and light up the screen."""
        self.rig.rattle(self.impact.shake, clock)
        if self.impact.glare > 0:
            self._flash.show()
            self._flash.setColor(1, 0.85, 0.7, self.impact.glare)
        else:
            self._flash.hide()

    def _every_frame(self, task: Task.Task) -> int:
        """Advance the show and redraw it."""
        # the clock also counts building the scene and the host's own work
        seconds = min(self.clock.getDt(), self._LONGEST_FRAME)
        self._feel(*self.player.advance(seconds), seconds)
        self.controls.update(seconds)
        clock = self.clock.getFrameTime()
        self._draw_drones(clock)
        self.rig.update(seconds, self._ride_target())
        self._clear_the_lens()
        self.network.update(clock, self.rig.flat)
        self._draw_background(clock)
        self._draw_effects(clock)
        self.network.arrange_labels(self.rig, self.pointer, [
            box for wreck in self.wrecks.values() if wreck.tag.shown
            and (box := wreck.tag.box(self.rig))])
        self._jolt(clock)
        self.hud.update()
        again: int = Task.cont
        return again
