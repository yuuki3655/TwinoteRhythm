"""Meters: what a bar is, and where its lines are drawn on the playfield."""
import re
from dataclasses import dataclass
from fractions import Fraction

from .errors import SongError
from .timing import fmt_beat, to_beats

MAX_NUMERATOR = 32
MAX_METER_BARS = 127        # song.inc MAX_METER_BARS
_METER = re.compile(r"^\s*(\d+)\s*/\s*(1|2|4|8)\s*$")


@dataclass(frozen=True)
class Meter:
    """A meter. `lines`: the 8ths from each line of a bar to the next one (the
    first is the bar line, the others are beat lines)."""
    text: str
    lines: tuple[int, ...]

    @property
    def beats(self) -> Fraction:
        """The length of a bar, in beats (quarter notes)."""
        return Fraction(sum(self.lines), 2)


DEFAULT_METER = Meter("4/4", (2, 2, 2, 2))


def parse_meter(value, groups=None) -> Meter:
    """ "7/8" and groups in its unit, (2, 2, 3) -> a Meter.

    Without groups there is a line every quarter; in /8 meters every dotted
    quarter if the numerator is a multiple of 3 (6/8), and with an odd
    numerator the last line's group is 3 long (7/8 = 2+2+3).
    """
    m = _METER.match(value) if isinstance(value, str) else None
    if not m or not 1 <= int(m[1]) <= MAX_NUMERATOR:
        raise SongError(f"meter must be like \"3/4\" (1-{MAX_NUMERATOR} over 1, 2, 4 or 8), got {value!r}")
    n, unit = int(m[1]), 8 // int(m[2])     # unit: 8ths
    if groups is not None:
        try:
            groups = tuple(groups)
        except TypeError:
            groups = ()
        if (not groups or any(not isinstance(g, int) or isinstance(g, bool) or g < 1 for g in groups)
                or sum(groups) != n):
            raise SongError(f"meter {n}/{m[2]}: groups must be positive ints that add up to {n}")
        lines = tuple(g * unit for g in groups)
    elif unit > 1:
        lines = (2,) * (n * unit // 2)
    elif n % 3 == 0:
        lines = (3,) * (n // 3)
    elif n % 2 == 0:
        lines = (2,) * (n // 2)
    else:
        lines = (2,) * ((n - 3) // 2) + (3,) if n > 1 else (1,)
    return Meter(f"{n}/{m[2]}", lines)


def meter_of_beats(beats) -> Meter:
    """The meter of `beats_per_bar`: 3 -> 3/4, 3.5 -> 7/8."""
    try:
        b = to_beats(beats)
    except (TypeError, ValueError):
        b = Fraction(0)
    if b <= 0 or (b * 2).denominator != 1:
        raise SongError(f"beats_per_bar must be a positive number of 8ths, got {beats!r}")
    return parse_meter(f"{b}/4" if b.denominator == 1 else f"{b * 2}/8")


@dataclass(frozen=True)
class Change:
    beat: Fraction
    bar: Fraction       # bars before it
    meter: Meter


class MeterMap:
    """The song's meters, in order. Bar 1 starts at beat `pickup`."""

    def __init__(self, first: Meter, pickup=0):
        try:
            self.pickup = to_beats(pickup)
        except (TypeError, ValueError):
            self.pickup = Fraction(-1)
        if not 0 <= self.pickup < first.beats or (self.pickup * 2).denominator != 1:
            raise SongError(f"pickup must be a number of 8ths (in beats), shorter than a {first.text} bar, "
                            f"got {pickup!r}")
        self.changes = [Change(self.pickup, Fraction(0), first)]

    def add(self, meter: Meter, beat):
        beat = to_beats(beat)
        last = self.changes[-1]
        where = f"meter {meter.text} at beat {fmt_beat(beat)}"
        if beat == last.beat and len(self.changes) == 1:
            raise SongError(f"{where}: give the first meter to Song(meter=...)")
        if beat <= last.beat:
            raise SongError(f"{where}: after the one at beat {fmt_beat(last.beat)}; write them in order")
        bars = (beat - last.beat) / last.meter.beats
        if bars.denominator != 1:
            raise SongError(f"{where}: in the middle of a {last.meter.text} bar "
                            f"(they start at beat {fmt_beat(last.beat)})")
        self.changes.append(Change(beat, last.bar + bars, meter))

    def bar(self, n) -> Fraction:
        """Beat where bar `n` starts (bars count from 1)."""
        before = to_beats(n) - 1
        at = next((c for c in reversed(self.changes) if c.bar <= before), self.changes[0])
        return at.beat + (before - at.bar) * at.meter.beats

    @property
    def is_default(self) -> bool:
        """The same lines as a song without a meter map."""
        return self.pickup == 0 and all(c.meter.lines == DEFAULT_METER.lines for c in self.changes)

    def entries(self) -> list[tuple[int, Change]]:
        """song.inc `meter`s: (bars, the change it belongs to); 0 bars = to the end."""
        out = []
        runs = [c for i, c in enumerate(self.changes)       # the same lines go on: one entry
                if i == 0 or c.meter.lines != self.changes[i - 1].meter.lines]
        for c, after in zip(runs, runs[1:]):
            bars = int(after.bar - c.bar)
            while bars > 0:
                out.append((min(bars, MAX_METER_BARS), c))
                bars -= MAX_METER_BARS
        return out + [(0, runs[-1])]
