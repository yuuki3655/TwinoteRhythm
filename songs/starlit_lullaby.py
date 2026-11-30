"""Starlit Lullaby: a slow waltz in F major, 3/4 at 88 BPM, 30 bars (~62 s).

The player sings the lullaby on the wave channel (a soft triangle). The GB
plays a plucked bass (pulse 1), a harp arpeggio (pulse 2) and, from the
middle on, a quiet shaker (noise).

    bars  0-3   intro   the harp alone, then three notes to find the lanes
    bars  4-11  A       the tune: F Am Bb F | Dm Gm C F
    bars 12-19  B       higher, on long notes: a RIGHT hold (music box
                        voice), a LEFT hold (a whisper), then a 4-bar DOWN
                        hold (an octave lower, like a cello)
    bars 20-27  A'      the tune again: an UP hold (an octave higher, the
                        stars), then a RIGHT hold
    bars 28-29  outro   the last phrase under a LEFT hold, a final chord

The chart is sparse (never more than one note a beat) and every D-pad hold
is a SILENT shifter. Free presses fit the harmony: at every bar the four
buttons are set to that bar's chord tones (SELECT lowest ... A highest), in
the voice and octave of any hold that is held then.

Charts: NORMAL (level 2) is the above. HARD (level 4) has the same notes and
lanes with the D-pad shaping nearly every phrase from bar 5 on: an UP tap
lifts bar 5's note an octave, RIGHT/LEFT holds shape the A section too,
holds overlap into diagonals (DOWN+RIGHT: the music box an octave lower in
bars 18-19; UP+RIGHT: an octave higher in bars 22-23), and twelve phrase
ends are two-button chords (SELECT+START or B+A) instead of four.
"""
from songc import Noise, Pulse, Song, Wave, WAVE_SINE, WAVE_TRIANGLE
from songc.pitch import parse_pitch

song = Song(name="StarlitLullaby", title="STARLIT LULLABY", album="WARM UP", bpm=88, level=2, beats_per_bar=3)

# --- Voices ---------------------------------------------------------------
voice = Wave(pattern=WAVE_TRIANGLE, volume=1, name="lullaby")    # player
whisper = Wave(pattern=WAVE_SINE, volume=2, name="whisper")       # LEFT held
music_box = Wave(pattern=[15] * 6 + [9] * 4 + [3] * 6 + [0] * 16,  # RIGHT held
                 volume=2, name="music box")
bass = Pulse(duty=2, env=0x86, name="bass")
harp = Pulse(duty=2, env=0x53, name="harp")
drums = Noise(standard=False, shaker=(0x00, 0x32), thump=(0x71, 0x81))

BAR = 3
BARS = 30
# One chord per bar.
CHORDS = (["F", "Bb", "F", "C"]                                  # intro
          + ["F", "Am", "Bb", "F", "Dm", "Gm", "C", "F"]         # A
          + ["Bb", "C", "Am", "Dm", "Gm", "C", "F", "C"]         # B
          + ["F", "Am", "Bb", "F", "Dm", "Gm", "C", "F"]         # A'
          + ["Bb", "F"])                                         # outro
assert len(CHORDS) == BARS
TRIADS = {"F": "F A C", "Bb": "Bb D F", "C": "C E G", "Am": "A C E",
          "Dm": "D F A", "Gm": "G Bb D"}
BASS_ROOT = {"F": "F2", "Bb": "Bb2", "C": "C3", "Am": "A2", "Dm": "D3", "Gm": "G2"}
BASS_FIFTH = {"F": "C3", "Bb": "F2", "C": "G2", "Am": "E3", "Dm": "A2", "Gm": "D3"}
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "Bb": 10}
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "Bb", "B"]


def chord_tones(chord, low, count):
    """The first `count` tones of `chord` from pitch name `low` up."""
    pcs = {PC[n] for n in TRIADS[chord].split()}
    octave, pc = int(low[-1]), PC[low[:-1]]
    out = []
    while len(out) < count:
        if pc in pcs:
            out.append(f"{NAMES[pc]}{octave}")
        pc += 1
        if pc == 12:
            pc, octave = 0, octave + 1
    return out


# --- Music ------------------------------------------------------------------
b = song.track("pulse1", bass)
h = song.track("pulse2", harp)
d = song.track("noise", drums)
for bar, chord in enumerate(CHORDS):
    if bar < 2:
        b.rest(BAR)
    elif bar == BARS - 1:
        b.notes(f"{BASS_ROOT[chord]}/2.")
    else:
        b.notes(f"{BASS_ROOT[chord]}/2 {BASS_FIFTH[chord]}/4")
    t1, t2, t3, t4 = chord_tones(chord, "F3", 4)
    if bar == BARS - 1:
        h.notes(f"{t1}/8 {t2} {t3} {t4} {t3}/4")
    else:
        h.notes(f"{t1}/8 {t2} {t3} {t4} {t3} {t2}")
    if 12 <= bar < 28:
        d.notes("thump/4 shaker shaker" if bar % 4 == 0 else "r/4 shaker shaker")
    else:
        d.rest(BAR)

# --- The lullaby (the player's part) -------------------------------------
melody = song.part(voice, name="lullaby")
harmony = song.part(voice, name="chord notes")
TUNE_A = ("C5/4 F5 G5 | A5/2. | Bb5/4 A5 G5 | F5/2 C5/4 |"
          " D5/4 F5 A5 | G5/2 F5/4 | E5/4 G5 C6 | F5/2.")
melody.at(2 * BAR).notes("A5/2. | G5/2 E5/4")                         # intro
melody.at(4 * BAR).notes(TUNE_A)                                     # A
melody.notes("D6/4 C6 Bb5 | C6/2 G5/4 | A5/4 C6 E6 | D6/2. |"        # B
             " Bb5/4 A5 G5 | G5/2 E5/4 | F5/4 A5 C6 | Bb5/2.")
melody.notes(TUNE_A)                                                 # A'
melody.notes("D5/4 F5 Bb5 | A5/2.")                                  # outro
# Two-button chords at the ends of the phrases (neighbouring buttons only).
harmony.at(11 * BAR).note("C5", 3)        # F5 + C5: SELECT + START
harmony.at(19 * BAR).note("G5", 3)        # Bb5 + G5: B + A
harmony.at(27 * BAR).note("C5", 3)        # F5 + C5: SELECT + START
harmony.at(29 * BAR).note("C6", 3)        # A5 + C6: B + A
CHORD_LANES = {"C5": "SELECT", "G5": "B", "C6": "A"}

# Lower notes on the left, higher on the right.
LANES = {"C5": "SELECT", "D5": "SELECT", "E5": "START", "F5": "START",
         "G5": "B", "A5": "B", "Bb5": "A", "C6": "A", "D6": "A", "E6": "A"}
# The first half of B sits higher: the lanes move up with it.
LANES_HIGH = {"G5": "SELECT", "A5": "START", "Bb5": "B", "C6": "B", "D6": "A", "E6": "A"}

# --- D-pad holds: SILENT shifters (bar, bars, direction, voice, transpose) ---
HOLDS = [
    (12, 2, "RIGHT", music_box, 0),
    (14, 2, "LEFT", whisper, 0),
    (16, 4, "DOWN", voice, -12),
    (20, 2, "UP", voice, 12),
    (24, 2, "RIGHT", music_box, 0),
    (28, 2, "LEFT", whisper, 0),
]
chart = song.chart


def shift_at(bar):
    """(direction, voice, transpose) of the hold over `bar`, or None."""
    for start, length, direction, v, tr in HOLDS:
        if start <= bar < start + length:
            return direction, v, tr
    return None


for bar in range(BARS):
    s, e = bar * BAR, (bar + 1) * BAR
    direction, v, tr = shift_at(bar) or (None, voice, 0)
    lanes = LANES_HIGH if 12 <= bar < 16 else LANES
    chart.from_track(melody, lanes, start=s, end=e, voice=v, transpose=tr)
    chart.from_track(harmony, CHORD_LANES, start=s, end=e, voice=v, transpose=tr)
for start, length, direction, _, _ in HOLDS:
    chart.hold(direction, beat=start * BAR, beats=length * BAR)  # silent

# --- HARD chart: the D-pad shapes nearly every phrase -----------------------
# The same notes and lanes, with more SILENT shifters: RIGHT music box, LEFT
# whisper, UP an octave higher, DOWN an octave lower. Holds on different axes
# overlap into diagonals (DOWN+RIGHT: the music box an octave lower; UP+RIGHT:
# an octave higher), an UP tap lifts one note, and more phrase ends are
# two-button chords.
hard = song.chart_for("hard", level=4)
HARD_HOLDS = [  # (bar, bars, direction)
    (6, 2, "RIGHT"), (8, 2, "LEFT"),
    (12, 2, "RIGHT"), (14, 2, "LEFT"), (16, 4, "DOWN"), (18, 2, "RIGHT"),
    (20, 4, "UP"), (22, 2, "RIGHT"), (24, 2, "DOWN"), (26, 2, "RIGHT"),
    (28, 2, "LEFT"),
]
HARD_TAPS = {5: "UP"}            # bar: a SILENT tap on the bar's (only) note
SHAPES = {"RIGHT": (music_box, 0), "LEFT": (whisper, 0), "UP": (None, 12), "DOWN": (None, -12)}
# Chord notes on the long notes that end phrases (bar: pitch, lane), next to
# the melody's button. They are not in a part: the chord's second note.
HARD_CHORDS = {7: ("C5", "SELECT"), 9: ("Bb5", "A"), 13: ("E6", "A"), 15: ("A5", "B"),
               17: ("Bb5", "A"), 21: ("C6", "A"), 23: ("C5", "SELECT"), 25: ("Bb5", "A")}


def hard_shift(bar):
    """(voice, transpose) of `bar` under the HARD chart's holds and taps."""
    dirs = [d for start, length, d in HARD_HOLDS if start <= bar < start + length]
    dirs += [HARD_TAPS[bar]] if bar in HARD_TAPS else []
    v, tr = voice, 0
    for d in dirs:
        dv, dt = SHAPES[d]
        v, tr = dv or v, tr + dt
    return v, tr


for bar in range(BARS):
    s, e = bar * BAR, (bar + 1) * BAR
    v, tr = hard_shift(bar)
    lanes = LANES_HIGH if 12 <= bar < 16 else LANES
    hard.from_track(melody, lanes, start=s, end=e, voice=v, transpose=tr)
    hard.from_track(harmony, CHORD_LANES, start=s, end=e, voice=v, transpose=tr)
    if bar in HARD_TAPS:
        hard.tap(HARD_TAPS[bar], beat=s)                         # silent
    if bar in HARD_CHORDS:
        pitch, lane = HARD_CHORDS[bar]
        under = next(n for n in melody.note_list if n.beat == s)
        hard.note(lane, s, v(parse_pitch(pitch) + tr, beats=under.beats))
for start, length, direction in HARD_HOLDS:
    hard.hold(direction, beat=start * BAR, beats=length * BAR)  # silent

# --- Keysounds: free presses play the bar's chord tones ---------------------
BUTTONS = ["SELECT", "START", "B", "A"]
for bar, chord in enumerate(CHORDS):
    at = song.keysounds.at(beat=bar * BAR)
    tones = chord_tones(chord, "C5", 4)
    for button, tone in zip(BUTTONS, tones):
        at.set(button, voice(tone, beats=2))
    if shift := shift_at(bar):
        direction, v, tr = shift
        for button, tone in zip(BUTTONS, tones):
            at.set(f"{direction}+{button}", v(parse_pitch(tone) + tr, beats=2))
