"""Shared maps and shortcuts for the tests."""

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from ..layout import Layout
from ..mapfile import MapParser, ZoneMap
from ..output import OutputParser
from ..referee import Referee, Verdict
from ..timeline import Timeline

if TYPE_CHECKING:
    from ..scene.window import ShowWindow

PACKAGE = Path(__file__).resolve().parent.parent
MAPS = sorted(PACKAGE.parent.glob("fly_on_engine/sources/maps/*/*.txt"))
DEMO_MAPS = PACKAGE / "demos" / "maps"
DEMO_OUTPUTS = PACKAGE / "demos" / "outputs"
DEMOS = [(DEMO_MAPS / f"{path.stem.split('__')[0]}.txt", path)
         for path in sorted(DEMO_OUTPUTS.glob("*.txt"))]

PDF_MAP = """nb_drones: 5

start_hub: hub 0 0 [color=green]
end_hub: goal 10 10 [color=yellow]
hub: roof1 3 4 [zone=restricted color=red]
hub: roof2 6 2 [zone=normal color=blue]
hub: corridorA 4 3 [zone=priority color=green max_drones=2]
hub: tunnelB 7 4 [zone=normal color=red]
hub: obstacleX 5 5 [zone=blocked color=gray]
connection: hub-roof1
connection: hub-corridorA
connection: roof1-roof2
connection: roof2-goal
connection: corridorA-tunnelB [max_link_capacity=2]
connection: tunnelB-goal
"""

LINE_MAP = """nb_drones: 2
start_hub: s 0 0
hub: a 1 0
hub: r 2 0 [zone=restricted]
hub: x 1 1 [zone=blocked]
end_hub: e 3 0
connection: s-a
connection: a-r
connection: r-e
connection: s-x
"""


def zones_of(text: str = LINE_MAP, drones: int | None = None) -> ZoneMap:
    """Read a map, optionally with another number of drones."""
    if drones is not None:
        text = re.sub(r"nb_drones: \d+", f"nb_drones: {drones}", text)
    return MapParser().parse_text(text)


def judge(output: str, drones: int = 1, text: str = LINE_MAP) -> Verdict:
    """Judge an output on a map."""
    log = OutputParser().parse(output)
    return Referee(zones_of(text, drones), log).judge()


def timeline(
        output: str, drones: int = 1, text: str = LINE_MAP) -> Timeline:
    """Build the timeline of an output on a map."""
    zones = zones_of(text, drones)
    return Timeline(zones, Layout(zones), judge(output, drones, text))


class OpenShow(Protocol):
    """Opens a demo flight off-screen."""

    def __call__(self, map_name: str, case: str,
                 **settings: Any) -> "ShowWindow":
        """Open the flight called <map_name>__<case>."""


class OpenText(Protocol):
    """Opens any flight off-screen."""

    def __call__(self, map_text: str, output: str) -> "ShowWindow":
        """Open a flight given as text."""
