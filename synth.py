"""Creates every sound of the show from arithmetic. No audio files."""

import io
import math
import random
import sys
import wave
from array import array
from collections.abc import Callable

Voice = Callable[[float], float]    # seconds -> loudness from -1 to 1


class Synth:
    """A tiny synthesizer with one recipe per sound."""

    NAMES = ("tick", "launch", "crossing", "land", "deliver", "alarm",
             "boom", "win", "fail", "click", "hum")
    RATE = 22050
    _LOUDEST = 32000

    def render(self, name: str) -> bytes:
        """Return a sound as the contents of a WAV file."""
        seconds, voice = self._recipe(name)
        samples = array("h", (
            int(self._LOUDEST * max(-1.0, min(1.0, voice(i / self.RATE))))
            for i in range(int(seconds * self.RATE))))
        if sys.byteorder == "big":
            samples.byteswap()
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(self.RATE)
            file.writeframes(samples.tobytes())
        return buffer.getvalue()

    def _recipe(self, name: str) -> tuple[float, Voice]:
        """Return a sound's length and voice."""
        recipes: dict[str, tuple[float, Voice]] = {
            "tick": (0.05, lambda t: math.sin(7500 * t)
                     * math.exp(-t * 90) * 0.25),
            "click": (0.06, lambda t: self._tone(900, t)
                      * math.exp(-t * 70) * 0.3),
            "launch": (0.45, self._whoosh()),
            "land": (0.25, self._notes((523, 784), 0.05, 0.05)),
            "crossing": (0.35, self._notes((330, 330), 0.14, 0.05)),
            "deliver": (0.8, self._notes((523, 659, 784, 1047), 0.07, 0.14)),
            "alarm": (1.3, self._notes((880, 660) * 5, 0.13, 0.07)),
            "boom": (2.2, self._boom()),
            "win": (1.8, self._notes(
                (523, 523, 523, 698, 880, 1047), 0.12, 0.28)),
            "fail": (1.6, self._notes((392, 370, 349, 262), 0.24, 0.22)),
            "hum": (1.0, self._hum),
        }
        return recipes[name]

    @staticmethod
    def _tone(pitch: float, t: float) -> float:
        """Return a soft square wave, the classic 8-bit voice."""
        return math.tanh(3 * math.sin(2 * math.pi * pitch * t))

    def _notes(self, pitches: tuple[int, ...], step: float,
               ring: float) -> Voice:
        """Play notes in a row, each one fading out."""
        def voice(t: float) -> float:
            total = 0.0
            for index, pitch in enumerate(pitches):
                since = t - index * step
                if since > 0:
                    total += self._tone(pitch, since) \
                        * math.exp(-since / ring)
            return total * 0.3
        return voice

    @staticmethod
    def _noise(openness: Voice, seed: int) -> Voice:
        """Return noise; openness (0 to 1) says how bright it is."""
        rng = random.Random(seed)
        level = 0.0

        def voice(t: float) -> float:
            nonlocal level
            level += (rng.uniform(-1, 1) - level) * openness(t)
            return level
        return voice

    def _boom(self) -> Voice:
        """Explode: a crack, a rumble and a falling bass thump."""
        crack = self._noise(lambda t: 0.04 + 0.7 * math.exp(-t * 7), 1)

        def voice(t: float) -> float:
            bass = math.sin(
                2 * math.pi * (38 * t + 7 * (1 - math.exp(-t * 9))))
            return 0.9 * math.tanh(3.2 * crack(t) * math.exp(-t * 2.2)
                                   + 1.5 * bass * math.exp(-t * 2.8))
        return voice

    def _whoosh(self) -> Voice:
        """Speed away."""
        def swell(t: float) -> float:
            return math.sin(math.pi * t / 0.45)
        air = self._noise(lambda t: 0.05 + 0.25 * swell(t), 2)
        return lambda t: air(t) * swell(t) * 0.7

    @staticmethod
    def _hum(t: float) -> float:
        """Spin rotors; whole-number pitches make it loop cleanly."""
        buzz = sum(math.sin(2 * math.pi * 92 * k * t) / k
                   for k in (1, 2, 3, 5))
        return buzz * (0.8 + 0.2 * math.sin(2 * math.pi * 14 * t)) * 0.3
