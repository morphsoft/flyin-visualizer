"""Fixtures that open show windows off-screen."""

from collections.abc import Callable, Iterator
from typing import Any

import pytest

from ..errors import GraphicsError
from ..flyonvisuals import FlyInVisualizer
from ..mapfile import MapParser
from ..scene.window import ShowWindow
from ..show import Settings, ShowData
from .helpers import DEMO_MAPS, DEMO_OUTPUTS, OpenShow, OpenText

Opener = Callable[..., ShowWindow]


@pytest.fixture
def open_data() -> Iterator[Opener]:
    """Open prepared shows and close whatever is left open."""
    opened: list[ShowWindow] = []

    def opener(data: ShowData, size: tuple[int, int] = (1280, 720),
               **settings: Any) -> ShowWindow:
        chosen = {"quality": "auto", "muted": True,
                  "reduced_effects": False, **settings}
        try:
            show = ShowWindow(data, Settings(**chosen), True, size)
        except GraphicsError as error:
            pytest.skip(str(error))
        opened.append(show)
        return show
    yield opener
    for show in opened:
        show.close()


@pytest.fixture
def open_show(open_data: Opener) -> OpenShow:
    """Open a demo flight by name."""
    def opener(map_name: str, case: str, **settings: Any) -> ShowWindow:
        output = DEMO_OUTPUTS / f"{map_name}__{case}.txt"
        engine = FlyInVisualizer(DEMO_MAPS / f"{map_name}.txt",
                                 output.read_text(encoding="utf-8"))
        return open_data(engine.data, **settings)
    return opener


@pytest.fixture
def open_text(open_data: Opener) -> OpenText:
    """Open a flight given as text."""
    def opener(map_text: str, output: str) -> ShowWindow:
        return open_data(
            ShowData.prepare(MapParser().parse_text(map_text), output))
    return opener
