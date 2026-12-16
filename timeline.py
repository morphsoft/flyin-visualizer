"""Turns a verdict into a show: where everything is at any moment.

Time is measured in turns. Turn n (counted from 1) fills the time from
n - 1 to n. Nothing here remembers the past, so the show can be rewound.
"""

import math
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from typing import NamedTuple

from .layout import Layout, Point
from .mapfile import ZoneMap
from .referee import (
    BlastKind, Fate, Flight, Leg, LegKind, Problem, Verdict,
)

TURN_SECONDS = 2.2
SAMPLES_PER_TURN = 25
FLOAT_HEIGHT = 1.3          # how high a drone hovers above a pad
SLOTS_PER_LAYER = 7
SLOT_RADIUS, SLOT_LAYER = 1.6, 1.5
LANE_WIDTH = 1.4
BLAST_MOMENT = {
    BlastKind.ON_THE_SPOT: 0.35,
    BlastKind.ALONG_LINK: 0.5,
    BlastKind.ON_ARRIVAL: 0.95,
}
ALARM, STRANDED_ALARM = 0.3, 0.65
MESSAGE_TURNS = 1.5


class Event(NamedTuple):
    """A sound or a jolt at one moment. Drone 0 means nobody's."""

    time: float
    name: str
    drone: int


def ease(part: float) -> float:
    """Start and stop gently."""
    return part * part * (3 - 2 * part)


def mix(a: Point, b: Point, part: float) -> Point:
    """Blend two points."""
    return Point(a.x + (b.x - a.x) * part, a.y + (b.y - a.y) * part,
                 a.z + (b.z - a.z) * part)


def add(a: Point, b: Point) -> Point:
    """Add two points."""
    return Point(a.x + b.x, a.y + b.y, a.z + b.z)


def slot_offset(slot: int) -> Point:
    """Place a drone on a pad: layers of one in the middle, six around."""
    layer, seat = divmod(slot, SLOTS_PER_LAYER)
    height = FLOAT_HEIGHT + layer * SLOT_LAYER
    if seat == 0:
        return Point(0, 0, height)
    angle = math.pi / 3 * seat
    return Point(SLOT_RADIUS * math.cos(angle),
                 SLOT_RADIUS * math.sin(angle), height)


@dataclass(frozen=True)
class _Hop:
    """The geometry of one leg: a stretch of curve plus sideways offsets."""

    curve: tuple[Point, ...]
    begin: float
    finish: float
    leave: Point
    lane: Point
    land: Point

    def at(self, part: float) -> Point:
        """Return the position after a part (0 to 1) of the turn."""
        along = self.begin + (self.finish - self.begin) * ease(part)
        if len(self.curve) == 1:
            return add(self.curve[0], self.leave)
        spot = along * (len(self.curve) - 1)
        index = min(int(spot), len(self.curve) - 2)
        here = mix(self.curve[index], self.curve[index + 1], spot - index)
        if along < 0.5:
            offset = mix(self.leave, self.lane, ease(along * 2))
        else:
            offset = mix(self.lane, self.land, ease(along * 2 - 1))
        length = math.dist(self.curve[0], self.curve[-1])
        lift = math.sin(math.pi * along) * min(0.06 * length, 3.0)
        return add(add(here, offset), Point(0, 0, lift))


class DronePath:
    """One drone's whole journey."""

    def __init__(self, flight: Flight, hops: list[_Hop],
                 start: tuple[str, Point], blast_time: float | None,
                 panic_time: float | None, warnings: list[float]) -> None:
        """Store the journey; Timeline works out the arguments."""
        self.drone = flight.drone
        self.flight = flight
        self.blast_time = blast_time
        self.panic_time = panic_time
        self._hops = hops
        self._start_name, self._start = start
        self._warnings = warnings
        self._end = float(len(flight.legs))
        if flight.blast and blast_time is not None:
            self._end = blast_time
        last = int(self._end * SAMPLES_PER_TURN)
        times = [i / SAMPLES_PER_TURN for i in range(last + 1)]
        if times[-1] < self._end:
            times.append(self._end)
        self.samples = tuple((self.position(t), t) for t in times)
        self.landings = tuple(
            (turn + 0.92, leg.target) for turn, leg in enumerate(flight.legs)
            if self._lands(turn, leg))

    def position(self, time: float) -> Point:
        """Return where the drone is; it freezes once its story ends."""
        if not self._hops:
            return self._start
        time = min(max(time, 0.0), self._end)
        index = min(int(time), len(self._hops) - 1)
        return self._hops[index].at(time - index)

    def leg_at(self, time: float) -> Leg | None:
        """Return the current leg, or None once the story has ended."""
        if time >= self._end:
            return None
        return self.flight.legs[max(int(time), 0)]

    def next_stop(self, time: float) -> str | None:
        """Return the zone the drone is flying to, if it is flying."""
        leg = self.leg_at(time)
        return leg.target if leg and leg.kind is not LegKind.WAIT else None

    def arrival_time(self, time: float) -> float:
        """Return when the current hop ends."""
        if self.next_stop(time) is None:
            return time
        turn = int(max(time, 0.0))
        legs = self.flight.legs
        while legs[turn].kind in (LegKind.DEPART, LegKind.HOVER) \
                and turn + 1 < len(legs):
            turn += 1
        return min(turn + 1.0, self._end)

    def status(self, time: float) -> str:
        """Say in a few words what the drone is doing."""
        name = f"D{self.drone}"
        leg = self.leg_at(time)
        if leg is None:
            if self.is_home(time):
                return f"{name} delivered at {self.flight.legs[-1].target}"
            state = "LOST" if self.is_lost(time) else "stranded"
            return f"{name} {state} at {self._last_place()}"
        if leg.kind is LegKind.WAIT:
            if self.is_home(time):
                return f"{name} delivered at {leg.target}"
            return f"{name} waiting at {leg.target}"
        note = {LegKind.DEPART: " crossing 1/2", LegKind.ARRIVE:
                " crossing 2/2", LegKind.HOVER: " hovering"}
        return (f"{name} {leg.origin} > {leg.target}"
                f"{note.get(leg.kind, '')}")

    def is_home(self, time: float) -> bool:
        """Tell whether the drone has reached the end zone for good."""
        if self.flight.fate is not Fate.DELIVERED:
            return False
        leg = self.leg_at(time)
        return leg is None or (
            leg.kind is LegKind.WAIT
            and any(landed <= time and zone == leg.target
                    for landed, zone in self.landings)
            and self._stays_put(int(time)))

    def is_lost(self, time: float) -> bool:
        """Tell whether the drone has been destroyed by now."""
        return self.blast_time is not None and time >= self.blast_time

    def has_warning(self, time: float) -> bool:
        """Tell whether the drone has broken a minor rule by now."""
        return any(moment <= time for moment in self._warnings)

    def _stays_put(self, turn: int) -> bool:
        """Tell whether the drone never moves again from this turn on."""
        return all(leg.kind is LegKind.WAIT
                   for leg in self.flight.legs[turn:])

    def _lands(self, turn: int, leg: Leg) -> bool:
        """Tell whether a leg ends with a safe landing."""
        crashed = self.flight.blast and self.flight.blast.turn == turn + 1
        return not crashed and leg.kind in (LegKind.FLY, LegKind.ARRIVE)

    def _last_place(self) -> str:
        """Name the zone or the link where the drone was lost."""
        if not self.flight.legs:
            return self._start_name
        leg, blast = self.flight.legs[-1], self.flight.blast
        if leg.kind in (LegKind.DEPART, LegKind.HOVER) \
                or (blast and blast.kind is BlastKind.ALONG_LINK):
            return f"{leg.origin}-{leg.target}"
        return leg.target


class Timeline:
    """The whole show: every path, every event, and how long it lasts."""

    def __init__(
            self, zones: ZoneMap, layout: Layout, verdict: Verdict) -> None:
        """Work out everything in advance."""
        self.turns = verdict.turns
        self._verdict = verdict
        blasts = self._blast_times(verdict)
        self._moments = [self._moment(p, blasts) for p in verdict.problems]
        hops = _Choreographer(zones, layout, verdict).hops()
        self.paths: dict[int, DronePath] = {}
        for index, flight in enumerate(verdict.flights):
            blast = blasts.get(flight.drone)
            alarm = ALARM if flight.blast else STRANDED_ALARM
            panic = None if blast is None else max(0.0, blast - alarm)
            warnings = [
                moment for moment, problem in
                zip(self._moments, verdict.problems)
                if problem.drone == flight.drone and not problem.fatal]
            self.paths[flight.drone] = DronePath(
                flight, hops[flight.drone],
                (zones.start,
                 add(layout.pads[zones.start], slot_offset(index))),
                blast, panic, warnings)
        self.last_blast = max(blasts.values(), default=None)
        self.length = self.turns + 0.9
        if self.last_blast is not None:
            self.length = max(self.length, self.last_blast + 1.5)
        self.marks = tuple(sorted(
            (moment, problem.fatal) for moment, problem in
            zip(self._moments, verdict.problems)))
        self.events = tuple(sorted(self._events()))
        ordered = sorted(zip(self._moments, (
            problem.text for problem in verdict.problems)))
        self._message_times = [moment for moment, _ in ordered]
        self._message_texts = [text for _, text in ordered]

    def messages(self, time: float) -> list[str]:
        """Return the sentences about recent problems."""
        last = bisect_right(self._message_times, time)
        first = bisect_right(self._message_times, time - MESSAGE_TURNS)
        return self._message_texts[first:last]

    @staticmethod
    def _blast_times(verdict: Verdict) -> dict[int, float]:
        """Decide when each lost drone blows up."""
        times = {f.drone: f.blast.turn - 1 + BLAST_MOMENT[f.blast.kind]
                 for f in verdict.flights if f.blast}
        stranded = [f.drone for f in verdict.flights
                    if f.fate is Fate.STRANDED]
        pause = min(0.2, 1.15 / max(1, len(stranded)))
        for index, drone in enumerate(stranded):
            times[drone] = verdict.turns + STRANDED_ALARM + index * pause
        return times

    @staticmethod
    def _moment(problem: Problem, blasts: dict[int, float]) -> float:
        """Decide when a problem shows on the timeline."""
        if problem.fatal:
            return blasts[problem.drone]
        return max(0.0, problem.turn - 0.5)

    def _events(self) -> list[Event]:
        """List every sound of the show."""
        events = [Event(float(t), "tick", 0) for t in range(self.turns)]
        for path in self.paths.values():
            events += self._flight_events(path)
        if self.last_blast is None:
            events.append(Event(self.turns + 0.2, "win", 0))
        else:
            events.append(Event(self.last_blast + 0.65, "fail", 0))
        return events

    @staticmethod
    def _flight_events(path: DronePath) -> list[Event]:
        """List the sounds of one drone."""
        events = []
        flight, drone = path.flight, path.drone
        for turn, leg in enumerate(flight.legs):
            if leg.kind in (LegKind.FLY, LegKind.DEPART):
                events.append(Event(turn + 0.05, "launch", drone))
            if leg.kind is LegKind.DEPART \
                    and not (flight.blast and flight.blast.turn == turn + 1):
                events.append(Event(turn + 0.95, "crossing", drone))
        for moment, _ in path.landings:
            events.append(Event(moment, "land", drone))
        if flight.fate is Fate.DELIVERED:
            events[-1] = events[-1]._replace(name="deliver")
        if path.blast_time is not None and path.panic_time is not None:
            events.append(Event(path.panic_time, "alarm", drone))
            events.append(Event(path.blast_time, "boom", drone))
        return events


class _Choreographer:
    """Hands out places on pads and lanes on links, so nobody overlaps."""

    def __init__(
            self, zones: ZoneMap, layout: Layout, verdict: Verdict) -> None:
        """Put every drone on the start pad."""
        self._layout = layout
        self._verdict = verdict
        self._slots = {f.drone: i for i, f in enumerate(verdict.flights)}
        self._places = {f.drone: zones.start for f in verdict.flights}
        self._lanes: dict[int, int] = {}
        self._hops: dict[int, list[_Hop]] = {
            f.drone: [] for f in verdict.flights}

    def hops(self) -> dict[int, list[_Hop]]:
        """Work through the turns and return every drone's hops."""
        for turn in range(self._verdict.turns):
            self._play_turn({f.drone: f.legs[turn]
                             for f in self._verdict.flights
                             if turn < len(f.legs)})
        return self._hops

    def _play_turn(self, legs: dict[int, Leg]) -> None:
        """Assign lanes and slots for one turn, then build its hops."""
        self._assign_lanes(legs)
        leaving = dict(self._slots)
        for drone in list(self._places):
            leg = legs.get(drone)
            if leg is None or leg.kind is LegKind.DEPART:
                self._places.pop(drone)     # destroyed earlier, or leaving
        taken: dict[str, set[int]] = defaultdict(set)
        for drone, zone in self._places.items():
            if legs[drone].kind is LegKind.WAIT:
                taken[zone].add(self._slots[drone])
        for drone, leg in legs.items():
            if leg.kind in (LegKind.FLY, LegKind.ARRIVE):
                slot = next(i for i in range(len(self._slots) + 1)
                            if i not in taken[leg.target])
                taken[leg.target].add(slot)
                self._slots[drone], self._places[drone] = slot, leg.target
        for drone, leg in legs.items():
            self._hops[drone].append(
                self._hop(drone, leg, leaving[drone]))

    def _assign_lanes(self, legs: dict[int, Leg]) -> None:
        """Give drones starting on a link the lane nearest its middle."""
        groups: dict[tuple[str, ...], list[int]] = defaultdict(list)
        for drone, leg in legs.items():
            if leg.kind is not LegKind.WAIT:
                groups[tuple(sorted((leg.origin, leg.target)))].append(drone)
        for drones in groups.values():
            starting = [d for d in drones
                        if legs[d].kind in (LegKind.FLY, LegKind.DEPART)]
            for drone in starting:
                busy = {self._lanes[d] for d in drones if d in self._lanes
                        and d not in starting
                        and not (legs[d].kind is LegKind.ARRIVE
                                 and legs[d].origin == legs[drone].origin)}
                busy |= {self._lanes[d]
                         for d in starting[:starting.index(drone)]}
                self._lanes[drone] = next(
                    lane for lane in range(len(drones) + 1)
                    if lane not in busy)

    def _hop(self, drone: int, leg: Leg, old_slot: int) -> _Hop:
        """Build the geometry of one leg."""
        leave = slot_offset(old_slot)
        if leg.kind is LegKind.WAIT:
            pad = (self._layout.pads[leg.origin],)
            return _Hop(pad, 0, 0, leave, leave, leave)
        begin, finish = {
            LegKind.FLY: (0.0, 1.0), LegKind.DEPART: (0.0, 0.5),
            LegKind.HOVER: (0.5, 0.5), LegKind.ARRIVE: (0.5, 1.0),
        }[leg.kind]
        return _Hop(self._layout.curve(leg.origin, leg.target), begin, finish,
                    leave, self._lane_offset(leg, self._lanes[drone]),
                    slot_offset(self._slots[drone]))

    def _lane_offset(self, leg: Leg, lane: int) -> Point:
        """Place a lane: 0 in the middle, then alternating sides."""
        first, last = sorted((leg.origin, leg.target))
        a, b = self._layout.pads[first], self._layout.pads[last]
        length = math.hypot(b.x - a.x, b.y - a.y)
        away = (lane + 1) // 2 * (1 if lane % 2 else -1) * LANE_WIDTH
        return Point((a.y - b.y) / length * away,
                     (b.x - a.x) / length * away, FLOAT_HEIGHT)
