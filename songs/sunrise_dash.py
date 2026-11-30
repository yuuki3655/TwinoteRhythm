"""Sunrise Dash: an upbeat 80s synth-rock sprint from sunrise to festival
night, 168 BPM, 48 bars (~69 s). A major, with a whole-step key change
(B major) for the last chorus.

Progressions:
    intro       A E D E              the hook: anticipations on the "and"
                                     of 4, a B/A stutter in bar 3
    verse       A E F#m D | A E D E  low call and high response, a B5
                                     long note to end
    pre-chorus  Bm C#m D E           the same climbing 8ths a step higher
                                     each bar, an E6 long note to land
    chorus      D E A F#m | Bm E A A IV V I vi | ii V I: chords on the
                                     downbeats, an A6 long note at the top
    interlude   F#m D E E            a new line under a DOWN hold (an
                                     octave lower), then an UP hold (higher)
    verse 2     A E D E              the call under a LEFT hold (thin)
    pre-chorus  Bm C#m D F#          F# major in bar 35 turns to the new key
    last chorus E F# B G#m | C#m F# B B   the chorus a whole step up
    outro       E F# B B             the hook slowed down, the last long
                                     note under an UP hold

The GB plays a wave-channel synth bass (an octave 8th sequence in the
intro, a bouncing 16th pattern in the verse, straight 8ths in the
pre-chorus, disco octaves in the chorus, a 16th sequence in the
interlude), pulse 2 (off-beat chord stabs, 8th arpeggios, 16th arpeggios, 3+3+2 plucks in the interlude) and noise
drums (open hats on the off-beats in the choruses). The player plays the
lead on pulse 1.

The D-pad is a shifter (game-design.md): LEFT holds play a thin voice,
RIGHT holds a brass voice, DOWN/UP holds the melody an octave lower/higher.
LEFT+B (and RIGHT+B on HARD) is a stab on pulse 2.

Charts: NORMAL (level 6) is the above. EASY (level 3) plays the notes on
the beats, lanes by pitch, no chords; every note keeps NORMAL's sound on a
plain button, and the D-pad only gets the interlude's DOWN and UP holds
and the last UP hold. HARD (level 9) is NORMAL plus more shifter holds
(LEFT/RIGHT in the verse, pre-choruses and choruses, RIGHT under the
interlude's DOWN and UP holds for diagonals), B+A chords on the pre-chorus
climbs and choruses, silent UP taps that lift three low downbeats an
octave, and two more stabs.
"""
import re

from songc import Noise, Pulse, Song, Wave
from songc.chart import BUTTONS
from songc.pitch import parse_pitch, show_name

song = Song(name="SunriseDash", title="SUNRISE DASH", album="CITY LIGHTS", bpm=168, level=6)

# --- Voices ---------------------------------------------------------------
lead = Pulse(duty=2, env=0xF4, name="lead")               # player, pulse 1
thin = Pulse(duty=0, env=0xC3, name="thin lead")           # while LEFT is held
fat = Pulse(duty=1, env=0xF7, name="brass lead")           # while RIGHT is held
stab = Pulse(duty=1, env=0xF2, channel="pulse2", name="stab")   # LEFT+B / RIGHT+A
# A brassy synth bass: a fast rise and a long fall, like a soft saw. It
# starts with a run of 0s, so the channel makes no click when it starts.
bass = Wave(pattern=[0, 0, 0, 0, 2, 5, 8, 11, 13, 14, 15, 15, 14, 13, 12, 11,
                     10, 9, 8, 7, 6, 6, 5, 5, 4, 4, 3, 3, 2, 1, 1, 0],
            volume=1, name="synth bass")
offbeat = Pulse(duty=2, env=0x71, name="off-beat stab")
pluck = Pulse(duty=2, env=0x61, name="pluck")
arp = Pulse(duty=1, env=0x52, name="arp")
pad = Pulse(duty=2, env=0x55, name="pad")
drums = Noise()

BAR = 4
#        intro                 verse
CHORDS = ["A", "E", "D", "E", "A", "E", "F#m", "D", "A", "E", "D", "E",
          # pre-chorus             chorus
          "Bm", "C#m", "D", "E", "D", "E", "A", "F#m", "Bm", "E", "A", "A",
          # interlude              verse 2
          "F#m", "D", "E", "E", "A", "E", "D", "E",
          # pre-chorus 2 (F#: the turn to the new key)
          "Bm", "C#m", "D", "F#",
          # last chorus (a whole step up)
          "D", "E", "A", "F#m", "Bm", "E", "A", "A",
          # outro (a whole step up)
          "D", "E", "A", "A"]
KEY_CHANGE = 36                          # from this bar on: 2 semitones up
TONES = {  # chord tones, low to high (written key)
    "A": ("A3", "C#4", "E4", "A4"), "E": ("B3", "E4", "G#4", "B4"),
    "D": ("D4", "F#4", "A4", "D5"), "F#m": ("F#3", "A3", "C#4", "F#4"),
    "Bm": ("B3", "D4", "F#4", "B4"), "C#m": ("C#4", "E4", "G#4", "C#5"),
    "F#": ("F#3", "A#3", "C#4", "F#4"),
}
ROOT = {"A": "A2", "E": "E2", "D": "D2", "F#m": "F#2", "Bm": "B2",
        "C#m": "C#3", "F#": "F#2"}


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


def section(n):
    if n < 4:
        return "intro"
    if n < 12 or 28 <= n < 32:
        return "verse"
    if n < 16 or 32 <= n < 36:
        return "pre"
    if n < 24 or 36 <= n < 44:
        return "chorus"
    if n < 28:
        return "interlude"
    return "outro"


# --- Music: synth bass (wave) -----------------------------------------------
b = song.track("wave", bass)
for n, chord in enumerate(CHORDS):
    k = key_of(n)
    lo = ROOT[chord]
    hi = show_name(parse_pitch(lo) + 12)
    fifth = show_name(parse_pitch(lo) + 7)
    sec = section(n)
    if sec == "intro":                            # octave 8th sequence
        text = f"{lo}/8 {lo} {hi} {lo} {lo} {hi} {lo} {hi}"
    elif sec == "verse":                          # bounce with 16ths
        text = f"{lo}/8 {lo}/16 {lo} {hi}/8 {lo} {fifth} {lo} {hi} {lo}"
    elif sec == "pre":                            # straight 8ths
        text = f"{lo}/8*6 {hi}/8 {fifth}" if n in (15, 35) else f"{lo}/8*8"
    elif sec == "chorus":                         # disco octaves
        text = f"{lo}/8 {hi} " * 4
    elif sec == "interlude":                      # 16th sequence
        text = f"{lo}/16 {lo} {hi} {lo} " * 4
    elif n < 46:                                  # outro
        text = f"{lo}/4 {hi}/8 {lo} {lo}/4 {hi}/8 {lo}"
    elif n == 46:
        text = f"{lo}/2 {hi}/4 {fifth}/4"
    else:
        text = f"{lo}/1"
    b.notes(up(text, k))

# --- Music: pulse 2 ---------------------------------------------------------
p2 = song.track("pulse2", offbeat)
for n, chord in enumerate(CHORDS):
    k = key_of(n)
    t1, t2, t3, t4 = TONES[chord]
    sec = section(n)
    if n < 2 or n == 47:                          # bass and drums alone
        p2.rest(BAR)
        continue
    if sec == "intro" or n >= 44:                 # intro, outro: held tones
        p2.use(pad)
        text = f"{t3}/2 {t2}/2"
    elif sec == "verse":                          # off-beat chord stabs
        p2.use(offbeat)
        text = f"r/8 {t3} r {t2} r {t4} r {t3}"
    elif sec == "pre":                            # 8th arpeggio
        p2.use(pluck)
        text = f"{t1}/8 {t2} {t3} {t4} {t1} {t2} {t3} {t4}"
    elif sec == "chorus":                         # 16th arpeggio
        p2.use(arp)
        text = f"{t1}/16 {t2} {t3} {t4} {t3} {t4} {t3} {t2} " * 2
    else:                                         # interlude: 3+3+2 plucks
        p2.use(pluck)
        text = f"{t3}/8. {t2}/8. {t4}/8 " * 2
    p2.notes(up(text, k))

# --- Music: drums -----------------------------------------------------------
GROOVE = "k/8 h s h k h s h"
CRASH = "c/8 h s h k h s h"
FILL = "k/8 h s h s/16 s t t t t s s"
DRIVE = "k/8 k s k k k s k"
ROLL = "s/8 s s s s/16 s s s s s s s"
DISCO = "k/8 o s o k o s o"
DISCO_CRASH = "c/8 o s o k o s o"
STEPS = "k/8 h s h/16 h k/8 h s h/16 h"
d = song.track("noise", drums)
for n in range(len(CHORDS)):
    sec = section(n)
    if n < 2:
        text = "k/4 k k k"
    elif n == 2:
        text = "k/8 h k h k h k h"
    elif n == 3:
        text = "k/8 h k h s/16 s s s t/8 t"
    elif sec == "verse":
        text = (FILL if n in (11, 31) else CRASH if n in (4, 8, 28)
                else GROOVE)
    elif sec == "pre":
        text = ROLL if n in (15, 35) else CRASH if n in (12, 32) else DRIVE
    elif sec == "chorus":
        text = (FILL if n in (23, 43) else DISCO_CRASH if n in (16, 20, 36, 40)
                else DISCO)
    elif sec == "interlude":
        text = ("c/4 h/8 h s/4 h/8 h" if n == 24 else "k/4 h/8 h s/4 h/8 h"
                if n == 25 else STEPS if n == 26 else "k/8 s s s s/16 s s s s s s s")
    elif n == 44:
        text = "c/8 h s h k h s h"
    elif n < 47:
        text = GROOVE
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


# Intro (bars 0-3): the hook. Each phrase pushes the next chord in early
# (the "and" of 4), and bar 3 stutters on E6 with B and A taking turns.
HOOK_1 = "E5/8:L A5:B C#6/4:A B5/8:B A5/4:B E6/8:A"
HOOK_2 = "r/4 G#5/8:T B5:B E6/4:A F#6/8:A E6:B"
HOOK_3 = "F#6/8:A E6:B D6/4:B A5/8:T F#5/4:L A5/8:T"
HOOK_4 = "B5/8:B G#5:T B5:B E6/4:A E6/16:B E6:A r/8 E5:T"
play(bar(0), HOOK_1)
play(bar(1), HOOK_2)
play(bar(2), HOOK_3)
play(bar(3), HOOK_4)

# Verse (bars 4-11): low call, high response.
VERSE_1 = "A4/8:L C#5:T E5:B r A4:L C#5:T E5/4:B"
VERSE_2 = "r/8 B4:L E5:T G#5/4:B F#5/8:B E5:T B4:L"
play(bar(4), VERSE_1)
play(bar(5), VERSE_2)
play(bar(6), "C#6/8:A A5:B r F#5:T A5/4:B C#6/8:A E6:A")
play(bar(7), "D6/4.:A C#6/8:A A5:B F#5:T A5/4:B")
play(bar(8), VERSE_1)
play(bar(9), "r/8 B4:L E5:T G#5/4:B B5/8:A G#5:B E5:B")
VERSE_11 = "F#5/8:T A5:B D6/4:A C#6/8:A B5:B A5/4:B"
VERSE_12 = "G#5/4:B E5/8:T F#5:B B5/2:A~"
play(bar(10), VERSE_11)
play(bar(11), VERSE_12)

# Pre-chorus (bars 12-15): the same climb a step higher each bar.
PRE_1 = "B4/8:L D5:T F#5:B B5:A r F#5:B D5:T F#5:B"
PRE_2 = "C#5/8:L E5:T G#5:B C#6:A r G#5:B E5:T G#5:B"
PRE_3 = "D5/8:L F#5:T A5:B D6/4:A C#6/8:A D6:A E6:A"
play(bar(12), PRE_1)
play(bar(13), PRE_2)
play(bar(14), PRE_3)
play(bar(15), "E6/2:A~ G#5/8:T B5:B r D6:B")

# Chorus (bars 16-23): IV V I vi | ii V I. The second half under a RIGHT
# hold (brass).
CHORUS_1 = "F#6/8:A&D6:B F#6:A E6:B D6/4:T E6/8:B F#6/4:A"
CHORUS_2 = "G#6/4.:A&E6:B F#6/8:A E6:B B5:L r E6:B"
CHORUS_3 = "r/8 C#6:T E6:B A6/4:A G#6/8:A E6:B C#6:T"
CHORUS_4 = "A5/4:L C#6/8:T F#6/4:A E6/8:B C#6/4:T"
CHORUS_5 = "B5/8:L D6:T F#6/4:A&D6:B E6/8:B D6/4:T B5/8:L"
CHORUS_6 = "G#6/4.:A&E6:B F#6/8:A E6/4:B D6/8:T E6:B"
CHORUS_7 = "A6/2:A~&E6:B r/8 E6:B C#6:T E6:B"
CHORUS_8 = "A6/4:A E6/8:B C#6:T A5/4:L r/4"
play(bar(16), CHORUS_1)
play(bar(17), CHORUS_2)
play(bar(18), CHORUS_3)
play(bar(19), CHORUS_4)
chart.hold("RIGHT", beat=bar(20), beats=bar(4))          # SILENT shifter: brass
play(bar(20), CHORUS_5, voice=fat)
play(bar(21), CHORUS_6, voice=fat)
play(bar(22), CHORUS_7, voice=fat)
play(bar(23), CHORUS_8, voice=fat)

# Interlude (bars 24-27): a new line an octave down, then an octave up.
chart.hold("DOWN", beat=bar(24), beats=bar(2))           # SILENT shifter: -1 octave
play(bar(24), "C#6/8:A A5:B F#5:T A5:B C#6/4:A B5/8:B A5:B", transpose=-12)
play(bar(25), "F#5/4:T A5/8:B D6/4:A C#6/8:A A5/4:B", transpose=-12)
chart.hold("UP", beat=bar(26), beats=bar(2))             # SILENT shifter: +1 octave
play(bar(26), "B4/8:L E5:T G#5:B B5:A r G#5:B E5:T G#5:B", transpose=12)
play(bar(27), "B5/4.:A G#5/8:B E5:T F#5:B G#5/4:B", transpose=12)

# Verse 2 (bars 28-31): the call under a LEFT hold (thin), then the end of
# the first verse.
chart.hold("LEFT", beat=bar(28), beats=bar(2))           # SILENT shifter: thin
play(bar(28), VERSE_1, voice=thin)
play(bar(29), VERSE_2, voice=thin)
play(bar(30), VERSE_11)
play(bar(31), VERSE_12)

# Pre-chorus 2 (bars 32-35): bar 35 is F# major, the new key's V.
play(bar(32), PRE_1)
play(bar(33), PRE_2)
play(bar(34), PRE_3)
play(bar(35), "F#6/2:A~ r/8 C#6:B A#5:T C#6:B")

# Last chorus (bars 36-43): a whole step up. A LEFT+B stab in bar 39; the
# second half under a RIGHT hold.
UP2 = 2
play(bar(36), CHORUS_1, transpose=UP2)
play(bar(37), CHORUS_2, transpose=UP2)
play(bar(38), CHORUS_3, transpose=UP2)
play(bar(39), "A5/4:L C#6/8:T F#6/4:A", transpose=UP2)
play(bar(39) + 2.5, "E6/8:LEFT+B", voice=stab, transpose=UP2)   # combination note
play(bar(39) + 3, "C#6/4:T", transpose=UP2)
chart.hold("RIGHT", beat=bar(40), beats=bar(4))          # SILENT shifter: brass
play(bar(40), CHORUS_5, voice=fat, transpose=UP2)
play(bar(41), CHORUS_6, voice=fat, transpose=UP2)
play(bar(42), CHORUS_7, voice=fat, transpose=UP2)
play(bar(43), CHORUS_8, voice=fat, transpose=UP2)

# Outro (bars 44-47): the hook slowed down, a SELECT long note, and the
# last long note under an UP hold (an octave higher).
play(bar(44), "F#6/4.:A E6/8:B D6/4:T A5/4:L", transpose=UP2)
play(bar(45), "B5/4.:B G#5/8:T E5/2:L~", transpose=UP2)
play(bar(46), "C#6/4.:A B5/8:B A5/4:T E5/4:L", transpose=UP2)
chart.hold("UP", beat=bar(47), beats=bar(1))             # SILENT shifter: +1 octave
play(bar(47), "A5/1:A~&E5:B", transpose=UP2 + 12)


def add_button_holds(c):
    for start, button, pitch, beats, v, tr in BUTTON_HOLDS:
        c.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))


# --- EASY chart: the beats, plain buttons -----------------------------------
# The melody notes on the beats (no 8ths or 16ths, no chords), lanes by
# pitch, and every button long note. Every note keeps the sound NORMAL gives
# it (thin, brass, stab, octave, key change) on a plain button. The D-pad
# only gets the interlude's DOWN and UP holds and the last UP hold.
easy = song.chart_for("easy", level=3)


def easy_lane(name):
    p = parse_pitch(name)
    if p <= parse_pitch("D5"):
        return "SELECT"
    if p <= parse_pitch("F#5"):
        return "START"
    if p <= parse_pitch("B5"):
        return "B"
    return "A"


for n in melody.note_list:
    _, v, tr = NORMAL_KEYS[n.beat]
    kept = n.beat == int(n.beat)
    # NORMAL's voice and octave for the notes EASY leaves out too, so the
    # game's auto notes sound as they do on NORMAL
    chart_note(easy, n, easy_lane(n.name) if kept else None, v, tr)
add_button_holds(easy)
easy.hold("DOWN", beat=bar(24), beats=bar(2))
easy.hold("UP", beat=bar(26), beats=bar(2))
easy.hold("UP", beat=bar(47), beats=bar(1))

# --- HARD chart: NORMAL plus more D-pad and chords --------------------------
hard = song.chart_for("hard", level=9)
SHIFT_VOICE = {"LEFT": thin, "RIGHT": fat}
HARD_HOLDS = [(5, "RIGHT"), (7, "LEFT"), (9, "RIGHT"), (13, "LEFT"),   # (bar, dir)
              (17, "LEFT"), (25, "RIGHT"), (27, "RIGHT"),
              (33, "LEFT"), (37, "LEFT"), (38, "RIGHT")]
HARD_LIFTS = [bar(4), bar(8), bar(12)]   # silent UP tap: the note an octave higher
HARD_COMBOS = {bar(15) + 3.5: ("RIGHT+B", stab), bar(19) + 2.5: ("LEFT+B", stab)}
HARD_CHORDS = {  # beat: a chord's second note NORMAL doesn't have (pitch, button)
    bar(12) + 1.5: ("F#5", "B"), bar(13) + 1.5: ("G#5", "B"),
    bar(14) + 1.5: ("A5", "B"), bar(18) + 1.5: ("E6", "B"),
    bar(19) + 1.5: ("C#6", "B"), bar(23): ("E6", "B"),
    bar(32) + 1.5: ("F#5", "B"), bar(33) + 1.5: ("G#5", "B"),
    bar(34) + 1.5: ("A5", "B"), bar(38) + 1.5: ("E6", "B"), bar(43): ("E6", "B"),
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
