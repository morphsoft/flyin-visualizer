"""Errors a host program can catch."""


class VisualizerError(Exception):
    """Base class of every error raised on purpose by the visualizer."""


class MapError(VisualizerError):
    """The map file cannot be read or breaks the format."""

    def __init__(self, cause: str, line: int | None = None) -> None:
        """Remember the cause and, when known, the line number."""
        self.cause = cause
        self.line = line
        super().__init__(cause if line is None else f"line {line}: {cause}")


class GraphicsError(VisualizerError):
    """The show window cannot be opened."""
