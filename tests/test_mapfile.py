"""Tests for reading map files."""

from pathlib import Path

import pytest

from ..errors import MapError
from ..mapfile import MapParser, Zone, ZoneType
from .helpers import LINE_MAP, MAPS, PDF_MAP


def test_pdf_example() -> None:
    zones = MapParser().parse_text(PDF_MAP)
    assert (zones.drone_count, zones.start, zones.end) == (5, "hub", "goal")
    assert zones.zones["roof1"] == Zone(
        "roof1", 3, 4, ZoneType.RESTRICTED, "red", 1)
    assert zones.zones["corridorA"].capacity == 2
    assert zones.zones["hub"].capacity is None
    link = zones.link_between("tunnelB", "corridorA")
    assert link is not None and link.capacity == 2
    assert zones.link_between("hub", "goal") is None


@pytest.mark.parametrize("path", MAPS, ids=lambda p: p.stem)
def test_shipped_maps_parse(path: Path) -> None:
    zones = MapParser().parse_file(path)
    assert zones.start in zones.zones and zones.end in zones.zones


def test_windows_text_comments_and_spacing() -> None:
    text = "﻿# title\r\n\r\n" + LINE_MAP.replace("\n", "\r\n").replace(
        "hub: a 1 0", "hub: a#1 1 0 [ color=red   max_drones=3 ]  # gate"
    ).replace("s-a", "s-a#1").replace("a-r", "a#1-r")
    assert MapParser().parse_text(text).zones["a#1"].capacity == 3


@pytest.mark.parametrize("old, new, line, word", [
    ("nb_drones: 2", "nb_drones: 0", 1, "positive"),
    ("nb_drones: 2", "hub: q 9 9", 1, "nb_drones"),
    ("hub: a 1 0", "hub: a 1 zero", 3, "integer"),
    ("hub: a 1 0", "hub: s 1 0", 3, "already"),
    ("hub: a 1 0", "hub: a-b 1 0", 3, "dash"),
    ("hub: a 1 0", "hub: a 1 0 [color=red", 3, "bracket"),
    ("hub: a 1 0", "hub: a 1 0 [speed=3]", 3, "speed"),
    ("hub: a 1 0", "hub: a 1 0 [max_drones=-1]", 3, "positive"),
    ("zone=blocked", "zone=lava", 5, "lava"),
    ("end_hub: e 3 0", "start_hub: e 3 0", 6, "start_hub"),
    ("connection: a-r", "connection: a-zz", 8, "zz"),
    ("connection: a-r", "connection: a-s", 8, "already"),
    ("connection: a-r", "teleport: a-r", 8, "teleport"),
])
def test_errors_name_line_and_cause(
        old: str, new: str, line: int, word: str) -> None:
    with pytest.raises(MapError) as caught:
        MapParser().parse_text(LINE_MAP.replace(old, new))
    assert caught.value.line == line and word in caught.value.cause


def test_missing_end_and_missing_file() -> None:
    with pytest.raises(MapError, match="end_hub"):
        MapParser().parse_text("nb_drones: 1\nstart_hub: s 0 0\n")
    with pytest.raises(MapError, match="nowhere.txt"):
        MapParser().parse_file("nowhere.txt")
