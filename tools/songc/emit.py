"""Song -> assembly (song.inc macros)."""
import pathlib
import re
import warnings
from dataclasses import dataclass, field, replace
from fractions import Fraction

from .chart import ChartEvent, auto_events, check_chart, combo_asm, combo_name
from .compress import Call, Compressed, Tok, compress, longest_untimed_run, stream_size, trace
from .errors import ChartError, SongError, SongWarning
from .instruments import CHANNEL_ASM, CHANNEL_NAMES, CH_NOISE, CH_WAVE, Silent, Sound
from .pitch import asm_name
from .timing import FPS, Clock, fmt_beat
from .track import Pan, Track

MAX_LEN = 255
# The driver reads at most 16 commands per channel per frame, so at most 15
# untimed commands (instrument, pan, loop, call...) may come before a timed
# one (note, rest, tie, noise_hit).
MAX_UNTIMED = 15
BANK_SIZE = 0x4000
HEADER_SIZE = 51                # song.inc SONGHDR_SIZEOF
DEFAULT_SOUND_BEATS = Fraction(1)
SOUND_NONE = 0xFF
SOUND_SILENT = 0xFE
SOUND_MAX = 254                 # IDs 0-253; $FE and $FF are reserved
CHART_SIZES = {"note": 5, "hold": 7, "keysound": 5, "auto": 4}   # + chart_end: 3
_LABEL_SUFFIX = {0: "Pulse1", 1: "Pulse2", 2: "Wave", 3: "Noise"}


def split(frames: int) -> list[int]:
    """Lengths over 255 frames become several chunks: 300 -> [255, 45]."""
    out = []
    while frames > MAX_LEN:
        out.append(MAX_LEN)
        frames -= MAX_LEN
    out.append(frames)
    return out


def channel_tokens(track: Track, clock: Clock) -> tuple[list[Tok], int]:
    """The unrolled command stream of one track, and the frame where it ends."""
    ch = track.channel
    events = sorted(track.events, key=lambda e: (e.beat, 0 if isinstance(e, Pan) else 1))
    toks: list[Tok] = []
    state: dict = {}
    pos, pos_beat = 0, Fraction(0)

    def rest_until(f, beat):
        nonlocal pos, pos_beat
        if f > pos:
            for k, n in enumerate(split(f - pos)):
                toks.append(Tok(("rest", n), pos_beat if k == 0 else None, pos if k == 0 else None))
            pos, pos_beat = f, beat

    for e in events:
        where = f"{track.name} beat {fmt_beat(e.beat)}"
        if e.beat < pos_beat:
            raise SongError(f"{where}: starts before the previous note ends (beat {fmt_beat(pos_beat)})")
        f0 = clock.frame(e.beat)
        rest_until(f0, e.beat)
        if isinstance(e, Pan):
            if state.get("pan") != e.value:
                toks.append(Tok(("pan", e.value), e.beat, f0))
                state["pan"] = e.value
            continue
        f1 = clock.frame(e.end)
        if f1 <= f0:
            raise SongError(f"{where}: {e.name} is too short ({fmt_beat(e.beats)} beats = 0 frames)")
        setup = e.instrument.setup(ch, state)
        if ch == CH_NOISE:
            if state.get("env") != e.value.env:
                setup.append(("envelope", e.value.env))
                state["env"] = e.value.env
            first = ("noise_hit", e.value.nr43)
        else:
            first = ("note", e.value)
        for op in setup:
            toks.append(Tok(op, e.beat, f0))
        for k, n in enumerate(split(f1 - f0)):
            if k == 0:
                toks.append(Tok((*first, n), e.beat, f0))
            else:
                toks.append(Tok(("tie", n)))
        pos, pos_beat = f1, e.end
    return toks, pos


@dataclass
class Stream:
    channel: int
    label: str
    tokens: list[Tok]
    code: Compressed
    end_frame: int

    @property
    def size(self) -> int:
        return stream_size(self.code) + 1  # + end_channel


@dataclass
class SoundEntry:
    id: int
    sound: Sound
    frames: int


@dataclass
class ChartBuild:
    """One difficulty's chart: its events (song frames) and their sound IDs,
    and its auto notes (part notes it doesn't play: the game plays them)."""
    difficulty: str               # "easy", "normal" or "hard"
    label: str
    level: int | None
    events: list[ChartEvent]
    sound_ids: list[int]
    autos: list[ChartEvent] = field(default_factory=list)
    auto_ids: list[int] = field(default_factory=list)

    @property
    def autos_label(self) -> str:
        """<Name>_Autos (NORMAL), <Name>_AutosEasy, <Name>_AutosHard."""
        return self.label.replace("_Chart", "_Autos", 1)


# The order charts are built in (sound IDs) and written in; song.inc's chart
# table is EASY, NORMAL, HARD.
_BUILD_ORDER = ("normal", "easy", "hard")
_CHART_SUFFIX = {"easy": "Easy", "normal": "", "hard": "Hard"}


def chart_label(name: str, difficulty: str) -> str:
    return f"{name}_Chart{_CHART_SUFFIX[difficulty]}"


@dataclass
class Build:
    """Everything the compiler worked out; `asm` is the output file."""
    name: str
    clock: Clock
    streams: dict[int, Stream]
    chart: list[ChartEvent]       # the main chart: NORMAL, else the first one
    sounds: list[SoundEntry]      # shared by every chart
    sound_ids: list[int]          # per event of `chart`
    waves: list[tuple]
    length: int                   # song frames: lead + music + tail
    size: int
    scene: pathlib.Path | None = None   # scene script file INCLUDEd by the song
    lead: int = 0                 # lead-in frames (music starts at this song frame)
    scene_def: bool = False       # the scene file defines <Name>_SceneDef
    charts: list[ChartBuild] | None = None   # every difficulty the song has
    meters: list = field(default_factory=list)   # (bars, Change): MeterMap.entries(); [] = 4/4
    asm: str = ""

    def chart_of(self, difficulty: str) -> ChartBuild | None:
        return next((c for c in self.charts if c.difficulty == difficulty), None)


def exact_tempo(clock: Clock) -> tuple[int, int] | None:
    """song_tempo's arguments: the frames per 8th * 65536 and the beats per frame
    * 2^24; None if the BPM is an integer (the header's is exact)."""
    if clock.bpm.denominator == 1:
        return None
    return (max(1, round(clock.frames_per_beat / 2 * 65536)),
            min(0xFFFFFF, round(2 ** 24 / clock.frames_per_beat)))


def _sound_frames(snd: Sound, clock: Clock) -> int:
    if snd.frames is not None:
        return snd.frames
    beats = snd.beats if snd.beats is not None else DEFAULT_SOUND_BEATS
    return max(1, min(MAX_LEN, clock.duration(beats)))


def build(song, *, source: str | None = None, fold: bool = True) -> Build:
    clock = song.clock
    name = song.name

    streams: dict[int, Stream] = {}
    for ch in range(4):
        t = song.tracks.get(ch)
        if t is None or not t.note_list:
            continue
        toks, end = channel_tokens(t, clock)
        run, at = longest_untimed_run([x.op for x in toks])
        if run > MAX_UNTIMED:
            first = next(x for x in toks[at:] if x.beat is not None)
            raise SongError(f"{t.name} beat {fmt_beat(first.beat)}: {run} commands without a note "
                            f"in between (the driver reads at most {MAX_UNTIMED + 1} per frame)")
        code = compress(toks) if fold else Compressed(list(toks))
        if longest_untimed_run(trace(code))[0] > MAX_UNTIMED:
            code = Compressed(list(toks))  # compression made a run too long: play it flat
        streams[ch] = Stream(ch, f"{name}_{_LABEL_SUFFIX[ch]}", toks, code, end)

    # Charts: every difficulty with notes; NORMAL alone when none has any.
    lead = song.lead_frames
    picked = [d for d in _BUILD_ORDER
              if d in song.charts and (song.charts[d].notes or song.charts[d].holds)]
    for d in song.charts:
        if d != "normal" and d not in picked:
            warnings.warn(SongWarning(f"the {d.upper()} chart has no notes: left out"), stacklevel=2)
    if not picked:
        picked = ["normal"]
    charts: list[ChartBuild] = []
    for d in picked:
        try:
            events = check_chart(song.charts[d], song.keysounds, clock)
            # The part notes this chart doesn't play: the game plays them.
            autos = auto_events(song.charts[d], song.parts, events, clock)
        except ChartError as e:
            if len(picked) == 1:
                raise
            raise ChartError([f"{d.upper()} chart, {p}" for p in e.problems]) from None
        # The chart counts song frames: the music starts after the lead-in.
        events, autos = ([replace(e, frame=e.frame + lead,
                                  end_frame=None if e.end_frame is None else e.end_frame + lead)
                          for e in evs] for evs in (events, autos))
        charts.append(ChartBuild(d, chart_label(name, d), song.levels[d], events, [], autos))

    # Sound table, shared by the charts: deduplicated, IDs in order of first
    # use (NORMAL first, so a song's IDs stay when it gets more charts).
    sounds: list[SoundEntry] = []
    index: dict[tuple, int] = {}

    def sound_id(snd) -> int:
        if snd is None:
            return SOUND_NONE
        if isinstance(snd, Silent):
            return SOUND_SILENT
        frames = _sound_frames(snd, clock)
        key = (snd.channel, snd.value, frames, snd.duty, snd.env, snd.wave)
        if key not in index:
            if len(sounds) == SOUND_MAX:
                raise SongError(f"more than {SOUND_MAX} different sounds "
                                "(IDs $FE and $FF are reserved)")
            index[key] = len(sounds)
            sounds.append(SoundEntry(len(sounds), snd, frames))
        return index[key]

    for c in charts:
        c.sound_ids = [sound_id(e.sound) for e in c.events]
        c.auto_ids = [sound_id(e.sound) for e in c.autos]

    # Player sounds use the channel's pan from the music: pan 0 silences them.
    sound_channels = {s.sound.channel for s in sounds}
    for ch, st in streams.items():
        muted = next((x for x in st.tokens if x.op == ("pan", 0)), None)
        if muted is not None and ch in sound_channels:
            warnings.warn(SongWarning(
                f"{CHANNEL_NAMES[ch]} beat {fmt_beat(muted.beat)}: pan 0 also silences the "
                f"player sounds on {CHANNEL_NAMES[ch]} (they use the music's pan)"), stacklevel=2)

    # Wave patterns, in order of first use.
    waves: list[tuple] = []
    if CH_WAVE in streams:
        for t in streams[CH_WAVE].tokens:
            if t.op[0] == "wave_inst" and t.op[1] not in waves:
                waves.append(t.op[1])
    for s in sounds:
        if s.sound.wave is not None and s.sound.wave not in waves:
            waves.append(s.sound.wave)

    last = lead + max((s.end_frame for s in streams.values()), default=0)
    for c in charts:
        for e, sid in zip(c.events + c.autos, c.sound_ids + c.auto_ids):
            end = e.end_frame if e.end_frame is not None else e.frame
            if sid < SOUND_MAX:
                end = max(end, e.frame + sounds[sid].frames)
            last = max(last, end)
    length = last + song.tail_frames
    if length > 0xFFFF:
        raise SongError(f"song is {length} frames long; the limit is 65535")

    # A meter map: for the meters, or the exact tempo (the header's BPM is an integer).
    exact = exact_tempo(clock)
    meters = song.meters.entries() if exact or not song.meters.is_default else []
    size = (HEADER_SIZE + 8 + sum(s.size for s in streams.values()) + 16 * len(waves)
            + 8 * len(sounds) + sum(CHART_SIZES[e.kind] for c in charts for e in c.events + c.autos)
            + 3 * len(charts) + 3 * sum(1 for c in charts if c.autos)
            + (8 if meters else 0) + sum(2 + len(c.meter.lines) for _, c in meters))
    if size > BANK_SIZE:
        raise SongError(f"song data is {size} bytes; one bank holds {BANK_SIZE}")

    scene = find_scene(song)
    main = charts[0]              # NORMAL if the song has it (_BUILD_ORDER)
    b = Build(name, clock, streams, main.events, sounds, main.sound_ids, waves, length, size,
              scene, lead, charts=charts, meters=meters)
    b.scene_def = scene is not None and defines_label(scene, scene_def_label(name))
    b.asm = render(song, b, source)
    return b


def find_scene(song) -> pathlib.Path | None:
    """The scene script file of a song, or None (default scene).

    `Song(scene=None)` (the default): `scenes/<score stem>.asm` next to the
    score, if it exists (only known when the song was loaded from a score
    file). `scene="path"`: that file (relative paths are relative to the
    score's directory, or the current directory without a score).
    `scene=False` (or 0): no scene script.
    """
    score = song.score
    if song.scene is None:
        if score is None:
            return None
        path = score.parent / "scenes" / f"{score.stem}.asm"
        if not path.is_file():
            return None
    elif song.scene is False or song.scene == 0:
        return None
    else:
        path = pathlib.Path(song.scene)
        if not path.is_absolute() and score is not None:
            path = score.parent / path
        if not path.is_file():
            raise SongError(f"scene file {song.scene!r} not found ({path})")
    label = scene_label(song.name)
    if not defines_label(path, label):
        raise SongError(f"scene file {path} must define the label {label}:")
    return path


def defines_label(path: pathlib.Path, label: str) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    return re.search(rf"^\s*{label}::?(?![\w.])", text, re.M) is not None


def scene_label(name: str) -> str:
    return f"{name}_Scene"


def scene_def_label(name: str) -> str:
    """The scene definition (graphics, components, hooks): optional."""
    return f"{name}_SceneDef"


def include_path(path: pathlib.Path) -> str:
    """How the song file names the scene in INCLUDE: relative to the current
    directory (the repository root in the build) when inside it, else absolute."""
    path = path.resolve()
    try:
        return path.relative_to(pathlib.Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
COMMENT_COL = 44


def _line(instr: str, comment: str = "", indent: int = 4) -> str:
    text = " " * indent + instr
    if comment:
        text = text.ljust(COMMENT_COL) + " ; " + comment
    return text.rstrip()


def _at(beat, frame) -> str:
    if beat is None:
        return ""
    return f"beat {fmt_beat(beat)}, frame {frame}"


def render(song, b: Build, source: str | None) -> str:
    name = song.name
    wave_label = {w: f"{name}_Wave{i}" for i, w in enumerate(b.waves)}

    def op_text(op) -> str:
        kind = op[0]
        if kind == "note":
            return f"note {asm_name(op[1])}, {op[2]}"
        if kind in ("rest", "tie"):
            return f"{kind} {op[1]}"
        if kind == "duty_env":
            return f"duty_env {op[1]}, ${op[2]:02X}"
        if kind == "wave_inst":
            return f"wave_inst {wave_label[op[1]]}, {op[2]}"
        if kind == "noise_hit":
            return f"noise_hit ${op[1]:02X}, {op[2]}"
        if kind == "envelope":
            return f"envelope ${op[1]:02X}"
        if kind == "pan":
            return f"pan {op[1]}"
        if kind == "sweep":
            return f"sweep ${op[1]:02X}"
        raise AssertionError(op)

    secs = b.length / float(FPS)
    fpb = float(b.clock.frames_per_beat)
    out = [
        f"; Generated by songc{f' from {source}' if source else ''}. Do not edit.",
        f"; {song.title}: {fmt_beat(song.bpm)} BPM, 1 beat = {fpb:.4f} frames at 59.7275 Hz.",
        f"; Length {b.length} frames ({secs:.1f} s) with a {b.lead}-frame lead-in and a "
        f"{song.tail_frames}-frame tail;",
        f"; {b.size} of {BANK_SIZE} bank bytes used.",
        "; Music frame of beat B = round(B * 60 / BPM * 59.7275); lengths are differences",
        "; of absolute frames, so nothing drifts. The music starts at song frame "
        f"{b.lead} (the lead-in):",
        "; stream comments give music frames, the chart song frames (music frame + lead).",
        "",
        'INCLUDE "song.inc"',
        "",
    ]
    if song.album:
        out.append(f'    song_album "{song.album}"')
    for c in b.charts:
        if c.difficulty != "normal":
            out.append(f"    song_chart {c.difficulty.upper()}, {c.level or 0}, {c.label}")
    for c in b.charts:
        if c.autos:
            out.append(f"    song_autos {c.difficulty.upper()}, {c.autos_label}")
    if b.meters:
        out.append(f"    song_meters {name}_Meters")
    if tempo := exact_tempo(b.clock):
        out.append(_line(f"song_tempo {tempo[0]}, {tempo[1]}", "frames per 8th * 65536, beats per frame * 2^24"))
    normal = b.chart_of("normal")
    level = normal.level if normal else None
    out += [
        f'    song_begin {name}, "{song.title}", {round(song.bpm)}, {name}_Audio, '
        f"{normal.label if normal else 0}, {name}_Sounds, {scene_label(name) if b.scene else 0}, "
        f"{b.length}, {b.lead}"
        + (f", {scene_def_label(name) if b.scene_def else 0}" if b.scene_def or level else "")
        + (f", {level}" if level else ""),
        "",
        f"{name}_Audio:",
        "    audio_header " + ", ".join(b.streams[ch].label if ch in b.streams else "0" for ch in range(4)),
    ]

    def emit_items(items, sub_label, indent=4, comments=True):
        for t in items:
            if isinstance(t, Tok):
                out.append(_line(op_text(t.op), _at(t.beat, t.frame) if comments else "", indent))
            elif isinstance(t, Call):
                out.append(_line(f"call_pat {sub_label(t.sub)}", _at(t.beat, t.frame), indent))
            else:
                out.append(_line(f"loop_begin {t.count}", f"x{t.count}, {_at(t.beat, t.frame)}", indent))
                emit_items(t.body, sub_label, indent + 4, comments)
                out.append(_line("loop_end", "", indent))

    for ch in range(4):
        if ch not in b.streams:
            continue
        s = b.streams[ch]

        def sub_label(i, s=s):
            return f"{s.label}_Sub{i}"
        out += ["", f"; ---- {CHANNEL_NAMES[ch]} ----", f"{s.label}:"]
        emit_items(s.code.items, sub_label)
        out.append(_line("end_channel", f"frame {s.end_frame}"))
        for i, sub in enumerate(s.code.subs):
            out += ["", f"{sub_label(i)}:"]
            emit_items(sub, sub_label, comments=False)
            out.append("    ret_pat")

    for w, label in wave_label.items():
        out += ["", f"{label}:", "    db " + ", ".join(f"${x:02X}" for x in w)]

    out += ["", f"{name}_Sounds:"]
    for s in b.sounds:
        snd = s.sound
        value = f"${snd.value:02X}" if snd.channel == CH_NOISE else asm_name(snd.value)
        ptr = wave_label[snd.wave] if snd.wave is not None else "0"
        out.append(_line(f"sound {CHANNEL_ASM[snd.channel]}, {value}, {s.frames}, "
                         f"{snd.duty}, ${snd.env:02X}, {ptr}", f"{s.id}: {snd.desc}"))

    for c in b.charts:
        out += [""]
        if len(b.charts) > 1:
            out.append(f"; {c.difficulty.upper()} chart" + (f", level {c.level}" if c.level else ""))
        out.append(f"{c.label}:")
        for e, sid in zip(c.events, c.sound_ids):
            snd = {SOUND_NONE: "SOUND_NONE", SOUND_SILENT: "SOUND_SILENT"}.get(sid, str(sid))
            what = {SOUND_NONE: "off sound", SOUND_SILENT: "silent"}.get(sid) or b.sounds[sid].sound.desc
            if e.kind == "hold":
                held = e.combo & ~e.written
                hold = combo_name(e.written) + (f" (+{combo_name(held)})" if held else "")
                out.append(_line(f"chart_hold {e.frame}, {e.end_frame}, {combo_asm(e.combo)}, {snd}",
                                 f"beat {fmt_beat(e.beat)}-{fmt_beat(e.end_beat)}: {hold} hold, {what}"))
            elif e.kind == "note":
                held = e.combo & ~e.written
                note = combo_name(e.written) + (f" (+{combo_name(held)})" if held else "")
                if e.part_of:
                    note += f" (D-pad part of {combo_name(e.part_of)})"
                out.append(_line(f"chart_note {e.frame}, {combo_asm(e.combo)}, {snd}",
                                 f"beat {fmt_beat(e.beat)}: {note}, {what}"))
            else:
                out.append(_line(f"chart_keysound {e.frame}, {combo_asm(e.combo)}, {snd}",
                                 f"beat {fmt_beat(e.beat)}: {combo_name(e.combo)} plays {what}"))
        out.append(_line(f"chart_end {b.length}", "end of song"))
        if c.autos:
            out += ["", f"; {len(c.autos)} auto notes: the part notes the {c.difficulty.upper()} chart "
                    "leaves out (the game plays them)", f"{c.autos_label}:"]
            for e, sid in zip(c.autos, c.auto_ids):
                out.append(_line(f"chart_auto {e.frame}, {sid}",
                                 f"beat {fmt_beat(e.beat)}: {b.sounds[sid].sound.desc}"))
            out.append(_line(f"chart_end {b.length}", "end of song"))
    if b.meters:
        out += ["", "; Meter map: bars (0 = to the end), the 8ths between a bar's lines", f"{name}_Meters:",
                _line(f"meter_map {song.meters.pickup * 2}", "pickup: 8ths before the first bar line")]
        for bars, c in b.meters:
            out.append(_line(f"meter {bars}, " + ", ".join(map(str, c.meter.lines)),
                             f"{c.meter.text} from beat {fmt_beat(c.beat)}"))
    if b.scene:
        defines = scene_label(name) + (f" and {scene_def_label(name)}" if b.scene_def else "")
        out += ["", f"; Scene script: defines {defines} (in this section and bank).",
                f'INCLUDE "{include_path(b.scene)}"']
    return "\n".join(out) + "\n"
