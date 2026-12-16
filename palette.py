"""Chooses colors that glow well against a night city."""

import colorsys
from typing import NamedTuple
from zlib import crc32

Color = tuple[float, float, float]
FAILURE: Color = (1.0, 0.3, 0.32)
WARNING: Color = (1.0, 0.82, 0.3)
SUCCESS: Color = (0.35, 1.0, 0.6)


class ZoneLook(NamedTuple):
    """How a zone's pad is painted."""

    color: Color
    pale_rim: bool
    rainbow: bool


class Palette:
    """Translates color words from map files and colors the drones."""

    KNOWN: dict[str, Color] = {
        "black": (0.07, 0.07, 0.09), "white": (0.95, 0.96, 1.0),
        "gray": (0.45, 0.47, 0.55), "grey": (0.45, 0.47, 0.55),
        "silver": (0.72, 0.75, 0.82), "red": (1.0, 0.25, 0.3),
        "crimson": (0.9, 0.1, 0.28), "darkred": (0.55, 0.04, 0.06),
        "maroon": (0.5, 0.05, 0.14), "brown": (0.66, 0.38, 0.2),
        "orange": (1.0, 0.55, 0.15), "gold": (1.0, 0.78, 0.12),
        "yellow": (1.0, 0.92, 0.25), "olive": (0.62, 0.65, 0.18),
        "lime": (0.6, 1.0, 0.2), "green": (0.2, 1.0, 0.5),
        "teal": (0.1, 0.7, 0.65), "cyan": (0.25, 0.95, 1.0),
        "aqua": (0.25, 0.95, 1.0), "blue": (0.25, 0.55, 1.0),
        "navy": (0.1, 0.14, 0.5), "purple": (0.65, 0.3, 1.0),
        "violet": (0.82, 0.5, 1.0), "magenta": (1.0, 0.3, 0.9),
        "fuchsia": (1.0, 0.3, 0.9), "pink": (1.0, 0.6, 0.78),
    }
    _NEUTRAL: Color = (0.5, 0.62, 0.82)
    _DARK = 0.6             # below this brightness a pad gets a pale rim
    _GOLDEN = 0.618034      # spreads hues evenly, however many are needed

    def zone(self, word: str | None) -> ZoneLook:
        """Return the look for a map's color word."""
        if word is None:
            return ZoneLook(self._NEUTRAL, False, False)
        word = word.lower()
        if word == "rainbow":
            return ZoneLook((1.0, 1.0, 1.0), False, True)
        color = self.KNOWN.get(word) or self._invent(word)
        return ZoneLook(color, max(color) < self._DARK, False)

    def drone(self, drone: int) -> Color:
        """Return a drone's own color, never close to the failure red."""
        hue = 0.08 + 0.84 * ((0.45 + drone * self._GOLDEN) % 1.0)
        return colorsys.hsv_to_rgb(hue, 0.72 if drone % 2 else 0.5, 1.0)

    def rainbow(self, clock: float) -> Color:
        """Return the color of a rainbow pad at a given second."""
        return colorsys.hsv_to_rgb(clock * 0.15 % 1.0, 0.7, 1.0)

    @staticmethod
    def _invent(word: str) -> Color:
        """Make up a color that is always the same for the same word."""
        return colorsys.hsv_to_rgb(crc32(word.encode()) % 360 / 360, 0.65, 1.0)
