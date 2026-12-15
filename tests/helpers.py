"""Shared maps and shortcuts for the tests."""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
MAPS = sorted(PACKAGE.parent.glob("fly_on_engine/sources/maps/*/*.txt"))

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
