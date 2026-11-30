"""Midnight Chase: an 80s synth-rock run through the city at night, 132 BPM,
40 bars (~73 s). E minor for the verse, its relative G major for the
chorus, and a whole-step key change (F# minor / A major) for the last chorus.

Progressions:
    intro       Em Em C D            a stuttered hook (B/A alternating on
                                     one pitch), then a run down
    verse       Em C D Em | Em C D D  low call and high response, the last
                                     note a B long note
    pre-chorus  Am Bm C D            rising 8ths, an A long note to land
    chorus      C D Bm Em  x2        IV V iii vi in G: the hook descends in
                                     steps, chords on the downbeats
    interlude   Em Em C E            the intro hook under a DOWN hold (an
                                     octave lower), then an UP hold (higher)
    last chorus D E C#m F#m x2       the chorus a whole step up (C# major in
                                     bar 34, the leading tone)
    outro       F#m D E F#m          the hook slows down, a last long note

The GB plays a wave-channel synth bass (a 16th sequence in the intro and
interlude, a galloping octave pattern in the verse, octaves in the
chorus), pulse 2 (3+3+2 plucks, 8th and 16th arpeggios) and noise drums.
The player plays the lead on pulse 1.

The D-pad is a shifter (game-design.md): LEFT holds play a thin voice,
RIGHT holds a fat brass voice, DOWN/UP holds the melody an octave
lower/higher. LEFT+B is a stab on pulse 2.

Charts: NORMAL (level 5) is the above. EASY (level 2) plays the notes on
the beats, lanes by pitch, no chords; every note keeps NORMAL's sound on a
plain button, and the D-pad only gets the interlude's DOWN and UP holds.
HARD (level 8) is NORMAL plus more shifter holds (LEFT/RIGHT in the verse
and both choruses), B+A chords on the pre-chorus and chorus climbs,
silent UP taps that lift two low downbeats an octave, and two more stabs.
"""
import re

from songc import Noise, Pulse, Song, Wave
from songc.chart import BUTTONS
from songc.pitch import parse_pitch, show_name

song = Song(name="MidnightChase", title="MIDNIGHT CHASE", album="CITY LIGHTS", bpm=132, level=5)

# --- Voices ---------------------------------------------------------------
lead = Pulse(duty=1, env=0xF4, name="lead")               # player, pulse 1
thin = Pulse(duty=0, env=0xC3, name="thin lead")           # while LEFT is held
fat = Pulse(duty=2, env=0xF7, name="brass lead")           # while RIGHT is held
stab = Pulse(duty=1, env=0xF2, channel="pulse2", name="stab")   # LEFT+B / RIGHT+A
# A punchy synth bass: a square with a soft front edge. It starts at 0, so
# the channel makes no click when it starts.
bass = Wave(pattern=[0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 5,
                     9, 12, 14, 15, 15, 15, 15, 15, 15, 15, 14, 14, 13, 13, 12, 12, 3, 1],
            volume=1, name="synth bass")
pluck = Pulse(duty=2, env=0x61, name="pluck")
arp = Pulse(duty=1, env=0x52, name="arp")
pad = Pulse(duty=2, env=0x55, name="pad")
drums = Noise()

BAR = 4
#        intro              verse
CHORDS = ["Em", "Em", "C", "D", "Em", "C", "D", "Em", "Em", "C", "D", "D",
          # pre-chorus      chorus
          "Am", "Bm", "C", "D", "C", "D", "Bm", "Em", "C", "D", "Bm", "Em",
          # interlude       last chorus (a whole step up)
          "Em", "Em", "C", "E", "C", "D", "Bm", "Em", "C", "D", "B", "Em",
          # outro (a whole step up)
          "Em", "C", "D", "Em"]
KEY_CHANGE = 28                          # from this bar on: 2 semitones up
TONES = {  # chord tones, low to high (written key)
    "Em": ("E4", "G4", "B4", "E5"), "C": ("C4", "E4", "G4", "C5"),
    "D": ("D4", "F#4", "A4", "D5"), "Am": ("A3", "C4", "E4", "A4"),
    "Bm": ("B3", "D4", "F#4", "B4"), "B": ("B3", "D#4", "F#4", "B4"),
    "E": ("E4", "G#4", "B4", "E5"),
}
ROOT = {"Em": "E2", "E": "E2", "C": "C3", "D": "D3", "Am": "A2", "Bm": "B2", "B": "B2"}


def bar(n):
    return n * BAR


def key_of(b):
    return 2 if b >= KEY_CHANGE else 0


_PITCH_TOKEN = re.compile(r"^([A-G][#sb]?\d)(.*)$")


def up(text, semis):
    """`text` (songc notation) with every pitch moved by `semis` semitones."""
    out = []
    for tok in text.split():
        m = _PITCH_TOKEN.match(tok)
        out.append(show_name(parse_pitch(m[1]) + semis) + m[2] if m else tok)
    return " ".join(out)


# --- Music: synth bass (wave) -----------------------------------------------
b = song.track("wave", bass)
for n, chord in enumerate(CHORDS):
    k = key_of(n)
    lo = ROOT[chord]
    hi = show_name(parse_pitch(lo) + 12)
    if n < 4 or 24 <= n < 26:                     # intro, interlude: 16th sequence
        text = f"{lo}/16 {lo} {hi} {lo} " * 4
    elif n < 12 or 26 <= n < 28:                  # verse: gallop
        text = f"{lo}/8 {lo} {hi} {lo} {lo} {hi} {lo} {hi}"
    elif n < 16:                                  # pre-chorus: straight 8ths
        text = f"{lo}/8*8"
    elif n < 36:                                  # choruses: octaves
        text = f"{lo}/8 {hi} " * 4
    elif n < 39:                                  # outro
        text = f"{lo}/2 {hi}/4 {lo}/4"
    else:
        text = f"{lo}/1"
    b.notes(up(text, k))

# --- Music: pulse 2 ---------------------------------------------------------
p2 = song.track("pulse2", pluck)
for n, chord in enumerate(CHORDS):
    k = key_of(n)
    t1, t2, t3, t4 = TONES[chord]
    if n < 2 or 24 <= n < 26 or n == 39:          # rests: bass and drums alone
        p2.rest(BAR)
        continue
    if n < 4 or n >= 36:                          # intro, outro: held chord tones
        p2.use(pad)
        text = f"{t3}/2 {t2}/2"
    elif n < 12 or 26 <= n < 28:                  # verse: 3+3+2 plucks
        p2.use(pluck)
        text = f"{t3}/8. {t2}/8. {t4}/8 " * 2
    elif n < 16:                                  # pre-chorus: 8th arpeggio up
        p2.use(pluck)
        text = f"{t1}/8 {t2} {t3} {t4} " * 2
    else:                                         # choruses: 16th arpeggio
        p2.use(arp)
        text = f"{t1}/16 {t3} {t4} {t3} {t2} {t3} {t4} {t3} " * 2
    p2.notes(up(text, k))

# --- Music: drums -----------------------------------------------------------
GROOVE = "k/8 h s h k h s h"
CRASH = "c/8 h s h k h s h"
FILL = "k/8 h s h t/16 t s s t t s s"
DRIVE = "k/8 h s k k h s h"
ROLL = "s/8 s s s s/16 s s s s s s s"
HATS = "k/8 h s h/16 h k/8 h s h/16 h"
HATS_CRASH = "c/8 h s h/16 h k/8 h s h/16 h"
d = song.track("noise", drums)
for n in range(len(CHORDS)):
    if n < 2:
        text = "k/4 k k k"
    elif n == 2:
        text = GROOVE
    elif n == 3:
        text = "k/8 h s h s/16 s s s t/8 t"
    elif n < 12:
        text = FILL if n == 11 else CRASH if n in (4, 8) else GROOVE
    elif n < 16:
        text = ROLL if n == 15 else CRASH if n == 12 else DRIVE
    elif n < 24 or 28 <= n < 36:
        text = (FILL if n in (23, 35) else HATS_CRASH if n in (16, 20, 28, 32)
                else HATS)
    elif n < 26:
        text = "k/4 h/8 h s/4 h/8 h"
    elif n == 26:
        text = GROOVE
    elif n == 27:
        text = "k/8 s s s s/16 s s s s s s s"
    elif n == 36:
        text = "c/2 k/4 k"
    elif n < 39:
        text = "k/4 h s h"
    else:
        text = "c/2 r/2"
    d.notes(text)

# --- Chart -----------------------------------------------------------------
chart = song.chart
melody = song.part(lead, name="melody")
LANES = {"L": "SELECT", "T": "START", "B": "B", "A": "A"}
# How NORMAL plays each melody note, by beat: (combo, voice, transpose); the
# chords' second notes (not in the part), by beat: (combo, pitch, beats,
# voice, transpose); and the button long notes (not in the part either):
# (beat, button, pitch, beats, voice, transpose). EASY and HARD start from
# these.
NORMAL_KEYS = {}
NORMAL_CHORDS = {}
BUTTON_HOLDS = []


def play(beat, text, voice=lead, transpose=0):
    """Chart a phrase from `beat`. Tokens: `PITCH[/DUR]:LANE` (lane L T B A,
    or a combo like LEFT+B), `r[/DUR]` rests, a lane ending in `~` for a
    button long note, and `X:LANE&Y:LANE` for a two-button chord (Y has
    X's length). Each note plays its pitch on `voice`, transposed, for its
    length."""
    melody.at(beat)
    for tok in text.split():
        main, _, harm = tok.partition("&")
        head, _, lane = main.partition(":")
        if lane.endswith("~"):                    # a button long note
            start = melody.cursor
            m = re.match(r"^(\S+?)(/.*)?$", head)
            melody.notes(f"r{m[2] or ''}")
            button = LANES.get(lane[:-1], lane[:-1])
            beats = melody.cursor - start
            BUTTON_HOLDS.append((start, button, parse_pitch(m[1]), beats, voice, transpose))
            chart.hold(button, beat=start, beats=beats,
                       sound=voice(parse_pitch(m[1]) + transpose, beats=beats))
            n_beat, n_beats = start, beats
        else:
            placed = melody.notes(head)
            if not placed:
                continue
            n = placed[0]
            combo = LANES.get(lane, lane)
            NORMAL_KEYS[n.beat] = (combo, voice, transpose)
            chart_note(chart, n, combo, voice, transpose)
            n_beat, n_beats = n.beat, n.beats
        if harm:
            hp, _, hl = harm.partition(":")
            NORMAL_CHORDS[n_beat] = (LANES.get(hl, hl), parse_pitch(hp), n_beats,
                                     voice, transpose)
            chart.note(LANES.get(hl, hl), n_beat,
                       voice(parse_pitch(hp) + transpose, beats=n_beats))


def chart_note(c, n, combo, voice, transpose):
    """Chart melody note `n` on chart `c` (through from_track, so the note
    counts as played by that chart). A combo of None leaves it out: the game
    plays it as an auto note, with this voice and transpose."""
    c.from_track(melody, lambda _: combo, start=n.beat, end=n.end,
                 voice=voice, transpose=transpose)


# Intro (bars 0-3): the stutter hook, B and A taking turns on one pitch.
HOOK_1 = "r/4 B5/16:B B5:A B5/8:B r/8 E5:T G5:B A5:B"
HOOK_2 = "B5/4.:A A5/8:B G5:B F#5:T E5/4:L"
HOOK_3 = "r/4 G5/16:B G5:A G5/8:B r/8 C5:L E5:T G5:B"
HOOK_4 = "A5/4.:B B5/8:A A5:B F#5:T D5/4:L"
play(bar(0), HOOK_1)
play(bar(1), HOOK_2)
play(bar(2), HOOK_3)
play(bar(3), HOOK_4)

# Verse (bars 4-11): low call, high response.
play(bar(4), "B4/8:L E5:T r E5:T G5/4:B F#5/8:T D5:L")
play(bar(5), "E5/4.:T C5/8:L r E5:T G5:B A5:A")
play(bar(6), "F#5/8:T A5:B r F#5:T D5/4:L r/8 A4/8:L")
play(bar(7), "E5/4:T G5/8:B B5:A A5/4:B G5/8:B F#5:T")
play(bar(8), "B4/8:L E5:T r E5:T G5/4:B B5/8:A A5:B")
play(bar(9), "G5/4.:B E5/8:T r C5:L E5:T G5:B")
play(bar(10), "A5/8:B F#5:T r A5:B D6/4:A B5/8:A A5:B")
play(bar(11), "F#5/4:T D5/8:L E5:T F#5/2:B~")

# Pre-chorus (bars 12-15): climbing.
play(bar(12), "C5/8:L E5:T A5:B E5:T C6/4:A B5/8:A A5:B")
play(bar(13), "D5/8:L F#5:T B5:A F#5:T D6/4:A B5/8:A F#5:T")
play(bar(14), "C5/8:L G5:B C6:A G5:B E6/4:A D6/8:A C6:A")
play(bar(15), "D6/2:A~ F#5/8:T G5:B A5:B B5:A")

# Chorus (bars 16-23): the hook steps down; the second half under a RIGHT
# hold (brass).
CHORUS_1 = "E6/4.:A&C6:B D6/8:A C6:B G5:T E5/4:L"
CHORUS_2 = "D6/4.:A&A5:B C6/8:A B5:A A5:B F#5/4:T"
CHORUS_3 = "B5/8:A F#5:T B5:A D6:A E6/4:A D6/8:A B5:B"
CHORUS_4 = "E6/2:A~ r/8 B5:B G5:B E5:T"
CHORUS_6 = "D6/4.:A&A5:B C6/8:A B5:A A5:B D6/4:A"
CHORUS_7 = "B5/8:A A5:B B5:A D6:A F#6/4:A E6/8:A D6:B"
CHORUS_8 = "E6/4.:A&B5:B D6/8:A B5:B G5:T E5/4:L"
play(bar(16), CHORUS_1)
play(bar(17), CHORUS_2)
play(bar(18), CHORUS_3)
play(bar(19), CHORUS_4)
chart.hold("RIGHT", beat=bar(20), beats=bar(4))          # SILENT shifter: brass
play(bar(20), CHORUS_1, voice=fat)
play(bar(21), CHORUS_6, voice=fat)
play(bar(22), CHORUS_7, voice=fat)
play(bar(23), CHORUS_8, voice=fat)

# Interlude (bars 24-27): the hook an octave down, then an octave up.
chart.hold("DOWN", beat=bar(24), beats=bar(2))           # SILENT shifter: -1 octave
play(bar(24), HOOK_1, transpose=-12)
play(bar(25), HOOK_2, transpose=-12)
chart.hold("UP", beat=bar(26), beats=bar(2))             # SILENT shifter: +1 octave
play(bar(26), HOOK_3, transpose=12)
play(bar(27), "G#5/4.:B B5/8:A G#5:B E5:T B4/4:L", transpose=12)   # E major

# Last chorus (bars 28-35): a whole step up. A LEFT+B stab ends the first
# half; the second half has a RIGHT hold and C# major (B, written) in bar 34.
UP2 = 2
play(bar(28), CHORUS_1, transpose=UP2)
play(bar(29), CHORUS_2, transpose=UP2)
play(bar(30), CHORUS_3, transpose=UP2)
play(bar(31), "E6/2:A~ r/8 B5:B", transpose=UP2)
play(bar(31) + 3, "G5/8:LEFT+B", voice=stab, transpose=UP2)   # combination note
play(bar(31) + 3.5, "E5/8:T", transpose=UP2)
chart.hold("RIGHT", beat=bar(32), beats=bar(2))          # SILENT shifter: brass
play(bar(32), CHORUS_1, voice=fat, transpose=UP2)
play(bar(33), CHORUS_6, voice=fat, transpose=UP2)
play(bar(34), "B5/8:A A5:B B5:A D#6:A F#6/4:A E6/8:A D#6:B", transpose=UP2)
play(bar(35), CHORUS_8, transpose=UP2)

# Outro (bars 36-39): the hook slowed down, a SELECT long note, a last
# LEFT hold (thin) under the final long note.
play(bar(36), "B5/4.:A A5/8:B G5/4:B E5/4:T", transpose=UP2)
play(bar(37), "G5/4.:B E5/8:T C5/2:L~", transpose=UP2)
play(bar(38), "A5/4.:B F#5/8:T D5/4:L F#5/4:T", transpose=UP2)
chart.hold("LEFT", beat=bar(39), beats=bar(1))           # SILENT shifter: thin
play(bar(39), "E6/1:A~&B5:B", voice=thin, transpose=UP2)


def add_button_holds(c):
    for start, button, pitch, beats, v, tr in BUTTON_HOLDS:
        c.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))


# --- EASY chart: the beats, plain buttons -----------------------------------
# The melody notes on the beats (no 8ths or 16ths, no chords), lanes by
# pitch, and every button long note. Every note keeps the sound NORMAL gives
# it (thin, brass, stab, octave, key change) on a plain button. The D-pad
# only gets the interlude's DOWN and UP holds.
easy = song.chart_for("easy", level=2)
EASY_LANES = {"A4": "SELECT", "B4": "SELECT", "C5": "SELECT", "D5": "SELECT",
              "E5": "START", "F#5": "START", "G5": "B", "G#5": "B", "A5": "B",
              "B5": "A", "C6": "A", "D6": "A", "D#6": "A", "E6": "A", "F#6": "A"}
for n in melody.note_list:
    _, v, tr = NORMAL_KEYS[n.beat]
    kept = n.beat == int(n.beat)
    # NORMAL's voice and octave for the notes EASY leaves out too, so the
    # game's auto notes sound as they do on NORMAL
    chart_note(easy, n, EASY_LANES[n.name] if kept else None, v, tr)
add_button_holds(easy)
easy.hold("DOWN", beat=bar(24), beats=bar(2))
easy.hold("UP", beat=bar(26), beats=bar(2))

# --- HARD chart: NORMAL plus more D-pad and chords --------------------------
hard = song.chart_for("hard", level=8)
SHIFT_VOICE = {"LEFT": thin, "RIGHT": fat}
HARD_HOLDS = [(5, "LEFT"), (7, "RIGHT"), (10, "LEFT"), (13, "RIGHT"),   # (bar, dir)
              (17, "LEFT"), (29, "LEFT"), (30, "RIGHT")]
HARD_LIFTS = [bar(8), bar(12)]           # silent UP tap: the note an octave higher
HARD_COMBOS = {bar(15) + 3.5: ("RIGHT+A", stab), bar(19) + 3: ("LEFT+B", stab)}
HARD_CHORDS = {  # beat: a chord's second note NORMAL doesn't have (pitch, button)
    bar(9): ("B5", "A"), bar(12) + 2: ("A5", "B"), bar(13) + 2: ("B5", "B"),
    bar(18) + 2: ("B5", "B"), bar(22) + 2: ("D6", "B"), bar(36): ("G5", "B"),
}


def hard_keys(n):
    """(combo, voice, transpose) of melody note `n` on HARD."""
    combo, v, tr = NORMAL_KEYS[n.beat]
    for start, direction in HARD_HOLDS:
        if bar(start) <= n.beat < bar(start + 1):
            v = SHIFT_VOICE[direction]
    if n.beat in HARD_COMBOS:
        combo, v = HARD_COMBOS[n.beat]
    if n.beat in HARD_LIFTS:
        tr += 12
    return combo, v, tr


for n in melody.note_list:
    combo, v, tr = hard_keys(n)
    chart_note(hard, n, combo, v, tr)
    if n.beat in HARD_CHORDS:
        pitch, c = HARD_CHORDS[n.beat]
        hard.note(c, n.beat, v(parse_pitch(pitch) + tr, beats=n.beats))
for beat, (c, pitch, beats, v, tr) in NORMAL_CHORDS.items():
    hard.note(c, beat, v(pitch + tr, beats=beats))
add_button_holds(hard)
for h in chart.holds:                                     # NORMAL's D-pad holds
    if not h.dir & BUTTONS:
        hard.hold(h.dir, beat=h.beat, beats=h.beats, sound=h.sound)
for start, direction in HARD_HOLDS:
    hard.hold(direction, beat=bar(start), beats=BAR)       # SILENT shifters
for t in chart.notes:                                     # NORMAL's D-pad taps
    if not t.combo & BUTTONS:
        hard.tap(t.combo, beat=t.beat, sound=t.sound)
for lift in HARD_LIFTS:
    hard.tap("UP", beat=lift)                             # silent
