"""Tests for judging flights against the rules."""

import pytest

from ..referee import Blast, BlastKind, Fate
from .helpers import LINE_MAP, PDF_MAP, judge


WIDE = LINE_MAP.replace("s-a", "s-a [max_link_capacity=2]")
SPOT, LINK, ARRIVAL = (BlastKind.ON_THE_SPOT, BlastKind.ALONG_LINK,
                       BlastKind.ON_ARRIVAL)


@pytest.mark.parametrize("output, warnings", [
    ("D1-a\nD1-a-r\nD1-r\nD1-e", 0),
    ("D1-a\nD1-r-a\nD1-r\nD1-e", 0),            # link named backwards
    ("D1-a\nD1-tunnel\nD1-r\nD1-e", 0),         # odd name, clear meaning
    ("D1-a\nD1-r\nD1-e", 1),                    # restricted in one turn
    ("D1-a\nD1-a-r\n\nD1-r\nD1-e", 1),          # hovers silently
    ("D1-a\nD1-a-r\nD1-a-r\nD1-r\nD1-e", 1),    # hovers by name
    ("D1-s-a\nD1-a\nD1-a-r\nD1-r\nD1-e", 1),    # slow link, normal zone
    ("D1-a D9-a\nD1-a-r\nD1-r\nD1-e", 1),       # unknown drone
    ("D1-a D1-x\nD1-a-r\nD1-r\nD1-e", 1),       # second move in a turn
    ("D1-a\nD1-a-r\nD1-r\nD1-e\nD1-r", 1),      # move after delivery
    ("D1-s\nD1-a\nD1-a-r\nD1-r\nD1-e", 1),      # "moves" to where it is
])
def test_delivered(output: str, warnings: int) -> None:
    verdict = judge(output)
    assert verdict.flights[0].fate is Fate.DELIVERED
    assert verdict.warnings == warnings


@pytest.mark.parametrize("output, blast", [
    ("D1-x", Blast(1, ARRIVAL)),                # blocked
    ("D1-r", Blast(1, SPOT)),                   # not connected
    ("D1-nowhere", Blast(1, SPOT)),             # unknown name
    ("D1-a-r", Blast(1, SPOT)),                 # link does not touch it
    ("D1-a\nD1-a-r\nD1-a", Blast(3, SPOT)),     # turns back
    ("D1-a\nD1-a-r\nD1-e", Blast(3, SPOT)),     # overshoots
])
def test_destroyed(output: str, blast: Blast) -> None:
    flight = judge(output).flights[0]
    assert (flight.fate, flight.blast) == (Fate.DESTROYED, blast)
    assert len(flight.legs) == blast.turn


def test_crowded_link_and_zone_take_the_highest_id() -> None:
    link = judge("D2-a D1-a", 2)
    zone = judge("D2-a D1-a", 2, WIDE)
    assert link.flights[1].blast == Blast(1, LINK)
    assert zone.flights[1].blast == Blast(1, ARRIVAL)
    assert link.flights[0].blast is None and zone.flights[0].blast is None


def test_newcomer_loses_to_a_waiting_drone() -> None:
    assert judge("D2-a\nD1-a", 2).flights[0].blast == Blast(2, ARRIVAL)


def test_destroyed_drone_frees_its_place_next_turn() -> None:
    late = judge("D1-a\nD1-nowhere\nD2-a\nD2-a-r\nD2-r\nD2-e", 2)
    assert late.flights[1].fate is Fate.DELIVERED
    same = judge("D1-a\nD1-nowhere D2-a", 2)
    assert same.flights[1].blast == Blast(2, ARRIVAL)


def test_pdf_queue_for_a_restricted_link_is_clean() -> None:
    verdict = judge(
        "D1-a\nD1-a-r D2-a\nD1-r D2-a-r\nD1-e D2-r\nD2-e", 2)
    assert (verdict.delivered, verdict.problems) == (2, ())


def test_hovering_drone_still_fills_the_link() -> None:
    verdict = judge("D1-a\nD1-a-r D2-a\nD2-a-r", 2)
    assert verdict.flights[1].blast == Blast(3, LINK)


def test_stranded_everywhere() -> None:
    nothing = judge("", 2)
    assert (nothing.turns, nothing.lost) == (0, 2)
    assert nothing.flights[0].fate is Fate.STRANDED
    assert judge("D1-a\nD1-a-r").flights[0].fate is Fate.STRANDED


def test_pdf_sample_output_and_wording() -> None:
    verdict = judge("D1-roof1 D2-corridorA\nD1-roof2 D2-tunnelB\n"
                    "D1-goal D2-goal", 5, PDF_MAP)
    assert (verdict.delivered, verdict.lost, verdict.warnings) == (2, 3, 1)
    assert verdict.problems[0].text == (
        "Turn 1: D1 entered roof1 in one turn, but restricted zones take two.")
