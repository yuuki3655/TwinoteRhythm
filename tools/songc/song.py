"""The Song: settings, tracks, chart and keysounds."""
import os
import pathlib
import re

from .chart import Chart, Keysounds
from .errors import SongError
from .instruments import CHANNEL_NAMES, channel_id
from .meter import DEFAULT_METER, MeterMap, meter_of_beats, parse_meter
from .timing import LEAD_FRAMES, MAX_LEAD_FRAMES, TAIL_FRAMES, Clock
from .track import Track

MAX_LEVEL = 10          # song.inc MAX_LEVEL
DIFFICULTIES = ("easy", "normal", "hard")   # song.inc DIFF_EASY, DIFF_NORMAL, DIFF_HARD
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_TITLE_BAD = set('"\\{}')


def _check_level(level):
    if level is not None and (not isinstance(level, int) or isinstance(level, bool)
                              or not 1 <= level <= MAX_LEVEL):
        raise SongError(f"level must be an int from 1 to {MAX_LEVEL} (or None), got {level!r}")
    return level


def _check_album(album):
    """None, or the album name in uppercase (the menu font: $20-$5F)."""
    if album is None:
        return None
    if not isinstance(album, str):
        raise SongError(f"album must be a string or None, got {album!r}")
    album = album.upper()
    if not 1 <= len(album) <= 16:
        raise SongError(f"album {album!r} must be 1-16 characters")
    if any(not 0x20 <= ord(c) < 0x60 or c in _TITLE_BAD for c in album):
        raise SongError(f'album {album!r}: use letters, digits, space and ! to _ without " \\')
    return album


class Song:
    """A song: `Song(name="FirstSteps", title="FIRST STEPS", bpm=120)`.

    name   label part: the header label is Song_<name>; must be an identifier
           and unique among the songs in the ROM.
    title  shown in game; up to 16 characters, stored uppercase.
    bpm    tempo (quarter notes per minute); beats are quarter notes.
    level  the NORMAL chart's level, shown on the song select: 1 (easiest)
           to 10, or None (default) to show none.
    album  the album the song belongs to (None = none): up to 16
           characters, stored uppercase. The song select pages through
           ALL SONGS and the albums with Left/Right.
    scene  scene script: None (default) = `scenes/<score stem>.asm` next to
           the score if that file exists; "path" = that file (relative to the
           score's directory); False = none. The file defines <name>_Scene.
    lead_frames  silence before the music starts (default 2 s = 119 frames,
           at most 254): the song clock starts at 0, the music and beat 0 at
           this frame, so the first notes scroll in before they are due.
    tail_frames  silence after the last event before the song ends (2 s).
    meter  the song's (first) meter, "4/4" by default: where the playfield
           draws bar and beat lines, and what `song.bar` counts. Later
           meters: `song.meter(...)`. With groups: `meter=("7/8", (3, 2, 2))`.
           `beats_per_bar=3` is short for "3/4".
    pickup  beats before the first bar line (bar 1), 0 by default.
    """

    def __init__(self, name, title, bpm, *, level=None, album=None, scene=None, lead_frames=LEAD_FRAMES,
                 tail_frames=TAIL_FRAMES, meter=None, pickup=0,
                 beats_per_bar=None):
        if not isinstance(name, str) or not _NAME.match(name):
            raise SongError(f"song name {name!r} must be an identifier (letters, digits, _)")
        if not isinstance(title, str):
            raise SongError("title must be a string")
        title = title.upper()
        if len(title) > 16:
            raise SongError(f"title {title!r} is longer than 16 characters")
        if any(not (32 <= ord(c) < 127) or c in _TITLE_BAD for c in title):
            raise SongError(f'title {title!r}: use printable ASCII without " \\ {{ }}')
        self.name = name
        self.title = title
        self.album = _check_album(album)
        try:
            self.clock = Clock(bpm)
        except (ValueError, TypeError) as e:
            raise SongError(f"bpm: {e}") from None
        if not 1 <= self.clock.bpm <= 0xFFFF:
            raise SongError("bpm must be 1-65535")
        self.levels: dict[str, int | None] = {d: None for d in DIFFICULTIES}
        self.levels["normal"] = _check_level(level)
        if not (scene is None or scene is False or scene == 0 or isinstance(scene, (str, os.PathLike))):
            raise SongError(f"scene must be a file path, None (find it) or False (none), got {scene!r}")
        if isinstance(scene, str) and not scene.strip():
            raise SongError("scene path is empty")
        self.scene = scene
        # The score file this song was loaded from (set by the CLI's load_song);
        # used to find its scene script.
        self.score: pathlib.Path | None = None
        if not isinstance(tail_frames, int) or tail_frames < 0:
            raise SongError("tail_frames must be a non-negative int")
        self.tail_frames = tail_frames
        if (not isinstance(lead_frames, int) or isinstance(lead_frames, bool)
                or not 0 <= lead_frames <= MAX_LEAD_FRAMES):
            raise SongError(f"lead_frames must be an int from 0 to {MAX_LEAD_FRAMES}")
        self.lead_frames = lead_frames
        if meter is not None and beats_per_bar is not None:
            raise SongError("give meter or beats_per_bar, not both")
        if beats_per_bar is not None:
            first = meter_of_beats(beats_per_bar)
        else:
            meter, groups = meter if isinstance(meter, tuple) and len(meter) == 2 else (meter, None)
            first = DEFAULT_METER if meter is None else parse_meter(meter, groups)
        self.meters = MeterMap(first, pickup)
        self.tracks: dict[int, Track] = {}
        self.parts: list[Track] = []
        self.chart = Chart()                      # the NORMAL chart
        self.charts: dict[str, Chart] = {"normal": self.chart}
        self.keysounds = Keysounds()              # shared by every chart

    @property
    def bpm(self):
        return self.clock.bpm

    @property
    def level(self):
        """The NORMAL chart's level (None = none shown)."""
        return self.levels["normal"]

    # -- difficulties ------------------------------------------------------------
    def chart_for(self, difficulty, *, level=None) -> Chart:
        """The chart of a difficulty, "easy", "normal" or "hard" (made on first
        use; "normal" is `song.chart`), and its level (1-10) if given.

        All charts share the music, the sound table and `song.keysounds`. A
        song needs at least one chart with notes; a chart without notes is
        left out (only NORMAL is kept when no chart has notes).
        """
        d = str(difficulty).lower()
        if d not in DIFFICULTIES:
            raise SongError(f"difficulty must be one of {', '.join(DIFFICULTIES)}, got {difficulty!r}")
        if level is not None:
            self.levels[d] = _check_level(level)
        if d not in self.charts:
            self.charts[d] = Chart()
        return self.charts[d]

    # -- tracks --------------------------------------------------------------
    def track(self, channel, instrument=None) -> Track:
        """The music track of a channel (pulse1, pulse2, wave, noise)."""
        ch = channel_id(channel)
        if ch not in self.tracks:
            self.tracks[ch] = Track(ch)
        t = self.tracks[ch]
        if instrument is not None:
            t.use(instrument)
        return t

    @property
    def pulse1(self) -> Track:
        return self.track("pulse1")

    @property
    def pulse2(self) -> Track:
        return self.track("pulse2")

    @property
    def wave(self) -> Track:
        return self.track("wave")

    @property
    def noise(self) -> Track:
        return self.track("noise")

    def part(self, instrument=None, name="part", *, auto=True) -> Track:
        """A player part: notes that are not in the music, only in the charts
        (via `chart.from_track(part, ...)`). The player plays them.

        In every chart, the part's notes that no `from_track` call of that
        chart turned into chart notes are auto notes: the game plays them at
        their time, so a chart that leaves notes out (EASY) leaves no holes
        in the melody. `auto=False`: no auto notes (for a part charted by
        hand with `chart.note`, whose notes `from_track` never sees).
        """
        if not isinstance(auto, bool):
            raise SongError(f"part {name!r}: auto must be True or False, got {auto!r}")
        t = Track(None, instrument, name)
        t.auto = auto
        self.parts.append(t)
        return t

    # -- meters ----------------------------------------------------------------
    def meter(self, meter, *, beat, groups=None) -> None:
        """From `beat` (the start of a bar) on, the song is in `meter` ("7/8").

        groups  the lines of a bar, in the meter's unit, adding up to its
                numerator: `groups=(2, 2, 3)`. Default: see `parse_meter`.
        Write the changes in order. `Song(meter=...)` is the first meter.
        """
        self.meters.add(parse_meter(meter, groups), beat)

    # -- helpers ---------------------------------------------------------------
    def bar(self, n) -> object:
        """Beat where bar `n` starts (bars count from 1), by the meters given so far."""
        return self.meters.bar(n)

    def frame(self, beat) -> int:
        """Music frame of a beat (from where the music starts)."""
        return self.clock.frame(beat)

    def song_frame(self, beat) -> int:
        """Song frame of a beat, as in the chart: the lead-in + its music frame."""
        return self.lead_frames + self.clock.frame(beat)

    # -- output ------------------------------------------------------------------
    def build(self, *, source=None, fold=True):
        from .emit import build
        return build(self, source=source, fold=fold)

    def compile(self, *, source=None, fold=True) -> str:
        """The song as assembly text."""
        return self.build(source=source, fold=fold).asm

    def emit(self, path, *, source=None, fold=True) -> None:
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.compile(source=source, fold=fold))

    def __repr__(self):
        chans = ", ".join(CHANNEL_NAMES[c] for c in sorted(self.tracks))
        return f"Song({self.name!r}, {self.title!r}, bpm={self.bpm}, tracks=[{chans}])"
