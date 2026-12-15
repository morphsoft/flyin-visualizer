"""Plays the home-made sounds."""

import shutil
import tempfile
from functools import cache
from pathlib import Path
from uuid import uuid4

from direct.showbase.ShowBase import ShowBase
from panda3d.core import AudioSound, Filename

from ..synth import Synth


@cache
def rendered(name: str) -> bytes:
    """Create a sound once, however many shows follow each other."""
    return Synth().render(name)


class SoundBox:
    """Creates every sound at the start and plays them by name.

    Panda3D only plays files, so the sounds live in a temporary folder
    while the show is open. Without a sound device, or without room for
    the files, everything stays silent.
    """

    _COPIES = 4         # how many of the same sound can overlap
    _MEMORY = 200       # how many played names are remembered
    _VOLUMES = {"boom": 1.0, "launch": 0.35, "tick": 0.3, "click": 0.4}

    def __init__(self, base: ShowBase, muted: bool) -> None:
        """Write and load all sounds."""
        self._base = base
        self.muted = muted
        self.played: list[str] = []
        self.folder = Path("no-sounds")
        self._made_folder = False
        self._pool: dict[str, list[AudioSound]] = {}
        try:
            self.folder = Path(tempfile.gettempdir()) / f"flyin_{uuid4().hex}"
            self.folder.mkdir(mode=0o700)
            self._made_folder = True
            for name in Synth.NAMES:
                self._load(name)
        except OSError:
            self.close()
        for hum in self._pool.get("hum", []):
            hum.setLoop(True)
            hum.setVolume(0)
            hum.play()

    def play(self, name: str, pitch: float = 1.0) -> None:
        """Play a sound, letting earlier copies of it ring out."""
        self.played = [*self.played, name][-self._MEMORY:]
        copies = self._pool.get(name)
        if self.muted or not copies:
            return
        sound = copies.pop(0)
        copies.append(sound)
        sound.setVolume(self._VOLUMES.get(name, 0.5))
        sound.setPlayRate(pitch)
        sound.play()

    def set_hum(self, volume: float, pitch: float) -> None:
        """Adjust the constant rotor noise."""
        for hum in self._pool.get("hum", []):
            hum.setVolume(0 if self.muted else volume)
            hum.setPlayRate(pitch)

    def toggle_mute(self) -> None:
        """Switch all sound off or on."""
        self.muted = not self.muted
        if self.muted:
            for name, copies in self._pool.items():
                if name != "hum":
                    for sound in copies:
                        sound.stop()

    def close(self) -> None:
        """Let go of the files and delete them."""
        for copies in self._pool.values():
            for sound in copies:
                sound.stop()
        self._pool.clear()
        for manager in self._base.sfxManagerList:
            manager.clearCache()    # Windows cannot delete open files
        if self._made_folder:
            shutil.rmtree(self.folder, ignore_errors=True)

    def _load(self, name: str) -> None:
        """Write one sound and load as many copies as needed."""
        path = self.folder / f"{name}.wav"
        path.write_bytes(rendered(name))
        file = Filename.fromOsSpecific(str(path))
        loaded = (self._base.loader.loadSfx(file)
                  for _ in range(1 if name == "hum" else self._COPIES))
        self._pool[name] = [sound for sound in loaded if sound]
