"""Tests for the public class and how it behaves inside a host program."""

import subprocess
import sys
from pathlib import Path

import pytest

from .. import FlyInVisualizer, MapError
from ..__main__ import read_output
from .helpers import DEMO_MAPS

LINE_FILE = DEMO_MAPS / "line.txt"


def test_map_errors_come_before_any_window() -> None:
    with pytest.raises(MapError):
        FlyInVisualizer("nowhere.txt", "")


def test_core_never_imports_panda() -> None:
    code = ("import sys, visual_engine.flyonvisuals;"
            "sys.exit(any(m.split('.')[0] in ('panda3d', 'direct')"
            " for m in sys.modules))")
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_no_graphics_gives_a_catchable_error() -> None:
    code = ("from panda3d.core import loadPrcFileData as p;"
            "p('', 'load-display p3nothing\\naux-display');"
            "from visual_engine import FlyInVisualizer, GraphicsError\n"
            "try: FlyInVisualizer(MAP, '').run()\n"
            "except GraphicsError: print('caught')")
    result = subprocess.run(
        [sys.executable, "-c", code.replace("MAP", repr(str(LINE_FILE)))],
        capture_output=True, text=True)
    assert result.stdout == "caught\n"


def test_command_line_reports_errors() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "visual_engine", "nowhere.txt", "x"],
        capture_output=True, text=True)
    assert result.returncode == 1 and "nowhere.txt" in result.stderr


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16"])
def test_output_files_saved_by_any_shell(
        encoding: str, tmp_path: Path) -> None:
    path = tmp_path / "output.txt"
    path.write_text("D1-a\nD1-a-r", encoding=encoding)
    assert read_output(path) == "D1-a\nD1-a-r"
