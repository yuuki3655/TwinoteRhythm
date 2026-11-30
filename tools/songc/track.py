"""Tracks: a timeline of notes in beats, written with a moving cursor."""
from contextlib import contextmanager
from dataclasses import dataclass, replace
from fractions import Fraction

from . import notation
from .errors import SongError
from .instruments import CHANNEL_NAMES, Drum, Instrument, Noise, channel_id
from .pitch import parse_pitch, show_name
from .timing import fmt_beat, to_beats


@dataclass
class Note:
    """A note (or drum hit) on a track. `value` is a pitch number or a Drum."""
    beat: Fraction
    beats: Fraction
    value: int | Drum
    instrument: Instrument

    @property
    def end(self) -> Fraction:
        return self.beat + self.beats

    @property
    def pitch(self) -> int | None:
        return None if isinstance(self.value, Drum) else self.value

    @property
    def name(self) -> str:
        return self.value.name if isinstance(self.value, Drum) else show_name(self.value)


@dataclass
class Pan:
    beat: Fraction
    value: int


_PAN = {"L": 2, "R": 1, "LR": 3, "C": 3, "RL": 3, "OFF": 0}


class Track:
    """Notes for one channel (or a player part, `channel=None`).

    Writing methods append at the cursor and move it forward:
        t.notes("C5/8 E5 G5/4 r/4")   t.rest(2)   t.note("C5", 1)
        t.use(other_instrument)       t.at(16)    t.pan("L")
        with t.repeat(4): ...         t.pattern("k/8 h s h", repeat=4)
    """

    def __init__(self, channel=None, instrument=None, name=None):
        self.channel = None if channel is None else channel_id(channel)
        self.name = name or (CHANNEL_NAMES[self.channel] if self.channel is not None else "part")
        self.events: list[Note | Pan] = []
        self.cursor = Fraction(0)
        self.default_beats = Fraction(1)
        self.instrument = None
        # Player parts: the notes a chart doesn't play are its auto notes
        # (song.part(..., auto=False) turns that off).
        self.auto = True
        if instrument is not None:
            self.use(instrument)

    # -- writing -----------------------------------------------------------
    def use(self, instrument: Instrument) -> "Track":
        if not isinstance(instrument, Instrument):
            raise SongError(f"{self.name}: not an instrument: {instrument!r}")
        if self.channel is not None and self.channel not in instrument.channels:
            raise SongError(f"{self.name}: a {instrument.kind} instrument can't play on this channel")
        self.instrument = instrument
        return self

    def at(self, beat) -> "Track":
        self.cursor = to_beats(beat)
        if self.cursor < 0:
            raise SongError(f"{self.name}: negative beat {beat}")
        return self

    def _need_instrument(self):
        if self.instrument is None:
            raise SongError(f"{self.name}: set an instrument first (track.use(...))")
        return self.instrument

    def _value(self, head):
        inst = self._need_instrument()
        if isinstance(inst, Noise):
            return inst.drum(head) if isinstance(head, str) else head
        return parse_pitch(head)

    def note(self, value, beats=None) -> Note:
        """One note (pitch, or drum name on noise) of `beats` beats."""
        beats = self.default_beats if beats is None else to_beats(beats)
        if beats <= 0:
            raise SongError(f"{self.name}: note length must be positive")
        try:
            v = self._value(value)
        except ValueError as e:
            raise SongError(f"{self.name} beat {fmt_beat(self.cursor)}: {e}") from None
        n = Note(self.cursor, beats, v, self.instrument)
        self.events.append(n)
        self.cursor += beats
        return n

    def rest(self, beats) -> "Track":
        beats = to_beats(beats)
        if beats <= 0:
            raise SongError(f"{self.name}: rest length must be positive")
        self.cursor += beats
        return self

    def tie(self, beats) -> Note:
        """Lengthen the note that ends at the cursor."""
        last = next((e for e in reversed(self.events) if isinstance(e, Note)), None)
        if last is None or last.end != self.cursor:
            raise SongError(f"{self.name} beat {fmt_beat(self.cursor)}: '~' needs a note right before it")
        last.beats += to_beats(beats)
        self.cursor = last.end
        return last

    def notes(self, text: str) -> list[Note]:
        """Append notes written in the note notation (see notation.py)."""
        try:
            tokens, self.default_beats = notation.parse(text, self.default_beats)
        except notation.NotationError as e:
            raise SongError(f"{self.name} beat {fmt_beat(self.cursor)}: {e}") from None
        placed = []
        for head, beats in tokens:
            if head == "r":
                self.rest(beats)
            elif head == "~":
                self.tie(beats)
            else:
                placed.append(self.note(head, beats))
        return placed

    def pattern(self, text: str, repeat: int = 1) -> list[Note]:
        """`notes(text)` played `repeat` times."""
        first = len(self.events)
        with self.repeat(repeat):
            self.notes(text)
        return [e for e in self.events[first:] if isinstance(e, Note)]

    def pan(self, value) -> "Track":
        """Stereo position: "L", "R", "LR"/"C", or the AUD_PAN bits (bit0 right, bit1 left)."""
        if isinstance(value, str):
            if value.upper() not in _PAN:
                raise SongError(f"{self.name}: pan must be L, R or LR")
            value = _PAN[value.upper()]
        if value not in (0, 1, 2, 3):
            raise SongError(f"{self.name}: pan must be 0-3")
        self.events.append(Pan(self.cursor, value))
        return self

    @contextmanager
    def repeat(self, times: int):
        """Everything written inside the block is played `times` times."""
        if not isinstance(times, int) or times < 1:
            raise SongError(f"{self.name}: repeat count must be a positive int")
        first = len(self.events)
        start = self.cursor
        yield self
        body = self.events[first:]
        length = self.cursor - start
        if length <= 0:
            raise SongError(f"{self.name}: repeat block at beat {fmt_beat(start)} has no length")
        for k in range(1, times):
            for e in body:
                self.events.append(replace(e, beat=e.beat + k * length))
        self.cursor = start + times * length

    # -- reading -----------------------------------------------------------
    @property
    def note_list(self) -> list[Note]:
        return sorted((e for e in self.events if isinstance(e, Note)), key=lambda n: n.beat)

    @property
    def end(self) -> Fraction:
        return max((n.end for n in self.note_list), default=Fraction(0))
