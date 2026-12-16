"""What the core hands over to the scene."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from .layout import Layout
from .mapfile import ZoneMap
from .output import OutputParser
from .referee import Referee, Verdict
from .timeline import Timeline

Quality = Literal["auto", "high", "low"]


@dataclass(frozen=True)
class Settings:
    """The viewer's choices."""

    quality: Quality = "auto"
    muted: bool = False
    reduced_effects: bool = False


@dataclass(frozen=True)
class ShowData:
    """Everything the scene needs to draw a flight."""

    zones: ZoneMap
    layout: Layout
    verdict: Verdict
    timeline: Timeline
    notes: tuple[str, ...]

    @classmethod
    def prepare(
            cls, zones: ZoneMap, output: str | Sequence[str]) -> "ShowData":
        """Read, judge and time a simulation output."""
        log = OutputParser(zones.zones).parse(output)
        layout = Layout(zones)
        verdict = Referee(zones, log).judge()
        return cls(zones, layout, verdict,
                   Timeline(zones, layout, verdict), log.notes)
