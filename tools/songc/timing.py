"""Beats -> frames. Every event's frame comes from its ABSOLUTE beat time.

Lengths are always differences of absolute frames, so rounding errors never
add up over a song (no drift).
"""
from fractions import Fraction

FPS = Fraction("59.7275")  # Game Boy frame rate (VBlank), Hz
# Silence before the music starts and after the last event: 2 seconds each,
# so the player sees the first notes coming and the song doesn't end abruptly.
LEAD_FRAMES = round(2 * FPS)    # 119
TAIL_FRAMES = round(2 * FPS)
MAX_LEAD_FRAMES = 254           # header byte; the driver waits lead + 1 updates


def to_beats(value) -> Fraction:
    """int, Fraction, decimal string ("1.5"), fraction string ("1/3") or float."""
    if isinstance(value, bool):
        raise TypeError(f"not a beat value: {value!r}")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, float):
        # 1/3 as a float becomes exactly 1/3 again.
        return Fraction(value).limit_denominator(1_000_000)
    if isinstance(value, str):
        return Fraction(value.strip())
    raise TypeError(f"not a beat value: {value!r}")


class Clock:
    """Converts beats (quarter notes) to frames for one tempo."""

    def __init__(self, bpm):
        self.bpm = to_beats(bpm)
        if self.bpm <= 0:
            raise ValueError("bpm must be positive")
        self.frames_per_beat = 60 * FPS / self.bpm

    def frame(self, beat) -> int:
        """Absolute frame of an absolute beat: round(seconds * 59.7275)."""
        return round(to_beats(beat) * self.frames_per_beat)

    def span(self, start, end) -> int:
        """Frames between two absolute beats (difference of absolute frames)."""
        return self.frame(end) - self.frame(start)

    def duration(self, beats) -> int:
        """Approximate length of a free-standing duration (sound lengths)."""
        return round(to_beats(beats) * self.frames_per_beat)


def fmt_beat(beat) -> str:
    """4 -> '4', 9/2 -> '4.5', 13/3 -> '4+1/3'."""
    beat = to_beats(beat)
    if beat.denominator == 1:
        return str(beat.numerator)
    d = beat.denominator
    while d % 2 == 0:
        d //= 2
    while d % 5 == 0:
        d //= 5
    if d == 1:  # terminating decimal
        return f"{float(beat):.6f}".rstrip("0").rstrip(".")
    whole = beat.numerator // beat.denominator
    rest = beat - whole
    return f"{whole}+{rest.numerator}/{rest.denominator}" if whole else f"{rest.numerator}/{rest.denominator}"
