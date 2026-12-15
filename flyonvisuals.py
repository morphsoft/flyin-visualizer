"""The visualizer's public face.

    from visual_engine.flyonvisuals import FlyInVisualizer

    FlyInVisualizer("maps/hard/02_capacity_hell.txt", output).run()
"""

from collections.abc import Sequence
from pathlib import Path

from .errors import GraphicsError, MapError, VisualizerError
from .mapfile import MapParser
from .referee import Verdict
from .show import Quality, Settings, ShowData

__all__ = ["FlyInVisualizer", "GraphicsError", "MapError", "Quality",
           "VisualizerError"]


class FlyInVisualizer:
    """Shows a finished Fly-in simulation as a 3D night-city flight."""

    def __init__(
            self, map_file: str | Path, output: str | Sequence[str], *,
            quality: Quality = "auto", muted: bool = False,
            reduced_effects: bool = False) -> None:
        """Read the map and judge the flight; nothing opens yet.

        Args:
            map_file: Path of the Fly-in map file.
            output: The complete simulation output, as one string or as a
                sequence of lines.
            quality: "high", "low", or "auto" to adapt to the computer.
            muted: Start without sound.
            reduced_effects: Leave out screen shake and flashes.

        Raises:
            MapError: The map file is missing or breaks the format.
        """
        self.data = ShowData.prepare(MapParser().parse_file(map_file), output)
        self._settings = Settings(quality, muted, reduced_effects)

    @property
    def verdict(self) -> Verdict:
        """Return the referee's decision about the simulation."""
        return self.data.verdict

    def run(self) -> None:
        """Open the window and play until the viewer closes it.

        Raises:
            GraphicsError: Panda3D is missing or no window can be opened.
        """
        try:
            from .scene.window import ShowWindow
        except ModuleNotFoundError as error:
            if (error.name or "").split(".")[0] not in ("panda3d", "direct"):
                raise
            raise GraphicsError("Panda3D is not installed."
                                " Run: pip install panda3d") from error
        ShowWindow(self.data, self._settings).run_until_closed()
