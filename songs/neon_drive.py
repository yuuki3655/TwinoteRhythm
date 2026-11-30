"""Neon Drive: a chiptune dance track in E minor at 156 BPM, 36 bars (~55 s).

Progression (every 4 bars): Em | C | D | Bm (B major at the climax's phrase
ends). The GB plays a wave-channel bass, pulse 2 off-beat stabs and 16th arps,
and noise drums with fills. The player plays the lead on pulse 1.

    bars  0-3   intro      sparse notes, one per lane, to find the buttons
    bars  4-11  verse      call (SELECT/START, low) and response (B/A, high);
                           a LEFT hold (thin voice) and a RIGHT hold (fat voice)
    bars 12-19  build      chords on the downbeats, a 2-bar RIGHT hold, a bar
                           where the D-pad (UP/DOWN taps) answers the buttons,
                           then a B/A 16th trill over a snare roll
    bars 20-31  climax     three phrases: hook with chords and LEFT+B /
                           RIGHT+A stabs; running 8ths under RIGHT then LEFT
                           holds; the peak under an UP hold (octave up)
    bars 32-35  outro      an UP-tap crash, the last chords

The D-pad is a shifter (game-design.md): the LEFT/RIGHT holds are SILENT and
change the lead's voice while held (songc adds the held direction to the
button combos); an UP tap plays a crash and the note under it an octave
higher; in bar 18 the UP/DOWN taps play an open hat and a tom.

Charts: NORMAL (level 6) is the above. EASY (level 3) plays 1-4 notes a bar
on the beats, lanes by pitch, no chords; every note keeps NORMAL's sound
(thin, fat, stab, octave up) on a plain button, and the D-pad only gets a
RIGHT hold (bars 16-17), bar 18's drum taps alone and the last LEFT hold.
HARD (level 8) is NORMAL plus: SELECT+START chords on the verse calls and
a shifter hold on every response, a LEFT hold and more chords in the build,
the D-pad going round in bar 18 (UP tap, LEFT+B, DOWN tap, RIGHT+A), more
holds in the climax (an UP+RIGHT diagonal in bar 29), silent UP taps that
lift the downbeats of bars 25 and 27, and chords in the outro.
"""
from songc import Noise, Pulse, Song, Wave
from songc.chart import BUTTONS
from songc.pitch import parse_pitch

song = Song(name="NeonDrive", title="NEON DRIVE", album="CITY LIGHTS", bpm=156, level=6)

# --- Voices ---------------------------------------------------------------
lead = Pulse(duty=2, env=0xF3, name="lead")              # player, pulse 1
thin = Pulse(duty=0, env=0xC2, name="thin lead")          # while LEFT is held
fat = Pulse(duty=1, env=0xF6, name="fat lead")            # while RIGHT is held
stab = Pulse(duty=1, env=0xF2, channel="pulse2", name="stab")  # LEFT+B / RIGHT+A
# A rounded saw for the bass: a ramp with a soft top.
bass = Wave(pattern=[i * 2 // 3 for i in range(24)] + [12, 9, 6, 4, 2, 1, 0, 0],
            volume=1, name="bass")
arp = Pulse(duty=1, env=0x62, name="arp")
offbeat = Pulse(duty=2, env=0x71, name="offbeat")
drums = Noise()

BAR = 4
CHORDS = ["Em", "C", "D", "Bm"]          # one bar each, every 4 bars
ROOT = {"Em": "E", "C": "C", "D": "D", "Bm": "B", "B": "B"}
TONES = {  # arp tones (pulse 2)
    "Em": ("E4", "G4", "B4", "E5"), "C": ("C4", "E4", "G4", "C5"),
    "D": ("D4", "F#4", "A4", "D5"), "Bm": ("B3", "D4", "F#4", "B4"),
    "B": ("B3", "D#4", "F#4", "B4"),
}


def chord_of(bar):
    c = CHORDS[bar % 4]
    if c == "Bm" and bar in (23, 27, 31, 34):
        return "B"
    return c


# --- Music: bass (wave) -----------------------------------------------------
b = song.track("wave", bass)
for bar in range(36):
    r = ROOT[chord_of(bar)]
    lo, hi = (f"{r}2", f"{r}3") if r != "B" else ("B2", "B3")
    if bar < 2:
        b.notes(f"{lo}/4 r/8 {lo}/8 {lo}/4 r/8 {lo}/8")
    elif 12 <= bar < 20:                         # build: straight 8ths
        b.notes(f"{lo}/8*8")
    elif bar >= 32:                              # outro: long notes
        b.notes(f"{lo}/2 {hi}/2" if bar < 35 else f"{lo}/1")
    else:
        b.notes(f"{lo}/8 {hi} {lo} {hi} {lo} {hi} {lo} {hi}")

# --- Music: pulse 2 (off-beat stabs, then 16th arps) -----------------------
p2 = song.track("pulse2", offbeat)
for bar in range(36):
    t1, t2, t3, t4 = TONES[chord_of(bar)]
    if bar < 2:
        p2.rest(BAR)
    elif bar < 12 or bar >= 32:
        p2.use(offbeat)
        if bar == 35:
            p2.rest(BAR)
        else:
            p2.notes(f"r/8 {t3} r {t2} r {t3} r {t2}")
    else:
        p2.use(arp)
        p2.notes(f"{t1}/16 {t2} {t3} {t4} " * 4)

# --- Music: drums -----------------------------------------------------------
GROOVE = "k/8 h s h k k s h"
CRASH = "c/8 h s h k k s h"
FILL = "k/8 h s h s/16 s t t t t s s"
DRIVE = "k/8 o s o k o s o"
HATS16 = "k/8 h s h/16 h k/8 k s h"
d = song.track("noise", drums)
for bar in range(36):
    if bar < 2:
        d.notes("k/4 k k k")
    elif bar == 2:
        d.notes("k/8 h k h k h k h")
    elif bar == 3:
        d.notes("k/8 h k h s/16 s s s s/8 s")
    elif bar < 12:
        d.notes(FILL if bar % 4 == 3 else CRASH if bar % 4 == 0 else GROOVE)
    elif bar < 18:
        d.notes(FILL if bar == 15 else CRASH if bar in (12, 16) else DRIVE)
    elif bar == 18:
        d.notes("k/8 h k h k h k h")
    elif bar == 19:
        d.notes("s/16*16")
    elif bar < 32:
        d.notes(FILL if bar % 4 == 3 else CRASH if bar % 4 == 0 else HATS16)
    elif bar == 32:
        d.notes("c/2 k/4 k")
    elif bar < 35:
        d.notes("k/4 h s h")
    else:
        d.notes("c/2 r/2")

# --- Chart -----------------------------------------------------------------
chart = song.chart
melody = song.part(lead, name="melody")
LANES = {"L": "SELECT", "T": "START", "B": "B", "A": "A"}
# How NORMAL plays each melody note, by beat: (combo, voice, transpose); and
# the chords' second notes (not in the part), by beat: (combo, pitch, beats).
# The EASY and HARD charts start from these.
NORMAL_KEYS = {}
NORMAL_CHORDS = {}


def play(beat, text, voice=lead, transpose=0):
    """Chart a phrase from `beat`. Tokens: `PITCH[/DUR]:LANE` (lane L T B A,
    or a combo like LEFT+B), `r[/DUR]` rests, and `X:LANE&Y:LANE` for a
    two-button chord (Y has X's length). Each note plays its pitch on
    `voice`, transposed, for its length."""
    melody.at(beat)
    for tok in text.split():
        main, _, harm = tok.partition("&")
        head, _, lane = main.partition(":")
        placed = melody.notes(head)
        if not placed:
            continue
        n = placed[0]
        combo = LANES.get(lane, lane)
        NORMAL_KEYS[n.beat] = (combo, voice, transpose)
        chart_note(chart, n, combo, voice, transpose)
        if harm:
            hp, _, hl = harm.partition(":")
            NORMAL_CHORDS[n.beat] = (LANES.get(hl, hl), parse_pitch(hp), n.beats)
            chart.note(LANES.get(hl, hl), n.beat,
                       voice(parse_pitch(hp) + transpose, beats=n.beats))


def chart_note(c, n, combo, voice, transpose):
    """Chart melody note `n` on chart `c` (through from_track, so the note
    counts as played by that chart). A combo of None leaves it out: the game
    plays it as an auto note, with this voice and transpose."""
    c.from_track(melody, lambda _: combo, start=n.beat, end=n.end,
                 voice=voice, transpose=transpose)


def bar(n):
    return n * BAR


# Intro (bars 0-3): one lane at a time.
play(bar(0), "r/2 B4/4:L E5/4:T")
play(bar(1), "G5/4.:B E5/8:T r/4 C5/4:L")
play(bar(2), "F#5/4.:B A5/8:A r/4 D5/4:T")
play(bar(3), "B5/4:A A5/4:B F#5/4:T D5/8:L F#5/8:B")

# Verse (bars 4-11): low call, high response.
CALL_EM = "E5/4.:T B4/8:L E5/8:T r/8 G5/4:B"
RESP_C = "G5/8:B C6:A B5/4:B G5/8:T A5:B G5/4:T"
CALL_D = "D5/4.:T A4/8:L D5/8:T r/8 F#5/4:B"
play(bar(4), CALL_EM)
play(bar(5), RESP_C)
play(bar(6), CALL_D)
play(bar(7), "B5/8:A A5:B F#5/4:T D5/8:L F#5:T B4/4:L")
play(bar(8), CALL_EM)
chart.hold("LEFT", beat=bar(9), beats=4)                 # SILENT shifter: thin voice
play(bar(9), RESP_C, voice=thin)
play(bar(10), CALL_D)
chart.hold("RIGHT", beat=bar(11), beats=4)               # SILENT shifter: fat voice
play(bar(11), "B5/8:A A5:B F#5/4:T B5/8:A A5:B E6/4:A", voice=fat)

# Build (bars 12-19).
play(bar(12), "B5/4:A&G5:B E5/8:T G5:B E5:T G5:B B5/4:A")
play(bar(13), "E5/4:T&C5:L G5/8:B C6:A G5:B E6:A C6/4:B")
play(bar(14), "A5/4:A&F#5:B D5/8:T F#5:B D5:T F#5:B A5/4:A")
play(bar(15), "D5/4:T&B4:L F#5/8:B B5:A F#5:B D6:A B5/4:B")
chart.hold("RIGHT", beat=bar(16), beats=8)               # 2 bars of the fat voice
play(bar(16), "E5/8:T G5:B B5:A G5:B E5:T G5:B B5:A G5:B", voice=fat)
play(bar(17), "C6/8:A G5:B E5:T G5:B C6:A G5:B E6/4:A", voice=fat)
# bar 18: the D-pad on the beat, the buttons on the off-beat
for i in range(4):
    if i % 2 == 0:
        chart.tap("UP", beat=bar(18) + i, sound=drums("open", beats=0.5))
    else:
        chart.tap("DOWN", beat=bar(18) + i, sound=drums("tom", beats=0.5))
play(bar(18), "r/8 F#5/8:B r/8 A5/8:A r/8 F#5/8:B r/8 D6/8:A")
play(bar(19), "B4/8:L D5:T F#5:B B5:A F#5/16:B B5:A F#5:B B5:A F#5:B B5:A r/8")

# Climax, phrase 1 (bars 20-23): the hook, chords, stabs.
chart.tap("UP", beat=bar(20), sound=drums("crash", beats=2))
play(bar(20), "B5/4:A", transpose=12)                    # UP+A: an octave up
play(bar(20) + 1, "G5/8:B E5:T G5/4:B&B5:A B5/8:A G5:B")
play(bar(21), "C6/4:A&G5:B G5/8:B E5:T")
play(bar(21) + 2, "G5/4:LEFT+B", voice=stab)             # combination note
play(bar(21) + 3, "E5/8:T C5:L")
play(bar(22), "A5/4:A&F#5:B F#5/8:B D5:T F#5/4:B D6/8:A A5:B")
play(bar(23), "B5/8:A F#5:B D#5:T F#5:B B5/4:A")
play(bar(23) + 3, "D#6/4:RIGHT+A", voice=stab)           # combination note

# Climax, phrase 2 (bars 24-27): running 8ths, RIGHT then LEFT.
chart.hold("RIGHT", beat=bar(24), beats=8)
play(bar(24), "E5/8:T&B4:L G5:B B5:A G5:B E6:A B5:B G5:T E5:L", voice=fat)
play(bar(25), "C6/8:A G5:B E5:T G5:B C6:A G5:B E5:T C5:L", voice=fat)
chart.hold("LEFT", beat=bar(26), beats=8)
play(bar(26), "D6/8:A&A5:B F#5:T A5:B D6:A A5:B F#5:T D5:L A5:B", voice=thin)
play(bar(27), "B5/8:A F#5:B D#5:T F#5:B B5/4:A&F#5:B D#6/8:A B5:B", voice=thin)

# Climax, phrase 3 (bars 28-31): the peak under an UP hold (octave up).
chart.hold("UP", beat=bar(28), beats=8, sound=drums("open", beats=1))
play(bar(28), "E5/8:T G5:B B5/16:A G5:B B5:A G5:B E6/4:A&B5:B B5/8:A G5:B",
     transpose=12)
play(bar(29), "C6/8:A G5:B E5:T G5:B C6/16:A G5:B C6:A G5:B E6/4:A", transpose=12)
play(bar(30), "A5/8:A&F#5:B D5:T F#5:B A5:A F#5/16:B A5:A F#5:B D6:A A5/4:B")
play(bar(31), "B5/8:A F#5:B D#5:T F#5:B B5:A F#5:B")
play(bar(31) + 3, "D#6/4:RIGHT+A", voice=stab)

# Outro (bars 32-35).
chart.tap("UP", beat=bar(32), sound=drums("crash", beats=2))
play(bar(32), "B5/2:A&G5:B", transpose=12)
play(bar(33), "E5/4:T G5:B C6/2:A")
chart.hold("LEFT", beat=bar(34), beats=4)                # a last SILENT shifter
play(bar(34), "D#5/4:T F#5:B B5/2:A", voice=thin)
play(bar(35), "E6/1:A&B5:B")

# --- EASY chart: the strong beats, plain buttons ----------------------------
# 1-4 notes a bar, on the beats (no 8ths or 16ths, no chords), lanes by pitch.
# Every note keeps the sound NORMAL gives it (thin, fat, stab, octave up) on a
# plain button. The D-pad only gets the RIGHT hold of bars 16-17 (fat voice),
# the UP/DOWN drum taps of bar 18 (alone) and the LEFT hold of bar 34.
easy = song.chart_for("easy", level=3)
EASY_LANES = {"A4": "SELECT", "B4": "SELECT", "C5": "SELECT", "D5": "SELECT", "D#5": "SELECT",
              "E5": "START", "F#5": "START", "G5": "B", "A5": "B",
              "B5": "A", "C6": "A", "D6": "A", "D#6": "A", "E6": "A"}
EASY_BEATS = {  # bar: the beats of the bar whose notes EASY plays
    0: (2, 3), 1: (0, 3), 2: (0, 3), 3: (0, 1, 2, 3),
    4: (0, 2, 3), 5: (0, 1, 3), 6: (0, 2, 3), 7: (0, 1, 3),
    8: (0, 2, 3), 9: (0, 1, 3), 10: (0, 2, 3), 11: (0, 1, 3),
    12: (0, 2, 3), 13: (0, 2, 3), 14: (0, 2, 3), 15: (0, 2, 3),
    16: (0, 1, 3), 17: (0, 1, 3), 18: (), 19: (0, 2),
    20: (0, 2, 3), 21: (0, 2, 3), 22: (0, 2, 3), 23: (0, 1, 3),
    24: (0, 2, 3), 25: (0, 2, 3), 26: (0, 2, 3), 27: (0, 2, 3),
    28: (0, 2, 3), 29: (0, 1, 3), 30: (0, 1, 3), 31: (0, 2, 3),
    32: (0,), 33: (0, 1, 2), 34: (0, 1, 2), 35: (0,),
}
for n in melody.note_list:
    kept = n.beat - bar(n.beat // BAR) in EASY_BEATS[n.beat // BAR]
    _, v, tr = NORMAL_KEYS[n.beat]
    # NORMAL's voice and octave for the notes EASY leaves out too, so the
    # game's auto notes sound as they do on NORMAL
    chart_note(easy, n, EASY_LANES[n.name] if kept else None, v, tr)
easy.hold("RIGHT", beat=bar(16), beats=8)                 # SILENT shifter: fat voice
for i in range(4):                                        # bar 18: the D-pad alone
    easy.tap("UP" if i % 2 == 0 else "DOWN", beat=bar(18) + i,
             sound=drums("open" if i % 2 == 0 else "tom", beats=0.5))
easy.hold("LEFT", beat=bar(34), beats=4)                  # SILENT shifter: thin voice

# --- HARD chart: NORMAL plus more D-pad and chords --------------------------
# NORMAL's notes, holds and taps, and: in the verse the calls start with a
# SELECT+START chord and every response is shaped (LEFT thin, RIGHT fat);
# a LEFT hold over bars 14-15 and build chords on beat 3 too; in bar 18 the
# D-pad goes round (UP tap, LEFT+B thin, DOWN tap, RIGHT+A fat); RIGHT and
# LEFT holds in the climax (an UP+RIGHT diagonal in bar 29); silent UP taps
# lift the downbeats of bars 25 and 27 an octave; chords in the outro.
hard = song.chart_for("hard", level=8)
SHIFT_VOICE = {"LEFT": thin, "RIGHT": fat}
HARD_HOLDS = [(5, 1, "LEFT"), (7, 1, "RIGHT"), (14, 2, "LEFT"),   # (bar, bars, dir)
              (22, 1, "RIGHT"), (29, 1, "RIGHT"), (30, 1, "LEFT")]
HARD_LIFTS = [bar(25), bar(27)]          # silent UP tap: the note an octave higher
HARD_COMBOS = {bar(18) + 0.5: ("LEFT+B", thin), bar(18) + 1.5: ("RIGHT+A", fat),
               bar(18) + 2.5: ("LEFT+B", thin), bar(18) + 3.5: ("RIGHT+A", fat)}
HARD_CHORDS = {  # beat: a chord's second note that NORMAL doesn't have (pitch, button)
    bar(4): ("B4", "SELECT"), bar(6): ("A4", "SELECT"),
    bar(8): ("B4", "SELECT"), bar(10): ("A4", "SELECT"),
    bar(12) + 2: ("B4", "SELECT"), bar(14) + 2: ("A4", "SELECT"),
    bar(33) + 2: ("G5", "B"), bar(34) + 2: ("F#5", "B"),
}


def hard_keys(n):
    """(combo, voice, transpose) of melody note `n` on HARD."""
    combo, v, tr = NORMAL_KEYS[n.beat]
    for start, bars, direction in HARD_HOLDS:
        if bar(start) <= n.beat < bar(start + bars):
            v = SHIFT_VOICE[direction]
    if n.beat in HARD_COMBOS:
        combo, v = HARD_COMBOS[n.beat]
    if n.beat in HARD_LIFTS:
        tr += 12
    return combo, v, tr


for n in melody.note_list:
    combo, v, tr = hard_keys(n)
    chart_note(hard, n, combo, v, tr)
    if n.beat in NORMAL_CHORDS:
        c, pitch, beats = NORMAL_CHORDS[n.beat]
        hard.note(c, n.beat, v(pitch + tr, beats=beats))
    if n.beat in HARD_CHORDS:
        pitch, c = HARD_CHORDS[n.beat]
        hard.note(c, n.beat, v(parse_pitch(pitch) + tr, beats=n.beats))
for h in chart.holds:                                     # NORMAL's holds
    hard.hold(h.dir, beat=h.beat, beats=h.beats, sound=h.sound)
for start, bars, direction in HARD_HOLDS:
    hard.hold(direction, beat=bar(start), beats=bar(bars))   # SILENT shifters
for t in chart.notes:                                     # NORMAL's D-pad taps
    if not t.combo & BUTTONS:
        hard.tap(t.combo, beat=t.beat, sound=t.sound)
for b in HARD_LIFTS:
    hard.tap("UP", beat=b)                                # silent
