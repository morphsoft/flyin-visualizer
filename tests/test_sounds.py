"""Tests for playing sounds."""

import tempfile
from pathlib import Path

import pytest

from ..synth import Synth
from .helpers import LINE_MAP, OpenShow, OpenText


def test_playing_sounds_but_scrubbing_is_silent(open_show: OpenShow) -> None:
    show = open_show("01_linear_path", "success", muted=True)
    show.player.toggle()
    show.player.seek(2.0)
    show.step(3)
    show.player.nudge(-1.0)
    show.step(3)
    assert show.sounds.played == []
    show.player.replay()
    show.play_for(60)
    assert show.sounds.played[-1] == "win"


def test_temporary_files_are_removed(open_show: OpenShow) -> None:
    show = open_show("line", "stranded", muted=True)
    folder = show.sounds.folder
    assert any(folder.iterdir())
    show.close()
    assert not folder.exists()


def test_files_are_removed_even_while_sounds_play(
        open_show: OpenShow) -> None:
    show = open_show("line", "stranded", muted=False)
    show.sounds.set_hum(0.0, 1.0)
    for name in Synth.NAMES:
        show.sounds.play(name)
    show.step(3)
    folder = show.sounds.folder
    show.close()
    assert not folder.exists()


def test_a_crowd_plays_each_sound_three_times_at_most(
        open_text: OpenText) -> None:
    show = open_text(
        LINE_MAP.replace("nb_drones: 2", "nb_drones: 30"),
        " ".join(f"D{n}-a" for n in range(1, 31)))
    show.play_for(0.3)
    assert show.sounds.played.count("launch") == 3


def test_m_mutes_and_says_so(open_show: OpenShow) -> None:
    show = open_show("line", "stranded", muted=True)
    show.step()
    assert "muted" in show.hud.read("title")
    show.messenger.send("m")
    show.step()
    assert not show.sounds.muted
    assert "muted" not in show.hud.read("title")
    show.messenger.send("m")
    assert show.sounds.muted


def test_buttons_click(open_show: OpenShow) -> None:
    show = open_show("line", "stranded", muted=True)
    show.click(*show.hud.position("faster"))
    assert show.sounds.played == ["click"]


def test_a_full_disk_only_means_silence(
        open_show: OpenShow, monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path) -> None:
    def fail() -> str:
        raise OSError("disk quota exceeded")
    monkeypatch.setattr(tempfile, "gettempdir", fail)
    monkeypatch.chdir(tmp_path)
    show = open_show("line", "stranded", muted=False)
    show.play_for(1.0)
    assert show.player.time > 0
    precious = tmp_path / show.sounds.folder    # somebody else's folder
    precious.mkdir()
    show.close()
    assert precious.exists()
