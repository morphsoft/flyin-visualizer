"""The playhead: which moment is shown, and how fast time runs."""

from .timeline import TURN_SECONDS

SPEEDS = (0.25, 0.5, 1.0, 2.0, 4.0)


class Player:
    """Plays a show of a given length, measured in turns."""

    def __init__(self, length: float) -> None:
        """Start playing from the first moment."""
        self._length = length
        self._step = SPEEDS.index(1.0)
        self.time = 0.0
        self.playing = True

    @property
    def speed(self) -> float:
        """Return the playback speed; 1 is normal."""
        return SPEEDS[self._step]

    @property
    def ended(self) -> bool:
        """Tell whether the show is on its final moment."""
        return self.time >= self._length

    def advance(self, seconds: float) -> tuple[float, float]:
        """Play for some real seconds and return the stretch covered."""
        before = self.time
        if self.playing:
            self.seek(before + seconds * self.speed / TURN_SECONDS)
            self.playing = not self.ended
        return before, self.time

    def toggle(self) -> None:
        """Pause or resume; at the end, replay."""
        if self.ended:
            self.replay()
        else:
            self.playing = not self.playing

    def replay(self) -> None:
        """Play again from the first moment."""
        self.time = 0.0
        self.playing = True

    def seek(self, time: float) -> None:
        """Jump to a moment without changing whether it plays."""
        self.time = min(max(time, 0.0), self._length)

    def nudge(self, turns: float) -> None:
        """Jump forward, or backward when negative."""
        self.seek(self.time + turns)

    def faster(self) -> None:
        """Pick the next higher speed."""
        self._step = min(self._step + 1, len(SPEEDS) - 1)

    def slower(self) -> None:
        """Pick the next lower speed."""
        self._step = max(self._step - 1, 0)


class SpeedWatch:
    """Notices, once, that the computer is too slow for full quality."""

    _WARM_UP, _WINDOW = 1.0, 3.0    # seconds
    _SLOWEST = 29.0                 # frames per second; spares 30 Hz screens
    _HICCUP = 0.5                   # a longer frame may be a lone stall
    _STALLS = 3                     # this many in a row are no accident

    def __init__(self) -> None:
        """Start watching."""
        self._seconds = 0.0
        self._frames = 0
        self._stalls = 0
        self._done = False

    def feed(self, seconds: float) -> bool:
        """Count one frame; return True when the computer proves slow."""
        if self._done:
            return False
        if seconds > self._HICCUP:
            self._stalls += 1
            self._done = self._stalls >= self._STALLS
            return self._done
        self._stalls = 0
        self._seconds += seconds
        if self._seconds <= self._WARM_UP:
            return False
        self._frames += 1
        watched = self._seconds - self._WARM_UP
        if watched < self._WINDOW:
            return False
        self._done = True
        return self._frames / watched < self._SLOWEST
