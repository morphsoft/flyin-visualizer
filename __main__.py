"""Command line: python -m visual_engine MAP_FILE OUTPUT_FILE."""

import argparse
import sys
from pathlib import Path

from .errors import VisualizerError
from .flyonvisuals import FlyInVisualizer


def read_output(path: str | Path) -> str:
    """Read a saved output; some Windows shells save it as UTF-16."""
    raw = Path(path).read_bytes()
    wide = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    text = raw.decode("utf-16" if wide else "utf-8-sig", errors="replace")
    return text.replace("\r\n", "\n")


def main() -> int:
    """Run the visualizer and return the exit code."""
    parser = argparse.ArgumentParser(
        prog="python -m visual_engine",
        description="Watch a finished Fly-in simulation.")
    parser.add_argument("map_file")
    parser.add_argument("output_file")
    parser.add_argument("--quality", choices=("auto", "high", "low"),
                        default="auto")
    parser.add_argument("--muted", action="store_true")
    parser.add_argument("--reduced-effects", action="store_true",
                        help="no screen shake and no flashes")
    options = parser.parse_args()
    try:
        # The map comes first: its errors matter more than a missing output.
        engine = FlyInVisualizer(options.map_file, "")
        engine = FlyInVisualizer(
            options.map_file, read_output(options.output_file),
            quality=options.quality, muted=options.muted,
            reduced_effects=options.reduced_effects)
        engine.run()
    except (VisualizerError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
