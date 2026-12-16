"""Tests for the demo flights shipped with the package."""

import pytest

from ..mapfile import MapParser
from ..output import OutputParser
from ..referee import Referee, Verdict
from .helpers import DEMO_MAPS, DEMO_OUTPUTS

FAULTS = [
    ("line", "stranded", "never reached e"),
    ("line", "blocked", "which is blocked"),
    ("line", "not_connected", "not connected"),
    ("line", "unknown_name", "not on the map"),
    ("line", "crowded_link", "crashed on s-a"),
    ("line", "turned_back", "while crossing from a to r"),
    ("line", "restricted_too_fast", "restricted zones take two"),
    ("line", "hovering", "hovered between a and r"),
    ("line", "slow_link", "which is not restricted"),
    ("line", "ignored_moves", "does not exist"),
    ("pdf_example", "crowded_zone", "crashed at tunnelB"),
    ("pdf_example", "pdf_sample", "entered roof1 in one turn"),
]


def judge_demo(name: str, case: str) -> Verdict:
    """Judge one of the demo flights."""
    zones = MapParser().parse_file(DEMO_MAPS / f"{name}.txt")
    text = (DEMO_OUTPUTS / f"{name}__{case}.txt").read_text(encoding="utf-8")
    return Referee(zones, OutputParser().parse(text)).judge()


@pytest.mark.parametrize("name", [
    "01_linear_path", "02_capacity_hell", "01_the_impossible_dream"])
def test_success_demos_are_flawless(name: str) -> None:
    verdict = judge_demo(name, "success")
    assert verdict.lost == 0 and verdict.problems == ()


@pytest.mark.parametrize("name, case, word", FAULTS)
def test_fault_demos_show_their_fault(
        name: str, case: str, word: str) -> None:
    assert any(word in p.text for p in judge_demo(name, case).problems)
