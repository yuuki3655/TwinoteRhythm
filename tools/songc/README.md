# songc: the song compiler

A score is a Python script that builds a `Song`. songc runs it and writes one
assembly file per song, using the macros in `src/include/song.inc`.

```sh
PYTHONPATH=tools python -m songc songs/first_steps.py -o build/songs/first_steps.asm
PYTHONPATH=tools python -m songc songs/first_steps.py --flat   # no loops/calls, to stdout
```

The Makefile does this for every `songs/*.py`. The script must leave the song
in a variable named `song`. Python 3.12+, standard library only.

## Example

```python
from songc import SILENT, Noise, Pulse, Song, Wave, WAVE_TRIANGLE

song = Song(name="FirstSteps", title="FIRST STEPS", bpm=120, level=3)

lead = Pulse(duty=2, env=0xF3)          # its sounds play on pulse1
wave = Wave(pattern=WAVE_TRIANGLE, volume=1)
bass = Pulse(duty=1, env=0xA2)
drums = Noise()                         # standard kit

melody = song.part(lead)                # the player plays this: chart only, not in the music
melody.notes("C5/4 E5 G5 E5 | A5 G5/8 E5 C6/4 A5")

b = song.track("pulse2", bass)          # music
with b.repeat(2):
    b.notes("C3/8 C4 C3 C4 C3 C4 C3 C4")

song.track("noise", drums).pattern("k/8 h s h", repeat=4)

song.chart.from_track(melody, {"C5": "SEL", "E5": "STA", "G5": "B", "A5": "B", "C6": "A"})
song.chart.hold("UP", beat=4, beats=4, sound=drums("open"))
song.chart.hold("RIGHT", beat=12, beats=4)   # silent: the D-pad is a shifter
song.chart.tap("RIGHT", beat=8, sound=wave("F5"))
song.chart.note("LEFT+B", beat=9, sound=wave("A5", beats=2))
song.keysounds.at(beat=0).set("DOWN+A", lead("A3"))
```

`songs/first_steps.py` is a complete song.

## Song

`Song(name, title, bpm, *, level=None, album=None, scene=None, lead_frames=119, tail_frames=119, meter="4/4", pickup=0, beats_per_bar=None)`

- `name`: the header label is `Song_<name>`. It must be an identifier and
  unique among the songs (the CLI checks the other files in `songs/`).
- `title`: up to 16 characters, stored uppercase, printable ASCII without `" \ { }`.
- `bpm`: quarter notes per minute, also a fraction (`Fraction`, `"136.5"`).
  The header's BPM (shown on the song select, `SONG_BPM`) is rounded; the
  music, the charts, the lines, the scene's beat and `scene_wait_beat` are
  exact (`song_tempo`). **A beat is a quarter note** everywhere.
- `level`: the NORMAL chart's level, which the song select shows next to
  the BPM (a star and the number), 1 (easiest) to 10. `None` (default) shows
  none. Levels are not part of the save's song ID, so changing one keeps the
  chart's best result. Other charts: see [Difficulties](#difficulties).
- `album`: the album the song belongs to, or `None` (default) for none. Up
  to 16 characters, stored uppercase: letters, digits, space and the
  symbols `!` to `_` without `" \`. The song select pages through ALL SONGS
  and each album with Left/Right. songc writes it as `song_album "NAME"`;
  hand-written songs use that line too.
- `scene`: the scene script (see [Scenes](#scenes)). `None` finds it, a path
  names it, `False` turns it off.
- `lead_frames` (0-254, default 119 = 2 s): silence before the music. The
  song clock starts at 0 and the notes scroll in; the music, beat 0 and the
  scene's script time start at frame `lead_frames` (header field
  `SONGHDR_LEAD`; the driver delays every channel by it). So the first note
  can't come before 2 s.
- `meter`, `pickup`, `beats_per_bar`: see [Meters](#meters).
- The header's length is the last event (note end, hold end, chart sound end)
  plus `tail_frames` (default 119 = 2 s of silence before the results).
- `song.frame(beat)` is a beat's music frame; `song.song_frame(beat)` adds the
  lead, as in the chart.

## Meters

The playfield draws a solid line at every bar and a dotted one at every beat.
A song is in 4/4 unless it says otherwise; meters only place these lines and
`song.bar(n)`, they change nothing about the music or the charts.

```python
song = Song(..., meter="5/4")                          # the first meter
song.meter("4/4", beat=40)                             # from beat 40 on
song.meter("2/4", beat=168)
song.meter("7/8", beat=170, groups=(3, 2, 2))          # where its lines go
```

- A meter is `"N/D"`: N from 1 to 32, D = 1, 2, 4 or 8. Beats are always
  quarter notes, so a 3/2 bar is 6 beats and a 7/8 bar 3.5.
- `groups` (also `meter=("7/8", (3, 2, 2))`) says how far apart a bar's lines
  are, in the meter's unit, adding up to its numerator. Without it there is a
  line every quarter (3/2 too: `groups=(1, 1, 1)` draws its halves), except in
  /8: every dotted quarter when N is a multiple of 3 (6/8, 12/8), and with an
  odd N the last line's group is 3 long (5/8 = 2+3, 7/8 = 2+2+3). Lines less
  than 8 px apart are not all drawn.
- `song.meter` changes are written in order, each at the start of a bar of
  the meter before it (or songc stops).
- `pickup=1`: bar 1 starts at beat 1, not at 0 (in beats, whole 8ths, less
  than a bar). The pickup and the lead-in count back in the first meter.
- `beats_per_bar=3` is short for `meter="3/4"` (3.5: 7/8).
- `song.bar(n)` is the beat where bar `n` starts (from 1), by the meters given
  so far: give them first.
- Output: a `<Name>_Meters` map (`meter_map`, `meter`), declared with
  `song_meters` before `song_begin`; none for a song in 4/4 throughout, unless
  its BPM isn't a whole number: the map also holds the exact tempo
  (`song_tempo`), so the lines and the scene don't drift from the notes.

## Instruments and sounds

| Instrument | On a track | As a sound |
|---|---|---|
| `Pulse(duty=2, env=0xF3, sweep=None, channel="pulse1")` | `duty_env` (+ `sweep` on pulse1) | `lead("E5", beats=1)` on its `channel` |
| `Wave(pattern, volume=1)` | `wave_inst` | `wave("E6")` |
| `Noise(**drums)` | `envelope` + `noise_hit` per drum | `drums("crash", beats=2)` |

- `duty` 0-3; `env` is the NRx2 byte; `sweep` is NR10.
- `pattern` is 16 bytes (or 32 samples 0-15). Stock patterns: `WAVE_TRIANGLE`,
  `WAVE_SAW`, `WAVE_SQUARE`, `WAVE_SINE`. `volume` is the NR32 code: 0 mute,
  1 100 %, 2 50 %, 3 25 %.
- `Noise()` is the standard kit: `kick`/`k`, `snare`/`s`, `hat`/`h`, `open`/`o`,
  `crash`/`c`, `tom`/`t`. Add drums with `Noise(clap=Drum(0x31, 0xC1))` or
  `Noise(clap=(0x31, 0xC1))`. A drum is an NR43 value and an NR42 envelope.
- A sound's length is `beats=` or `frames=` (1-255; long ones are clamped to
  255). Without one, a note from `from_track` uses the note's length and
  everything else 1 beat.
- Identical sounds share one sound-table entry. IDs are table indices in order
  of first use in the chart, at most 254 (IDs 0-253; `$FE` is `SOUND_SILENT`,
  `$FF` is `SOUND_NONE`).
- `SILENT` goes wherever a sound goes (notes, taps, holds, `keysounds.set`)
  and plays nothing (`SOUND_SILENT`). `sound=None` means `SOUND_NONE` (the
  built-in off sound).
- Without a `sound=`: D-pad taps and holds are `SILENT` (the D-pad is a
  shifter for the buttons), button notes and button holds are `SOUND_NONE`.

## Tracks

`song.track("pulse1" | "pulse2" | "wave" | "noise", instrument)` is the music
of a channel (also `song.pulse1` etc). `song.part(instrument)` is a player
part: its notes go into the chart through `from_track`, not into the music.
The part's notes a chart doesn't play are that chart's
[auto notes](#auto-notes): the game plays them.

Writing appends at a cursor (in beats):

| Method | |
|---|---|
| `t.notes("C5/8 E5 G5/4 r/4")` | notes in the notation below; returns the notes |
| `t.note("C5", beats)`, `t.rest(beats)`, `t.tie(beats)` | single events |
| `t.use(instrument)` | voice for the following notes |
| `t.pan("L" \| "R" \| "LR" \| 0-3)` | stereo position |
| `t.at(beat)` | move the cursor |
| `with t.repeat(n): ...` | play the block n times |
| `t.pattern(text, repeat=n)` | `notes(text)` n times |

### Notation

Tokens separated by spaces: `HEAD[DURATION][*COUNT]`.

- HEAD: a pitch `C5`, `F#4`, `Fs4`, `Bb3` (C2-B7); a drum name on noise
  tracks; `r` rest; `~` tie (lengthen the previous note); `|` bar line (ignored).
- DURATION: `/4` quarter = 1 beat, `/8` eighth, `/1` whole ... `/4.` dotted,
  `/4..` double dotted, `/8t` triplet; `:3`, `:1.5`, `:1/3` = beats. Omitted:
  the previous duration (the first default is 1 beat).
- `*COUNT` repeats the token: `h/8*4`.

## Chart

| Call | |
|---|---|
| `song.chart.note("LEFT+B", beat=14, sound=s)` | a button note (a combination note: plus a silent D-pad tap, see below), or a D-pad tap |
| `song.chart.tap("UP", beat=20, sound=s)` | a D-pad tap (no button) |
| `song.chart.hold("DOWN", beat=24, beats=4, sound=s)` | a D-pad long note: UP, DOWN, LEFT or RIGHT |
| `song.chart.hold("A", beat=24, beats=2, sound=s)` | a button long note: one button, with the D-pad keys it needs (`"LEFT+B"`: a combination long note, see below) |
| `song.keysounds.at(beat=32).set("DOWN+A", s)` | set a keysound-table entry (chainable; `s` may be `SILENT` or `None`) |
| `song.chart.from_track(track, lane_map, start=, end=, voice=, transpose=, dpad=)` | one note per track note |

Key names: `UP DOWN LEFT RIGHT SELECT/SEL START/STA B A`, joined with `+`.
A chord is several notes at the same beat.

`from_track` looks up each note's lane in `lane_map`: full pitch (`"C5"`)
first, then pitch class (`"C"`), drum names on drum tracks, or pass a
function `note -> combo`. A lane of `None` leaves the note out. The sound is
the note's instrument (or `voice`) playing its pitch + `transpose` for the
note's length. `dpad="LEFT"` adds D-pad keys to every combo. `start`/`end`
select notes by beat (end excluded).

**Held D-pad keys.** A button press includes the D-pad state at that moment,
so songc adds to each button note (and button hold) the direction of any
D-pad hold that is held then (from its start frame, end frame excluded) and
any D-pad tap at the same frame. `B` during a DOWN hold is stored as
`DOWN+B`; the comment shows `B (+DOWN)`.
Holds on different axes may overlap (an UP hold and a LEFT hold): a note
during both gets both directions. D-pad taps are stored as written.

**Combination notes are two notes** (each lane is judged on its own). The
game hits a button note with its button whatever the D-pad state, so the
D-pad part is a note of its own: for the directions a button note is written
with that no hold holds and no tap at its frame has, songc adds a **silent
D-pad tap** on the same frame (two directions: one diagonal tap; button notes
on one frame share it). `LEFT+B` alone becomes a LEFT tap and a LEFT+B note
(the comment says `LEFT (D-pad part of LEFT+B)`); `LEFT+B` on a LEFT hold,
or with a LEFT tap you wrote at that beat, adds nothing. Write the tap
yourself to give it a sound. A button hold is the same: `hold("LEFT+B")` is
a LEFT tap and a B hold (the hold's head is hit with B alone).

**Button holds.** The head plays the hold's sound; the button is then held
to the end (the same forgiving rules as D-pad holds). While a button's hold
is held (start frame included, end frame excluded) that button can't have
a note; a note on the end frame is fine. Other buttons can (B notes during
an A hold), and holds of different buttons may overlap.

### Auto notes

Player parts are not in the music, so a note a chart leaves out would leave
a hole in the melody. Instead, in every chart, **each note of a player part
that the chart does not play becomes an auto note**: the game plays it by
itself at its time, not drawn and not judged (no score, combo or
auto-pause).

- A part note is played by a chart when one of **that chart's**
  `from_track(...)` calls turned it into a chart note. Notes `from_track`
  leaves out (lane `None`, outside `start`/`end`) and notes never passed to
  that chart's `from_track` are auto notes of that chart. Notes added with
  `chart.note(...)` don't count, even when they play the same pitch.
- The sound is what `from_track` would have made, for the note's length:
  - a note a call **left out with lane `None`** (inside its `start`/`end`)
    takes that call's `voice=` and `transpose=`, exactly as if it had been
    charted (`dpad=` doesn't matter). If several calls of the chart leave
    it out, the last one decides. A transpose out of range is an error
    naming the note, as for charted notes (parts with `auto=False` make no
    sound, so no error).
  - a note **no call of the chart passed to its lane map** (outside every
    call's `start`/`end`) is the note's own instrument playing its pitch (or
    drum). To give such notes a voice, pass them through `from_track` with a
    lane of `None`: `chart.from_track(part, lambda n: None, start=s, end=e,
    voice=v, transpose=t)`.
- One channel plays one sound at a time: an auto note is left out when a
  chart note or hold starts on the same frame with a sound on the same
  channel (the player's note is heard; SOUND_NONE counts as noise, SILENT
  as no channel). Of several auto notes on one frame and channel, the first
  part's (in `song.part` order) is kept.
- `song.part(instrument, auto=False)`: the part never makes auto notes, for
  a part that only serves as notation for notes charted by hand with
  `chart.note` (`from_track` never sees them, so they would all be auto
  notes).
- Auto notes share the sound table and count for the song's length (an auto
  note after the last chart note lengthens the song) and the bank size.
- Output: one list per chart that has some, `<Name>_Autos` (NORMAL),
  `<Name>_AutosEasy`, `<Name>_AutosHard`: `chart_auto frame, sound` lines
  ending with `chart_end`, declared with `song_autos` before `song_begin`.
  `Build.charts[i].autos` / `.auto_ids` hold them.

### Checks

Errors (all listed at once, each with its beat): Up+Down or Left+Right
together (in a note, a chord, or with a held hold, e.g. a RIGHT tap or a
RIGHT+A note during a LEFT hold); more than one button in a note; a hold that
is not exactly one direction or one button, or has no length; two holds on the
same axis that overlap (UP and DOWN, LEFT and LEFT...), or two holds of the
same button; a tap of a direction that is already held; a note of a button
whose hold is held; all four buttons at the same frame, counting the ones
button holds hold then (soft-reset combo); the same combo twice at one frame;
bad keysound combos; events after frame 65535.

Warnings: chords of two or more buttons that are not neighbours (only
SELECT+START and B+A are), counting the buttons button holds hold then; pan 0 on a channel that player sounds use (they
take the music's pan, so they would be silent).

## Difficulties

A song can have up to three charts, EASY, NORMAL and HARD. `song.chart` is
the NORMAL one; `song.chart_for("easy" | "hard", level=...)` makes (or
returns) the others. They are ordinary charts (`note`, `hold`,
`from_track`, ...) and share the music, the sound table (sounds are
deduplicated across charts) and `song.keysounds`:

```python
song = Song(name="NeonDrive", title="NEON DRIVE", bpm=156, level=6)   # NORMAL: level 6
song.chart.from_track(melody, lanes)                                  # NORMAL
easy = song.chart_for("easy", level=3)
easy.from_track(melody, lanes, start=0, end=song.bar(20))             # EASY: fewer notes
hard = song.chart_for("hard", level=9)
```

- Any of the three may be missing: a song with only EASY and HARD charts
  leaves `song.chart` empty. A chart without notes is left out (with a
  warning, except NORMAL when no chart has notes).
- The checks run on every chart; their messages start with the chart
  ("HARD chart, beat 12: ...") when the song has more than one.
- On the song select the player chooses a difficulty with Select; a song
  without that chart plays the closest one it has, easier first. Each chart
  has its own best result.
- Player parts are not in the music: the part notes a chart leaves out
  are its [auto notes](#auto-notes), played by the game, so an EASY chart
  can simply leave notes out (`from_track` over fewer bars, or a lane map
  with `None` lanes). An easier chart can also keep the melody's notes on
  simpler keys (every note carries its own sound, so a note that needs a
  D-pad combo on HARD can carry the same sound on a plain button on EASY).
- Output: `<Name>_Chart` (NORMAL), `<Name>_ChartEasy`, `<Name>_ChartHard`,
  each ending with `chart_end`; EASY and HARD are declared with `song_chart`
  before `song_begin`.

## Scenes

A song can have a scene script (`song.inc`: `scene_default`,
`scene_wait_beat`, `scene_emote`...) that the scene module runs in step with
the song. songc looks for **`scenes/<score file stem>.asm` next to the score**:
for `songs/first_steps.py` that is `songs/scenes/first_steps.asm`.
`Song(..., scene="scenes/boss.asm")` names another file (relative to the
score's directory) and `scene=False` turns it off. Without a scene file the
header's scene is 0 (the default scene).

The scene file must define the label **`<name>_Scene:`**, where `<name>` is
the `Song(name=...)` (`FirstSteps_Scene:` for FirstSteps); songc checks that
it does. songc passes that label to `song_begin` and puts
`INCLUDE "songs/scenes/<stem>.asm"` at the end of the song file, so the
script lives in the song's section and bank: don't start a `SECTION` in it.
`SONG_BPM` (set by `song_begin`) is defined there, so `scene_wait_beat` works
(with a fractional BPM too; a script's own arithmetic with `SONG_BPM` is only
right when the BPM is a whole number).
Scene waits count from the start of the music (after the lead-in), like the
streams; code in `scene_asm` that reads `wSongFrame` adds `SONG_LEAD` (also
set by `song_begin`).
The scene's bytes are not in songc's bank size estimate; rgblink reports an
overflow. The INCLUDE path is relative to the current directory (the
repository root when `make` runs songc), or absolute for a file outside it.

```asm
FirstSteps_Scene:
    scene_default
    scene_wait_beat 4
    scene_emote EMOTE_NOTE, 30
    scene_end
```

**Custom scenes.** If the scene file also defines **`<name>_SceneDef:`** (a
scene definition: the song's own tiles, box, palettes and animation hooks),
songc passes it as `song_begin`'s 10th argument (header field
`SONGHDR_SCENE_DEF`). Art goes in `scenes/<stem>/*.png`; the Makefile converts
it and defines `SONG_GFX_DIR` for the song. See
[docs/custom-scenes.md](../../docs/custom-scenes.md).

## Timing

Frame rate 59.7275 Hz. Every event's music frame is `round(beat * 60 / bpm * 59.7275)`
from its **absolute** beat, and every length is a difference of absolute
frames, so nothing drifts. Chart events are stored as song frames (music frame
+ `lead_frames`); audio streams start at music frame 0 (the driver waits for the
lead): at 120 BPM, eighth notes are 15 or 14 frames long,
but note *n* always starts at exactly its own frame. Lengths over 255 frames are
split: `note` + `tie`, `rest` + `rest`, `noise_hit` + `tie`.

## Output

Deterministic, commented assembly in the song's own section (`song_begin`,
with the length and the lead as its last two arguments): header, `audio_header`, one stream per used channel, subroutines, wave
patterns, the sound table, each chart (sorted by frame, ending in
`chart_end`) followed by its auto note list if it has one, and, if there is
one, the scene file's `INCLUDE`. Comments give the beat and frame of every line (music frames in the streams;
the chart's numbers are song frames).

Repeats in the score are unrolled to absolute time first. songc then folds
runs that are identical frame for frame: repeated runs in a row become
`loop_begin`/`loop_end` (not nested), runs that occur in several places become
`call_pat` subroutines (no loops or calls inside). It only does so when it
saves bytes, and never makes more than 15 commands in a row without a note,
rest or tie (the driver reads at most 16 commands per frame). Repeats rarely
match exactly when a bar is not a whole number of frames, so loops tend to be
short. `--flat` turns the folding off.

## Tests

```sh
.venv/bin/python -m pytest tools/tests
```

The end-to-end test compiles `songs/first_steps.py`, assembles and links it
with RGBDS, and runs the bytecode back from the ROM bytes to check that every
note starts at its exact frame. `test_songc_scene.py` does the same with a
scene file next to a copy of the score.
