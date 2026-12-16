"""Reads the finished output of any Fly-in simulation."""

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    """One drone heading for a zone or onto a connection."""

    drone: int
    target: str


@dataclass(frozen=True)
class FlightLog:
    """All moves, turn by turn, and notes about skipped text."""

    turns: tuple[tuple[Move, ...], ...]
    notes: tuple[str, ...]


class OutputParser:
    """Finds the moves, however the host project decorates them."""

    _COLOR_CODE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
    _MOVE = re.compile(r"(?<![\w-])D(\d+)-(?=\S)")
    _DECORATION = re.compile(r"[^\w-]+(?:D\d+-.*)?")

    def __init__(self, names: Collection[str] = ()) -> None:
        """Remember the map's zone names, to tell them from decoration."""
        self._names = names

    def parse(self, output: str | Sequence[str]) -> FlightLog:
        """Read one string with line breaks, or a sequence of lines."""
        if not isinstance(output, str):
            output = "\n".join(line.rstrip("\r\n") for line in output)
        turns: list[tuple[Move, ...]] = []
        notes: list[str] = []
        for raw in output.lstrip("\ufeff").splitlines():
            line = self._COLOR_CODE.sub("", raw).strip()
            moves = self._moves(line)
            if line and not moves:
                notes.append(f"Skipped a line without moves: {line}")
            else:
                turns.append(moves)
        while turns and not turns[-1]:
            turns.pop()
        while turns and not turns[0]:
            turns.pop(0)
        return FlightLog(tuple(turns), tuple(notes))

    def _moves(self, line: str) -> tuple[Move, ...]:
        """Return every move of the line."""
        moves = []
        for word in line.split():
            found = self._MOVE.search(word)
            while found:
                target = self._target(word[found.end():])
                moves.append(Move(int(found[1]), target))
                found = self._MOVE.search(word, found.end() + len(target))
        return tuple(moves)

    def _target(self, text: str) -> str:
        """Cut decoration off a name, but only if that makes it known."""
        for end in range(len(text), 0, -1):
            if self._is_known(text[:end]) and (
                    end == len(text)
                    or self._DECORATION.fullmatch(text, end)):
                return text[:end]
        return text

    def _is_known(self, name: str) -> bool:
        """Tell whether a name is a zone, or two zones with a dash."""
        return name in self._names or (
            name.count("-") == 1
            and all(part in self._names for part in name.split("-")))
