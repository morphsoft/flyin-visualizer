"""The words of the display: the drone list and the closing banner."""

from dataclasses import dataclass
from typing import Literal

from .referee import Verdict
from .timeline import DronePath, Timeline

State = Literal["ok", "warning", "lost"]
Mood = Literal["good", "warning", "bad"]


@dataclass(frozen=True)
class Row:
    """One line of the drone list."""

    drone: int
    text: str
    state: State


class Roster:
    """Lists what every drone is doing, as far as there is room."""

    def __init__(self, timeline: Timeline, limit: int = 14) -> None:
        """Remember the drones and how many rows fit."""
        self._paths = list(timeline.paths.values())
        self._limit = limit

    def rows(self, time: float) -> tuple[list[Row], int]:
        """Return the rows to show and how many drones are left out."""
        paths = self._paths
        if len(paths) > self._limit:
            paths = sorted(paths, key=lambda path: self._rank(path, time))
        shown = paths[:self._limit]
        return ([Row(path.drone, path.status(time), self._state(path, time))
                 for path in shown], len(paths) - len(shown))

    @staticmethod
    def _rank(path: DronePath, time: float) -> int:
        """Order drones: flying, lost, waiting, then delivered."""
        if path.next_stop(time):
            return 0
        if path.is_lost(time):
            return 1
        return 3 if path.is_home(time) else 2

    @staticmethod
    def _state(path: DronePath, time: float) -> State:
        """Tell how well a drone is doing."""
        if path.is_lost(time):
            return "lost"
        return "warning" if path.has_warning(time) else "ok"


def banner(verdict: Verdict) -> tuple[str, str, Mood]:
    """Return the closing title, a note and the mood of the ending."""
    note = _count(verdict.turns, "turn")
    if verdict.warnings:
        note += f", {_count(verdict.warnings, 'warning')}"
    if verdict.lost:
        total = len(verdict.flights)
        return f"{verdict.lost} OF {total} DRONES LOST", note, "bad"
    return ("ALL DRONES DELIVERED", note,
            "warning" if verdict.warnings else "good")


def _count(number: int, word: str) -> str:
    """Write a number with its word: 1 turn, 2 turns."""
    return f"{number} {word}" + ("" if number == 1 else "s")
