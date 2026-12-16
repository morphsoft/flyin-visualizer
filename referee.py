"""Replays a whole flight against the rules and decides every drone's fate."""

from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum, auto

from .mapfile import Link, ZoneMap, ZoneType
from .output import FlightLog


class LegKind(Enum):
    """What a drone can do during one turn."""

    WAIT = auto()    # stay in a zone
    FLY = auto()     # cross a whole link
    DEPART = auto()  # first half of a two-turn crossing
    ARRIVE = auto()  # second half of a two-turn crossing
    HOVER = auto()   # stay in the middle of a link


@dataclass(frozen=True)
class Leg:
    """One drone's turn. Both names are equal while it waits."""

    kind: LegKind
    origin: str
    target: str


class Fate(Enum):
    """How a drone's story ends."""

    DELIVERED = auto()
    STRANDED = auto()
    DESTROYED = auto()


class BlastKind(Enum):
    """Where in its move a drone is destroyed."""

    ON_THE_SPOT = auto()
    ALONG_LINK = auto()
    ON_ARRIVAL = auto()


@dataclass(frozen=True)
class Blast:
    """When and where a drone is destroyed."""

    turn: int
    kind: BlastKind


@dataclass(frozen=True)
class Problem:
    """A broken rule, in plain words."""

    turn: int
    drone: int
    text: str
    fatal: bool


@dataclass(frozen=True)
class Flight:
    """One drone's whole story, one leg per turn."""

    drone: int
    legs: tuple[Leg, ...]
    fate: Fate
    blast: Blast | None


@dataclass(frozen=True)
class Verdict:
    """The referee's decision about the whole simulation."""

    flights: tuple[Flight, ...]
    problems: tuple[Problem, ...]
    turns: int

    @property
    def delivered(self) -> int:
        """Count the drones that reached the end zone."""
        return sum(f.fate is Fate.DELIVERED for f in self.flights)

    @property
    def lost(self) -> int:
        """Count the drones that did not."""
        return len(self.flights) - self.delivered

    @property
    def warnings(self) -> int:
        """Count the broken rules that destroyed nobody."""
        return sum(not problem.fatal for problem in self.problems)


@dataclass
class _Pilot:
    """A drone's state while the referee replays the turns."""

    drone: int
    zone: str
    link: Link | None = None      # set only in the middle of a crossing
    link_name: str = ""           # what the output called that link
    target: str = ""              # the far end of that crossing
    fate: Fate | None = None
    blast: Blast | None = None
    scolded: bool = False         # already warned about moving when finished
    legs: list[Leg] = field(default_factory=list)


class Referee:
    """Judges a flight log. It never stops early and never raises."""

    _ARRIVALS = (LegKind.FLY, LegKind.ARRIVE)
    _STARTS = (LegKind.FLY, LegKind.DEPART)

    def __init__(self, zones: ZoneMap, log: FlightLog) -> None:
        """Prepare to judge one log on one map."""
        self._map = zones
        self._log = log
        self._problems: list[Problem] = []
        self._pilots = {
            number: _Pilot(number, zones.start)
            for number in range(1, zones.drone_count + 1)}
        self._orders: list[dict[int, str]] = []

    def judge(self) -> Verdict:
        """Replay every turn and return the verdict."""
        self._problems.clear()
        self._pilots = {number: _Pilot(number, self._map.start)
                        for number in self._pilots}
        self._orders = [
            self._first_moves(turn)
            for turn in range(1, len(self._log.turns) + 1)]
        for turn, orders in enumerate(self._orders, 1):
            self._scold_finished(turn, orders)
            active = [p for p in self._pilots.values() if p.blast is None]
            for pilot in active:
                self._plan(turn, pilot, orders.get(pilot.drone))
            self._check_links(turn, active)
            self._check_zones(turn, active)
            for pilot in active:
                self._settle(pilot)
        self._strand_the_rest()
        self._problems.sort(key=lambda p: (p.turn, p.drone))
        return Verdict(
            tuple(Flight(p.drone, tuple(p.legs), p.fate or Fate.STRANDED,
                         p.blast) for p in self._pilots.values()),
            tuple(self._problems), len(self._log.turns))

    # ------------------------------------------------------------ one turn

    def _first_moves(self, turn: int) -> dict[int, str]:
        """Keep one move per known drone and warn about the others."""
        orders: dict[int, str] = {}
        for move in self._log.turns[turn - 1]:
            if move.drone not in self._pilots:
                self._report(turn, move.drone, "does not exist on this map;"
                             " its move was ignored.")
            elif move.drone in orders:
                self._report(turn, move.drone, "has a second move in the same"
                             f" turn; {move.target} was ignored.")
            else:
                orders[move.drone] = move.target
        return orders

    def _scold_finished(self, turn: int, orders: dict[int, str]) -> None:
        """Ignore moves of finished drones, with one warning per drone."""
        for drone in orders:
            pilot = self._pilots[drone]
            if pilot.fate and not pilot.scolded:
                pilot.scolded = True
                state = ("delivered" if pilot.fate is Fate.DELIVERED
                         else "destroyed")
                self._report(turn, drone, f"was already {state};"
                             " its later moves are ignored.")

    def _plan(self, turn: int, pilot: _Pilot, target: str | None) -> None:
        """Give one drone its leg, decided from the start of the turn."""
        if pilot.link:
            self._plan_on_link(turn, pilot, pilot.link, target)
        elif target is None or pilot.fate:
            pilot.legs.append(Leg(LegKind.WAIT, pilot.zone, pilot.zone))
        elif target in self._map.zones:
            self._plan_to_zone(turn, pilot, target)
        else:
            self._plan_to_link(turn, pilot, target)

    def _plan_on_link(self, turn: int, pilot: _Pilot, link: Link,
                      target: str | None) -> None:
        """Arrive, hover or crash from the middle of a crossing."""
        if target == pilot.target:
            pilot.legs.append(Leg(LegKind.ARRIVE, pilot.zone, pilot.target))
            return
        pilot.legs.append(Leg(LegKind.HOVER, pilot.zone, pilot.target))
        if target is None or target == pilot.link_name \
                or self._named_link(target) == link:
            self._report(turn, pilot.drone, f"hovered between {pilot.zone} and"
                         f" {pilot.target} instead of arriving.")
        else:
            self._destroy(turn, pilot, BlastKind.ON_THE_SPOT,
                          f"tried to reach {target} while crossing from"
                          f" {pilot.zone} to {pilot.target}.")

    def _plan_to_zone(self, turn: int, pilot: _Pilot, target: str) -> None:
        """Fly to a neighboring zone in one turn."""
        here = pilot.zone
        if target == here:
            pilot.legs.append(Leg(LegKind.WAIT, here, here))
            self._report(turn, pilot.drone,
                         f"moved to {here}, where it already was.")
        elif self._map.link_between(here, target) is None:
            pilot.legs.append(Leg(LegKind.WAIT, here, here))
            self._destroy(turn, pilot, BlastKind.ON_THE_SPOT,
                          f"tried to jump from {here} to {target},"
                          " which are not connected.")
        else:
            pilot.legs.append(Leg(LegKind.FLY, here, target))
            if self._map.zones[target].kind is ZoneType.RESTRICTED:
                self._report(turn, pilot.drone, f"entered {target} in one"
                             " turn, but restricted zones take two.")

    def _plan_to_link(self, turn: int, pilot: _Pilot, name: str) -> None:
        """Start a two-turn crossing."""
        here = pilot.zone
        link = self._named_link(name)
        if link and here in (link.first, link.second):
            pilot.target = link.other(here)
            if self._map.zones[pilot.target].kind is not ZoneType.RESTRICTED:
                self._report(turn, pilot.drone, f"took two turns to enter"
                             f" {pilot.target}, which is not restricted.")
        elif link:
            pilot.legs.append(Leg(LegKind.WAIT, here, here))
            self._destroy(turn, pilot, BlastKind.ON_THE_SPOT,
                          f"tried to take {name}, which does not touch"
                          f" {here}.")
            return
        else:
            link = self._guess_link(turn, pilot, name)
            if link is None:
                pilot.legs.append(Leg(LegKind.WAIT, here, here))
                self._destroy(turn, pilot, BlastKind.ON_THE_SPOT,
                              f"headed for {name}, which is not on the map.")
                return
            pilot.target = link.other(here)
        pilot.link, pilot.link_name = link, name
        pilot.legs.append(Leg(LegKind.DEPART, here, pilot.target))

    def _named_link(self, name: str) -> Link | None:
        """Find the link called '<zone1>-<zone2>', in either order."""
        first, dash, second = name.partition("-")
        return self._map.link_between(first, second) if dash else None

    def _guess_link(self, turn: int, pilot: _Pilot, name: str) -> Link | None:
        """Understand an odd link name from where the drone goes next."""
        for orders in self._orders[turn:]:
            target = orders.get(pilot.drone)
            if target is None or target == name:
                continue
            zone = self._map.zones.get(target)
            if zone and zone.kind is ZoneType.RESTRICTED:
                return self._map.link_between(pilot.zone, target)
            return None
        return None

    # ----------------------------------------------------------- crowding

    def _check_links(self, turn: int, active: list[_Pilot]) -> None:
        """Destroy the newest drones on links above their capacity."""
        users: dict[Link, list[_Pilot]] = defaultdict(list)
        for pilot in active:
            leg = pilot.legs[-1]
            if leg.kind in self._STARTS or leg.kind is LegKind.HOVER:
                link = self._map.link_between(leg.origin, leg.target)
                if link:
                    users[link].append(pilot)
        for link, pilots in users.items():
            newcomers = [p for p in pilots
                         if p.legs[-1].kind in self._STARTS]
            extra = max(0, len(pilots) - link.capacity)
            for pilot in newcomers[::-1][:extra]:
                self._destroy(turn, pilot, BlastKind.ALONG_LINK,
                              f"crashed on {link.first}-{link.second}, which"
                              f" holds {link.capacity} at a time.")

    def _check_zones(self, turn: int, active: list[_Pilot]) -> None:
        """Destroy arrivals in blocked zones and in full ones."""
        guests: dict[str, list[_Pilot]] = defaultdict(list)
        for pilot in active:
            leg = pilot.legs[-1]
            arriving = leg.kind in self._ARRIVALS and pilot.blast is None
            if arriving and self._map.zones[leg.target].kind \
                    is ZoneType.BLOCKED:
                self._destroy(turn, pilot, BlastKind.ON_ARRIVAL,
                              f"flew into {leg.target}, which is blocked.")
            elif arriving:
                guests[leg.target].append(pilot)
            elif leg.kind is LegKind.WAIT:
                guests[leg.target].insert(0, pilot)
        for name, pilots in guests.items():
            capacity = self._map.zones[name].capacity
            if capacity is None:
                continue
            for pilot in pilots[capacity:]:
                if pilot.blast is None:
                    self._destroy(turn, pilot, BlastKind.ON_ARRIVAL,
                                  f"crashed at {name}, which holds"
                                  f" {capacity} at a time.")

    def _settle(self, pilot: _Pilot) -> None:
        """Save where the drone is once the turn is over."""
        leg = pilot.legs[-1]
        if pilot.blast is None and leg.kind in self._ARRIVALS:
            pilot.zone, pilot.link = leg.target, None
            if pilot.zone == self._map.end:
                pilot.fate = Fate.DELIVERED

    def _strand_the_rest(self) -> None:
        """Mark every drone that stopped somewhere else as stranded."""
        for pilot in self._pilots.values():
            if pilot.fate is None:
                pilot.fate = Fate.STRANDED
                place = (f"between {pilot.zone} and {pilot.target}"
                         if pilot.link else f"at {pilot.zone}")
                self._report(len(self._log.turns), pilot.drone, f"never"
                             f" reached {self._map.end}; it stopped {place}.",
                             fatal=True)

    # ------------------------------------------------------------ records

    def _destroy(self, turn: int, pilot: _Pilot, kind: BlastKind,
                 text: str) -> None:
        """Blow a drone up and say why."""
        pilot.fate, pilot.blast = Fate.DESTROYED, Blast(turn, kind)
        self._report(turn, pilot.drone, text, fatal=True)

    def _report(self, turn: int, drone: int, text: str,
                fatal: bool = False) -> None:
        """Write down a problem."""
        self._problems.append(
            Problem(turn, drone, f"Turn {turn}: D{drone} {text}", fatal))
