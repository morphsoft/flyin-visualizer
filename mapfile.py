"""Reads Fly-in map files, whatever parser the host project uses."""

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .errors import MapError


class ZoneType(Enum):
    """The four kinds of zone, valued with the words used in map files."""

    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"


@dataclass(frozen=True)
class Zone:
    """One zone. A capacity of None means unlimited."""

    name: str
    x: int
    y: int
    kind: ZoneType
    color: str | None
    capacity: int | None


@dataclass(frozen=True)
class Link:
    """A two-way connection between two zones."""

    first: str
    second: str
    capacity: int

    def other(self, zone: str) -> str:
        """Return the zone at the opposite end."""
        return self.second if zone == self.first else self.first


@dataclass(frozen=True)
class ZoneMap:
    """Everything a map file says."""

    drone_count: int
    zones: dict[str, Zone]
    links: tuple[Link, ...]
    start: str
    end: str

    def link_between(self, a: str, b: str) -> Link | None:
        """Return the connection between two zones, in either order."""
        for link in self.links:
            if {link.first, link.second} == {a, b}:
                return link
        return None


class MapParser:
    """Turns the text of a map file into a ZoneMap."""

    ZONE_TAGS = ("zone", "color", "max_drones")
    LINK_TAGS = ("max_link_capacity",)

    def __init__(self) -> None:
        """Start with nothing read."""
        self._reset()

    def _reset(self) -> None:
        """Forget everything read so far."""
        self._drones: int | None = None
        self._zones: dict[str, Zone] = {}
        self._links: list[Link] = []
        self._ends: dict[str, str] = {}

    def parse_file(self, path: str | Path) -> ZoneMap:
        """Read a map file; any problem with it raises MapError."""
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            raise MapError(f"cannot read map file {path}: {error}") from error
        return self.parse_text(text)

    def parse_text(self, text: str) -> ZoneMap:
        """Read the text of a map; any problem with it raises MapError."""
        self._reset()
        for number, raw in enumerate(text.lstrip("\ufeff").splitlines(), 1):
            line = re.sub(r"(^|\s)#.*", "", raw).strip()
            if not line:
                continue
            try:
                self._read_line(line)
            except MapError as error:
                raise MapError(error.cause, number) from None
        if self._drones is None:
            raise MapError("the map is empty: nb_drones is missing")
        for key in ("start_hub", "end_hub"):
            if key not in self._ends:
                raise MapError(f"the map has no {key}")
        return ZoneMap(self._drones, self._zones, tuple(self._links),
                       self._ends["start_hub"], self._ends["end_hub"])

    def _read_line(self, line: str) -> None:
        """Read one meaningful line."""
        key, colon, rest = line.partition(":")
        key, rest = key.strip(), rest.strip()
        if self._drones is None:
            if key != "nb_drones" or not colon:
                raise MapError("the first line must be nb_drones: <number>")
            self._drones = self._positive("nb_drones", rest)
        elif key in ("start_hub", "end_hub", "hub") and colon:
            self._read_zone(key, rest)
        elif key == "connection" and colon:
            self._read_link(rest)
        elif key == "nb_drones":
            raise MapError("nb_drones is already defined")
        else:
            raise MapError(f"unknown line type '{key}'")

    def _read_zone(self, key: str, rest: str) -> None:
        """Read '<name> <x> <y> [tags]'."""
        body, tags = self._split_tags(rest, self.ZONE_TAGS)
        words = body.split()
        if len(words) != 3:
            raise MapError(f"expected '{key}: <name> <x> <y>', got '{body}'")
        name = words[0]
        if "-" in name:
            raise MapError(f"zone name '{name}' contains a dash")
        if name in self._zones:
            raise MapError(f"zone '{name}' is already defined")
        try:
            x, y = int(words[1]), int(words[2])
        except ValueError:
            raise MapError(f"coordinates of '{name}' must be integers"
                           f" (integer expected, got '{words[1]}"
                           f" {words[2]}')") from None
        try:
            kind = ZoneType(tags.get("zone", "normal"))
        except ValueError:
            raise MapError(f"unknown zone type '{tags['zone']}'") from None
        capacity: int | None = None
        if key == "hub":
            capacity = self._positive("max_drones", tags.get("max_drones", 1))
        elif key in self._ends:
            raise MapError(f"{key} is already defined")
        else:
            self._ends[key] = name
        self._zones[name] = Zone(
            name, x, y, kind, tags.get("color"), capacity)

    def _read_link(self, rest: str) -> None:
        """Read '<zone1>-<zone2> [tags]'."""
        body, tags = self._split_tags(rest, self.LINK_TAGS)
        names = body.split("-")
        if len(names) != 2 or not all(names):
            raise MapError(f"expected '<zone1>-<zone2>', got '{body}'")
        for name in names:
            if name not in self._zones:
                raise MapError(f"connection uses unknown zone '{name}'")
        if names[0] == names[1]:
            raise MapError(f"zone '{names[0]}' is connected to itself")
        if any({link.first, link.second} == set(names)
               for link in self._links):
            raise MapError(f"connection '{body}' is already defined")
        capacity = self._positive(
            "max_link_capacity", tags.get("max_link_capacity", 1))
        self._links.append(Link(names[0], names[1], capacity))

    @staticmethod
    def _split_tags(
            rest: str, allowed: tuple[str, ...]) -> tuple[str, dict[str, str]]:
        """Separate the definition from its optional [key=value ...] tags."""
        body, bracket, inside = rest.partition("[")
        if not bracket:
            if "]" in rest:
                raise MapError("unexpected closing bracket ']'")
            return body.strip(), {}
        if not inside.endswith("]") or "]" in inside[:-1] or "[" in inside:
            raise MapError("the metadata bracket [...] is not closed properly")
        tags: dict[str, str] = {}
        for word in inside[:-1].split():
            key, equals, value = word.partition("=")
            if not (key and equals and value):
                raise MapError(f"expected key=value, got '{word}'")
            if key not in allowed:
                raise MapError(f"unknown metadata '{key}'")
            if key in tags:
                raise MapError(f"metadata '{key}' appears twice")
            tags[key] = value
        return body.strip(), tags

    @staticmethod
    def _positive(what: str, value: str | int) -> int:
        """Convert to a whole number above zero."""
        try:
            number = int(value)
        except ValueError:
            number = 0
        if number <= 0:
            raise MapError(f"{what} must be a positive integer,"
                           f" got '{value}'")
        return number
