"""Tests for the home-made sounds."""

import io
import wave
from array import array

import pytest

from ..synth import Synth


@pytest.mark.parametrize("name", Synth.NAMES)
def test_sounds_are_valid_and_audible(name: str) -> None:
    with wave.open(io.BytesIO(Synth().render(name))) as file:
        assert (file.getnchannels(), file.getsampwidth()) == (1, 2)
        assert file.getframerate() == 22050
        data = array("h", file.readframes(file.getnframes()))
    assert 0.04 <= len(data) / 22050 <= 2.5
    assert 2000 < max(map(abs, data)) <= 32000


def test_hum_loops_without_a_click() -> None:
    with wave.open(io.BytesIO(Synth().render("hum"))) as file:
        data = array("h", file.readframes(file.getnframes()))
    assert abs(data[0] - data[-1]) < 3000
