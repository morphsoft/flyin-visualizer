"""Plays whole shows, the way a viewer would."""

from pathlib import Path

import pytest

from ..timeline import TURN_SECONDS
from .helpers import DEMOS, LINE_MAP, OpenShow, OpenText


@pytest.mark.parametrize("pair", DEMOS, ids=lambda pair: str(pair[1].stem))
def test_every_demo_plays_to_the_end_in_every_view(
        open_show: OpenShow, pair: tuple[Path, Path]) -> None:
    show = open_show(pair[0].stem, pair[1].stem.split("__")[1], muted=True)
    for key in ("v", "v", "c"):     # 2D, 3D, ride
        show.messenger.send(key)
        show.player.replay()
        show.play_for(show.data.timeline.length * TURN_SECONDS + 1, fps=10)
        assert show.player.ended and not show.player.playing


def test_hundred_lost_drones_still_run(open_text: OpenText) -> None:
    show = open_text(
        LINE_MAP.replace("nb_drones: 2", "nb_drones: 100"), "")
    show.play_for(8)
    assert show.player.ended


def test_nothing_is_printed(capfd: pytest.CaptureFixture[str],
                            open_show: OpenShow) -> None:
    open_show("line", "stranded").step(5)
    assert capfd.readouterr().out == ""
