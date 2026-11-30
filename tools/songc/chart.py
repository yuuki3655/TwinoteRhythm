"""The chart (notes the player hits), keysound changes, and the chart checker."""
import warnings
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Callable

from .errors import ChartError, ChartWarning, SongError
from .instruments import CH_NOISE, SILENT, Drum, Noise, Silent, Sound
from .pitch import parse_pitch, parse_pitch_class
from .timing import Clock, fmt_beat, to_beats

# PAD_* layout from hardware.inc: buttons low nibble, D-pad high nibble.
PAD = {"A": 0x01, "B": 0x02, "SELECT": 0x04, "START": 0x08,
       "RIGHT": 0x10, "LEFT": 0x20, "UP": 0x40, "DOWN": 0x80}
PAD_ALIASES = {"SEL": "SELECT", "STA": "START"}
BUTTONS, DPAD = 0x0F, 0xF0
UP, DOWN, LEFT, RIGHT = PAD["UP"], PAD["DOWN"], PAD["LEFT"], PAD["RIGHT"]
_ORDER = ["UP", "DOWN", "LEFT", "RIGHT", "SELECT", "START", "B", "A"]
NEIGHBOURS = {PAD["SELECT"] | PAD["START"], PAD["B"] | PAD["A"]}
SOFT_RESET = BUTTONS
HOLD_DIRS = (UP, DOWN, LEFT, RIGHT)
# Default for `sound=`: SILENT for D-pad taps and holds, SOUND_NONE for buttons
# (button notes and button holds).
DEFAULT = object()


def parse_combo(text) -> int:
    """"LEFT+B" -> PAD_LEFT | PAD_B. Names: UP DOWN LEFT RIGHT SELECT/SEL START/STA B A."""
    if isinstance(text, int) and not isinstance(text, bool):
        if not 0 < text <= 0xFF:
            raise ValueError(f"bad combo {text!r}")
        return text
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"bad combo {text!r}")
    bits = 0
    for part in text.upper().replace(" ", "").split("+"):
        key = PAD_ALIASES.get(part, part)
        if key not in PAD:
            raise ValueError(f"unknown key {part!r} in combo {text!r} "
                             "(UP DOWN LEFT RIGHT SELECT START B A)")
        bits |= PAD[key]
    return bits


def combo_name(bits: int) -> str:
    return "+".join(k for k in _ORDER if bits & PAD[k]) or "(none)"


def combo_asm(bits: int) -> str:
    return " | ".join(f"PAD_{k}" for k in _ORDER if bits & PAD[k]) or "0"


def _popcount(x: int) -> int:
    return bin(x).count("1")


@dataclass
class ChartNote:
    beat: Fraction
    combo: int
    sound: Sound | Silent | None
    # The player part's note this chart note plays (from_track), else None.
    # Part notes no chart note plays become auto notes (see auto_events).
    source: object = field(default=None, compare=False, repr=False)


@dataclass
class ChartHold:
    beat: Fraction
    beats: Fraction
    dir: int                     # a direction, or one button + D-pad keys
    sound: Sound | Silent | None


@dataclass
class KeysoundSet:
    beat: Fraction
    combo: int
    sound: Sound | Silent | None


def _sound(sound, where):
    if sound is not None and not isinstance(sound, (Sound, Silent)):
        raise SongError(f"{where}: sound must be a Sound (e.g. lead('C5')), SILENT or None, "
                        f"got {sound!r}")
    return sound


def _beat(beat):
    beat = to_beats(beat)
    if beat < 0:
        raise SongError(f"negative beat {fmt_beat(beat)}")
    return beat


class Chart:
    """Notes the player plays. Every note carries the sound it plays."""

    def __init__(self):
        self.notes: list[ChartNote] = []
        self.holds: list[ChartHold] = []
        # Part notes a from_track call left out (lane None): id(note) ->
        # (note, voice, transpose) of the last such call. Their auto notes
        # take that voice and transpose (see auto_events).
        self.left_out: dict[int, tuple] = {}

    def note(self, combo, beat, sound=DEFAULT) -> ChartNote:
        """A note: one button (with the D-pad state it needs), or a D-pad tap.

        `chart.note("LEFT+B", beat=14, sound=wave("E6"))`. Without a sound a
        button note plays the off sound (SOUND_NONE), a D-pad tap nothing
        (SILENT). `sound=None` is always the off sound.
        """
        beat = _beat(beat)
        try:
            bits = parse_combo(combo)
        except ValueError as e:
            raise SongError(f"beat {fmt_beat(beat)}: {e}") from None
        if sound is DEFAULT:
            sound = None if bits & BUTTONS else SILENT
        n = ChartNote(beat, bits, _sound(sound, f"beat {fmt_beat(beat)}"))
        self.notes.append(n)
        return n

    def tap(self, direction, beat, sound=DEFAULT) -> ChartNote:
        """A D-pad tap (no button): `chart.tap("UP", beat=20, sound=...)`.
        Silent without a sound."""
        n = self.note(direction, beat, sound)
        if n.combo & BUTTONS:
            self.notes.pop()
            raise SongError(f"beat {fmt_beat(n.beat)}: tap {direction!r} must be D-pad only")
        return n

    def hold(self, combo, beat, beats, sound=DEFAULT) -> ChartHold:
        """A long note of `beats` beats: a D-pad one (UP, DOWN, LEFT or
        RIGHT), or a button one (one button, with the D-pad keys it needs:
        "A", "LEFT+B"). Its sound plays at the head. Without a sound a D-pad
        hold is silent and a button hold plays the off sound (SOUND_NONE),
        like taps and button notes."""
        beat = _beat(beat)
        try:
            bits = parse_combo(combo)
        except ValueError as e:
            raise SongError(f"beat {fmt_beat(beat)}: {e}") from None
        if sound is DEFAULT:
            sound = None if bits & BUTTONS else SILENT
        h = ChartHold(beat, to_beats(beats), bits, _sound(sound, f"beat {fmt_beat(beat)}"))
        self.holds.append(h)
        return h

    def from_track(self, track, lane_map, *, start=None, end=None, voice=None,
                   transpose=0, dpad=None) -> list[ChartNote]:
        """One chart note per track note in [start, end) (beats).

        lane_map: {"C5": "SEL", "E": "B", ...} (full pitch first, then pitch
        class; drum names on a drum track), or a function note -> combo. A
        lane of None leaves the note out. Each note's sound is the note's
        instrument (or `voice`) playing its pitch (+ `transpose` semitones) for
        the note's length. `dpad` adds D-pad keys to every combo.

        On a player part (`song.part`), the notes this leaves out (lane None,
        outside [start, end)) and the notes no `from_track` call of this chart
        reaches are auto notes: the game plays them (see `auto_events`). A
        note left out with lane None sounds as this call would have made it
        (`voice`, `transpose`).
        """
        lookup = _lane_lookup(lane_map)
        start = None if start is None else to_beats(start)
        end = None if end is None else to_beats(end)
        extra = 0 if dpad is None else parse_combo(dpad)
        if extra & BUTTONS:
            raise SongError("from_track: dpad= must be D-pad keys only")
        made = []
        for n in track.note_list:
            if (start is not None and n.beat < start) or (end is not None and n.beat >= end):
                continue
            lane = lookup(n)
            if lane is None:
                self.left_out[id(n)] = (n, voice, transpose)   # the last call wins
                continue
            snd = note_sound(n, voice or n.instrument, transpose)
            try:
                bits = parse_combo(lane) | extra
            except ValueError as e:
                raise SongError(f"beat {fmt_beat(n.beat)} ({n.name}): {e}") from None
            made.append(ChartNote(n.beat, bits, snd, source=n))
        self.notes += made
        return made


def note_sound(n, inst, transpose=0) -> Sound:
    """The sound of track note `n` on instrument `inst`: its pitch (+
    `transpose` semitones) or drum, for the note's length."""
    if isinstance(n.value, Drum):
        if not isinstance(inst, Noise):
            raise SongError(f"beat {fmt_beat(n.beat)}: a drum note needs a Noise voice")
        return inst(n.value, beats=n.beats)
    if isinstance(inst, Noise):
        raise SongError(f"beat {fmt_beat(n.beat)}: a Noise voice can't play pitch {n.name}")
    try:
        return inst(n.value + transpose, beats=n.beats)
    except ValueError as e:
        raise SongError(f"beat {fmt_beat(n.beat)}: {n.name} transposed by {transpose}: {e}") from None


def _lane_lookup(lane_map) -> Callable:
    if callable(lane_map):
        return lane_map
    from .instruments import KIT_ALIASES
    pitches, classes = {}, {}
    for key, lane in lane_map.items():
        if isinstance(key, int):
            pitches[parse_pitch(key)] = lane
        elif (pc := parse_pitch_class(key)) is not None:
            classes[pc] = lane
        else:
            try:
                pitches[parse_pitch(key)] = lane
            except ValueError:
                pass  # a drum name

    def lookup(note):
        if isinstance(note.value, Drum):
            name = note.value.name
            for k in [name] + [a for a, full in KIT_ALIASES.items() if full == name]:
                if k in lane_map:
                    return lane_map[k]
        elif note.value in pitches:
            return pitches[note.value]
        elif note.value % 12 in classes:
            return classes[note.value % 12]
        raise SongError(f"beat {fmt_beat(note.beat)}: no lane for {note.name} in lane_map")
    return lookup


class Keysounds:
    """Explicit keysound-table changes: `song.keysounds.at(beat=32).set("DOWN+A", sound)`."""

    def __init__(self):
        self.sets: list[KeysoundSet] = []

    def at(self, beat) -> "_KeysoundsAt":
        return _KeysoundsAt(self, _beat(beat))


class _KeysoundsAt:
    def __init__(self, owner, beat):
        self.owner, self.beat = owner, beat

    def set(self, combo, sound) -> "_KeysoundsAt":
        """Set the sound of a key combination from this beat on
        (None = off sound, SILENT = nothing)."""
        try:
            bits = parse_combo(combo)
        except ValueError as e:
            raise SongError(f"beat {fmt_beat(self.beat)}: {e}") from None
        self.owner.sets.append(KeysoundSet(self.beat, bits, _sound(sound, f"beat {fmt_beat(self.beat)}")))
        return self


# ---------------------------------------------------------------------------
# Checker
# ---------------------------------------------------------------------------
@dataclass
class ChartEvent:
    """A checked chart event with its frame. kind: note, hold, keysound, auto."""
    frame: int
    kind: str
    beat: Fraction
    combo: int
    sound: Sound | Silent | None
    written: int = 0             # combo as written (before held keys were added)
    end_frame: int | None = None
    end_beat: Fraction | None = None
    part_of: int = 0             # a tap made of a combination note's D-pad part:
                                 # that note's combo as written


_KIND_ORDER = {"keysound": 0, "hold": 1, "note": 2}


def _conflict(bits: int) -> str | None:
    if bits & UP and bits & DOWN:
        return "Up+Down together"
    if bits & LEFT and bits & RIGHT:
        return "Left+Right together"
    return None


def _axis(direction: int) -> int:
    """UP|DOWN for a vertical direction, LEFT|RIGHT for a horizontal one."""
    return UP | DOWN if direction & (UP | DOWN) else LEFT | RIGHT


def check_chart(chart: Chart, keysounds: Keysounds, clock: Clock) -> list[ChartEvent]:
    """Check every rule; return the events sorted by frame.

    The D-pad state at a button press includes every direction held by a D-pad
    hold (start frame included, end frame excluded) and every D-pad tap at the
    same frame, so those directions are added to the combos of button notes
    and button holds. Each lane is judged on its own: the directions a button
    note or hold is written with that no hold holds and no tap at its frame
    has become a silent tap of their own (its D-pad part, `part_of` = the
    note's written combo; two directions make one diagonal tap), so LEFT+B is
    a LEFT tap and a B note. A button is not pressed again while its hold is
    held (start frame included, end frame excluded).
    Raises ChartError listing all problems; warns (ChartWarning) for chords
    that are allowed but awkward.
    """
    problems: list[str] = []

    def bad(beat, msg):
        problems.append(f"beat {fmt_beat(beat)}: {msg}")

    events: list[ChartEvent] = []

    # Holds: D-pad holds (one direction) and button holds (one button, with
    # the D-pad keys it needs).
    holds, btn_holds = [], []
    for h in chart.holds:
        f0, f1 = clock.frame(h.beat), clock.frame(h.beat + h.beats)
        ok = True
        buttons = h.dir & BUTTONS
        if buttons:
            if _popcount(buttons) > 1:
                bad(h.beat, f"hold {combo_name(h.dir)} has more than one button "
                            "(write one hold per button)")
                ok = False
            elif _conflict(h.dir):
                bad(h.beat, f"hold {combo_name(h.dir)}: {_conflict(h.dir)}")
                ok = False
        elif h.dir not in HOLD_DIRS:
            bad(h.beat, f"hold {combo_name(h.dir)}: a hold must be one direction "
                        "(UP, DOWN, LEFT or RIGHT) or one button")
            ok = False
        if f1 <= f0:
            bad(h.beat, f"hold {combo_name(h.dir)} is too short ({h.beats} beats = {f1 - f0} frames)")
            ok = False
        e = ChartEvent(f0, "hold", h.beat, h.dir, h.sound, h.dir, f1, h.beat + h.beats)
        events.append(e)
        if ok:
            (btn_holds if buttons else holds).append(e)
    # D-pad holds may overlap only on different axes (Up/Down vs Left/Right).
    holds.sort(key=lambda e: e.frame)
    for i, a in enumerate(holds):
        for b in holds[i + 1:]:
            if b.frame >= a.end_frame:
                break
            if _axis(a.combo) != _axis(b.combo):
                continue
            why = _conflict(a.combo | b.combo)
            bad(b.beat, f"hold {combo_name(b.combo)} overlaps the {combo_name(a.combo)} hold "
                        f"at beat {fmt_beat(a.beat)} (ends at beat {fmt_beat(a.end_beat)})"
                        + (f": {why}" if why else ""))
    # Button holds may overlap only on different buttons.
    btn_holds.sort(key=lambda e: e.frame)
    for i, a in enumerate(btn_holds):
        for b in btn_holds[i + 1:]:
            if b.frame >= a.end_frame:
                break
            if a.written & b.written & BUTTONS:
                bad(b.beat, f"hold {combo_name(b.written)} overlaps the {combo_name(a.written)} hold "
                            f"at beat {fmt_beat(a.beat)} (ends at beat {fmt_beat(a.end_beat)})")

    def held_at(frame):
        """The D-pad holds held at `frame`."""
        return [h for h in holds if h.frame <= frame < h.end_frame]

    def buttons_held_at(frame):
        """The button holds held at `frame`."""
        return [h for h in btn_holds if h.frame <= frame < h.end_frame]

    # Notes.
    taps_at: dict[int, int] = {}
    for n in chart.notes:
        if not n.combo & BUTTONS:
            f = clock.frame(n.beat)
            taps_at[f] = taps_at.get(f, 0) | n.combo
    # The D-pad part of combination notes and button holds: one silent tap
    # per frame.
    parts_at: dict[int, ChartEvent] = {}
    pressed = [(n.beat, n.combo) for n in chart.notes] + [(h.beat, h.written) for h in btn_holds]
    for beat, combo in pressed:
        if not combo & BUTTONS:
            continue
        f = clock.frame(beat)
        held = 0
        for h in held_at(f):
            held |= h.combo
        dirs = combo & DPAD & ~held & ~taps_at.get(f, 0)
        if not dirs or _conflict(combo | held):     # (reported below)
            continue
        e = parts_at.get(f)
        if e is None:
            parts_at[f] = ChartEvent(f, "note", beat, dirs, SILENT, dirs, part_of=combo)
        elif not _conflict(e.combo | dirs):
            e.combo |= dirs
            e.written = e.combo
    notes = []
    for f, e in parts_at.items():
        taps_at[f] = taps_at.get(f, 0) | e.combo
        events.append(e)
        notes.append(e)
    for n in chart.notes:
        f = clock.frame(n.beat)
        written = n.combo
        buttons = written & BUTTONS
        e = ChartEvent(f, "note", n.beat, written, n.sound, written)
        events.append(e)
        notes.append(e)
        if _popcount(buttons) > 1:
            bad(n.beat, f"note {combo_name(written)} has more than one button "
                        "(write a chord as one note per button)")
            continue
        held = held_at(f)
        if buttons:
            for h in held:
                e.combo |= h.combo
            e.combo |= taps_at.get(f, 0)
            why = _conflict(e.combo)
            if why:
                extra = e.combo & ~written
                src = f" (with {combo_name(extra)} held)" if extra else ""
                bad(n.beat, f"note {combo_name(written)}{src}: {why}")
            for h in buttons_held_at(f):
                if buttons & h.written:
                    bad(n.beat, f"note {combo_name(written)} while the {combo_name(h.written)} "
                                f"hold from beat {fmt_beat(h.beat)} is held")
        else:
            why = _conflict(written)
            if why:
                bad(n.beat, f"tap {combo_name(written)}: {why}")
            for h in held:
                if written & h.combo:
                    bad(n.beat, f"tap {combo_name(written)} while the {combo_name(h.combo)} "
                                f"hold from beat {fmt_beat(h.beat)} is held")
                elif _conflict(written | h.combo):
                    bad(n.beat, f"tap {combo_name(written)} inside the {combo_name(h.combo)} hold "
                                f"from beat {fmt_beat(h.beat)}: {_conflict(written | h.combo)}")

    # Button holds: the D-pad state at the head, like a button note.
    for h in btn_holds:
        for d in held_at(h.frame):
            h.combo |= d.combo
        h.combo |= taps_at.get(h.frame, 0)
        why = _conflict(h.combo)
        if why:
            extra = h.combo & ~h.written
            src = f" (with {combo_name(extra)} held)" if extra else ""
            bad(h.beat, f"hold {combo_name(h.written)}{src}: {why}")

    # Chords: everything that starts at the same frame, with the buttons
    # button holds hold then.
    by_frame: dict[int, list[ChartEvent]] = {}
    for e in notes:
        by_frame.setdefault(e.frame, []).append(e)
    for h in holds + btn_holds:
        by_frame.setdefault(h.frame, []).append(h)
    for f in sorted(by_frame):
        group = by_frame[f]
        beat = group[0].beat
        buttons = 0
        seen = set()
        for e in group:
            if _popcount(e.combo & BUTTONS) <= 1:
                buttons |= e.combo & BUTTONS
            key = (e.kind, e.combo)
            if key in seen:
                bad(e.beat, f"{combo_name(e.combo)} appears twice at the same frame")
            seen.add(key)
        dpad = 0
        for e in group:
            dpad |= e.combo & DPAD
        for h in held_at(f):
            dpad |= h.combo
        why = _conflict(dpad)
        if why and not problems_for_frame(problems, beat):
            bad(beat, f"chord {combo_name(dpad)}: {why}")
        held = 0
        for h in buttons_held_at(f):
            if h.frame < f:
                held |= h.written & BUTTONS
        src = f" (with {combo_name(held)} held)" if held & ~buttons else ""
        buttons |= held
        if buttons == SOFT_RESET:
            bad(beat, f"all four buttons at once{src} "
                      "(A+B+SELECT+START is the soft-reset combo)")
        elif _popcount(buttons) >= 2 and buttons not in NEIGHBOURS:
            warnings.warn(ChartWarning(
                f"beat {fmt_beat(beat)}: chord {combo_name(buttons)}{src} is not on neighbouring "
                "buttons (only SELECT+START and B+A are)"), stacklevel=2)

    # Explicit keysound changes.
    for k in keysounds.sets:
        f = clock.frame(k.beat)
        if _popcount(k.combo & BUTTONS) > 1:
            bad(k.beat, f"keysound {combo_name(k.combo)} has more than one button")
        elif _conflict(k.combo):
            bad(k.beat, f"keysound {combo_name(k.combo)}: {_conflict(k.combo)}")
        events.append(ChartEvent(f, "keysound", k.beat, k.combo, k.sound, k.combo))

    for e in events:
        last = e.end_frame if e.end_frame is not None else e.frame
        if last > 0xFFFF:
            bad(e.beat, "event is after frame 65535 (song too long)")

    if problems:
        raise ChartError(problems)
    order = {id(e): i for i, e in enumerate(events)}
    return sorted(events, key=lambda e: (e.frame, _KIND_ORDER[e.kind], order[id(e)]))


def problems_for_frame(problems, beat) -> bool:
    """True if a problem was already reported for this beat (avoid duplicates)."""
    prefix = f"beat {fmt_beat(beat)}:"
    return any(p.startswith(prefix) for p in problems)


# ---------------------------------------------------------------------------
# Auto notes
# ---------------------------------------------------------------------------
OFF_SOUND_CHANNEL = CH_NOISE    # SOUND_NONE: the off sound plays on noise (AudioOffSound)


def _channel(sound) -> int | None:
    """The channel a chart event's sound plays on; None for SILENT."""
    if isinstance(sound, Silent):
        return None
    return OFF_SOUND_CHANNEL if sound is None else sound.channel


def auto_events(chart: Chart, parts, events: list[ChartEvent], clock: Clock) -> list[ChartEvent]:
    """The auto notes of a chart: every note of a player part (`song.part`,
    unless `auto=False`) that none of the chart's `from_track` calls made a
    chart note of. The game plays them at their frame, with the sound
    `from_track` would have given them: a note a `from_track` call of this
    chart left out (lane None) takes that call's `voice` and `transpose`
    (the last such call's, if several); a note no call of this chart passed
    to its lane map (outside every call's start/end) is the note's own
    instrument playing its pitch. Either way for the note's length.

    A channel plays one sound at a time, and a player sound replaces the one
    before it: so an auto note is left out when a chart note or hold (in
    `events`, the checked chart) starts on the same frame with a sound on
    the same channel (the player's note is the one heard), and of several
    auto notes on one frame and channel only the first part's is kept.
    Returns the auto events sorted by frame (music frames, like check_chart's).
    """
    played = {id(n.source) for n in chart.notes if n.source is not None}
    taken: dict[int, set[int]] = {}           # frame -> channels in use
    for e in events:
        ch = _channel(e.sound) if e.kind in ("note", "hold") else None
        if ch is not None:
            taken.setdefault(e.frame, set()).add(ch)
    autos = []
    for part in parts:
        if not part.auto:
            continue
        for n in part.note_list:
            if id(n) in played:
                continue
            _, voice, transpose = chart.left_out.get(id(n), (n, None, 0))
            try:
                snd = note_sound(n, voice or n.instrument, transpose)
            except SongError as e:
                raise SongError(f"auto note {part.name} {n.name}: {e}") from None
            f = clock.frame(n.beat)
            used = taken.setdefault(f, set())
            if snd.channel in used:
                continue
            used.add(snd.channel)
            if f > 0xFFFF:
                raise ChartError([f"beat {fmt_beat(n.beat)}: auto note {part.name} {n.name} "
                                  "is after frame 65535 (song too long)"])
            autos.append(ChartEvent(f, "auto", n.beat, 0, snd))
    return sorted(autos, key=lambda e: e.frame)
