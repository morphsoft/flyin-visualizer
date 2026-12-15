"""Reads the finished output of any Fly-in simulation."""

import re
from collections.abc import Sequence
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
    _MOVE = re.compile(r"D(\d+)-(\S+)")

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
        """Return every word of the line that is a move."""
        found = (self._MOVE.fullmatch(word) for word in line.split())
        return tuple(Move(int(m[1]), m[2]) for m in found if m)
