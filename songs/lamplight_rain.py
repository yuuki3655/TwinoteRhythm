"""Lamplight Rain: an 80s synth ballad for the city after midnight, 4/4 at
86 BPM, 28 bars (~78 s). Eb major, half-time drums, and a half-step key
change (E major) for the last chorus.

Progressions (one or two chords a bar):
    intro       Abmaj7 | Bbsus Bb               the electric piano alone, a
                                                two-note pickup
    verse       Ebmaj7 | Gm7 | Abmaj7 | Fm7 Bb  long notes on the 9th and the
                Cm7 | Gm7 | Abmaj7 | Bbsus Bb   maj7, the second half climbing
    pre-chorus  Fm7 Gm7 | Abmaj7 Bb             rising to a D long note
    chorus      Abmaj7 Bb | Gm7 Cm7 |           IV V iii vi | ii V I: the tune
                Fm7 Bb | Ebmaj7                 steps down from the top Eb
    interlude   Abmaj7 | Bsus B                 the tune low under a DOWN hold;
                                                Cb = B is the V of E major
    last chorus Abmaj7 Bb | Gm7 Cm7 |           the chorus a half step up
                Fm7 Bb | Ebmaj7 Eb7 |           (written in Eb); the second
                Abmaj7 Bb | Gm7 Cm7 |           half climbs to a G under a
                Fm7 Bb | Ebmaj7                 RIGHT hold, a chord to end it
    outro       Abmaj7 | Ebadd9                 a falling line under a LEFT
                                                hold (a bell), ending on the 3rd

The GB plays a soft wave-channel synth bass (dotted roots, octave pops in
the choruses), an electric-piano arpeggio on pulse 2 (8ths in the verse,
16ths in the choruses, all maj7/m7/add9 chord tones) and gentle half-time
noise drums (the snare on beat 3). The player plays the lead on pulse 1, a
sustained square.

The D-pad is a shifter (game-design.md): DOWN/UP holds play the lead an
octave lower/higher, LEFT holds a decaying bell, RIGHT holds a bright brass.
A chord's second note is a short chime on pulse 2, so both notes sound.
Free presses fit the harmony: at every chord the four buttons are set to its
chord tones (SELECT lowest ... A highest).

Charts: NORMAL (level 3) is the above: 8th notes at most, long notes on the
phrase ends, one chord on the last chorus's last note. EASY (level 1) plays
the notes on the beats, lanes by pitch, no chords; every note keeps NORMAL's
sound on a plain button, and the D-pad only gets the interlude's DOWN hold.
HARD (level 5) is NORMAL plus more shifter holds: LEFT in the verse and
the last chorus, RIGHT in the verse, pre-chorus and chorus, and an UP hold
inside a LEFT one (UP+LEFT, the bell an octave higher, in bar 3); silent UP
taps that lift four notes an octave; and chime chords on eight long notes.
"""
import re

from songc import Noise, Pulse, Song, Wave
from songc.chart import BUTTONS
from songc.pitch import parse_pitch, show_name

song = Song(name="LamplightRain", title="LAMPLIGHT RAIN", album="CITY LIGHTS", bpm=86, level=3)

# --- Voices ---------------------------------------------------------------
lead = Pulse(duty=2, env=0xA0, name="soft lead")          # player, pulse 1
bell = Pulse(duty=2, env=0xC5, name="bell")                 # while LEFT is held
brass = Pulse(duty=1, env=0xD0, name="brass lead")          # while RIGHT is held
chime = Pulse(duty=2, env=0x93, channel="pulse2", name="chime")   # chord notes
# A soft, round synth bass. It starts at 0 (the channel starts playing at
# its second sample), so it makes no click when it starts.
bass = Wave(pattern=[0, 0, 1, 3, 5, 7, 9, 11, 13, 14, 15, 15, 15, 14, 13, 12,
                     11, 10, 9, 9, 8, 8, 7, 7, 6, 5, 4, 3, 3, 2, 1, 0],
            volume=1, name="synth bass")
epiano = Pulse(duty=2, env=0x74, name="electric piano")
arp = Pulse(duty=2, env=0x63, name="arp")
drums = Noise(kick=(0x71, 0xC1), snare=(0x32, 0xB3), hat=(0x00, 0x51),
              open=(0x10, 0x83), crash=(0x13, 0xC6), tom=(0x5C, 0xC2))

BAR = 4
BARS = 28
CHORDS = [  # one or two chords a bar (two: two beats each), written in Eb
    ["Abmaj7"], ["Bbsus", "Bb"],                                    # intro
    ["Ebmaj7"], ["Gm7"], ["Abmaj7"], ["Fm7", "Bb"],                 # verse
    ["Cm7"], ["Gm7"], ["Abmaj7"], ["Bbsus", "Bb"],
    ["Fm7", "Gm7"], ["Abmaj7", "Bb"],                               # pre-chorus
    ["Abmaj7", "Bb"], ["Gm7", "Cm7"], ["Fm7", "Bb"], ["Ebmaj7"],    # chorus
    ["Abmaj7"], ["Bsus", "B"],                                      # interlude
    ["Abmaj7", "Bb"], ["Gm7", "Cm7"], ["Fm7", "Bb"], ["Ebmaj7", "Eb7"],  # last
    ["Abmaj7", "Bb"], ["Gm7", "Cm7"], ["Fm7", "Bb"], ["Ebmaj7"],    # chorus
    ["Abmaj7"], ["Ebadd9"],                                         # outro
]
assert len(CHORDS) == BARS
KEY_CHANGE = 18                          # from this bar on: a half step up
TONES = {  # open voicings for the arpeggio, low to high (written key)
    "Ebmaj7": ("Eb4", "G4", "Bb4", "D5"), "Eb7": ("Eb4", "G4", "Bb4", "Db5"),
    "Ebadd9": ("Eb4", "G4", "Bb4", "F5"), "Abmaj7": ("Ab3", "Eb4", "G4", "C5"),
    "Bb": ("Bb3", "F4", "Bb4", "D5"), "Bbsus": ("Bb3", "F4", "Bb4", "Eb5"),
    "Gm7": ("G3", "D4", "F4", "Bb4"), "Cm7": ("C4", "G4", "Bb4", "Eb5"),
    "Fm7": ("F3", "C4", "Eb4", "Ab4"), "B": ("B3", "F#4", "B4", "D#5"),
    "Bsus": ("B3", "F#4", "B4", "E5"),
}
ROOT = {"Ebmaj7": "Eb2", "Eb7": "Eb2", "Ebadd9": "Eb2", "Abmaj7": "Ab2",
        "Bb": "Bb2", "Bbsus": "Bb2", "Gm7": "G2", "Cm7": "C3", "Fm7": "F2",
        "B": "B2", "Bsus": "B2"}


def bar(n):
    return n * BAR


def key_of(b):
    return 1 if b >= KEY_CHANGE else 0


def shift(pitch, semis):
    return show_name(parse_pitch(pitch) + semis)


_PITCH_TOKEN = re.compile(r"^([A-G][#sb]?\d)(.*)$")


def up(text, semis):
    """`text` (songc notation) with every pitch moved by `semis` semitones."""
    out = []
    for tok in text.split():
        m = _PITCH_TOKEN.match(tok)
        out.append(shift(m[1], semis) + m[2] if m else tok)
    return " ".join(out)


def chord_spans():
    """(beat, beats, chord, bar) of every chord, in order."""
    for n, chords in enumerate(CHORDS):
        beats = BAR // len(chords)
        for i, chord in enumerate(chords):
            yield bar(n) + i * beats, beats, chord, n


# --- Music: synth bass (wave) -----------------------------------------------
b = song.track("wave", bass)
for n, chords in enumerate(CHORDS):
    k = key_of(n)
    text = []
    for chord in chords:
        r = ROOT[chord]
        f, o = shift(r, 7), shift(r, 12)
        whole = len(chords) == 1
        if n < 2 or n >= 26 or 16 <= n < 18:          # intro, interlude, outro: long roots
            text.append(f"{r}/1" if whole else f"{r}/2")
        elif 12 <= n < 16 or n >= 18:                 # choruses: octave pops
            text.append(f"{r}/4. {o}/8 {r}/4 {f}/8 {o}/8" if whole else f"{r}/4. {o}/8")
        else:                                         # verse, pre-chorus: dotted roots
            text.append(f"{r}/4. {r}/8 {r}/4. {f}/8" if whole else f"{r}/4. {r}/8")
    b.notes(up(" ".join(text), k))

# --- Music: electric piano (pulse 2) ----------------------------------------
p2 = song.track("pulse2", epiano)
for beat, beats, chord, n in chord_spans():
    k = key_of(n)
    t1, t2, t3, t4 = TONES[chord]
    if n == 0:                                        # the bass alone on beat 1
        text = f"r/8 {t2}/8 {t3} {t4} {t3} {t2} {t3} {t4}"
    elif n == BARS - 1:                               # the last chord, slowing
        p2.use(epiano)
        text = f"{t1}/4 {t2} {t3} {t4}"
    elif 12 <= n < 16 or n >= 18:                     # choruses: 16th arpeggio
        p2.use(arp)
        text = f"{t1}/16 {t2} {t3} {t4} {t3} {t4} {t2} {t3} " * (beats // 2)
    elif n in (10, 11):                               # pre-chorus: rising 8ths
        p2.use(epiano)
        text = f"{t1}/8 {t2} {t3} {t4} " * (beats // 2)
    else:                                             # 8th arpeggio up and down
        p2.use(epiano)
        text = f"{t1}/8 {t2} {t3} {t4} {t3} {t2} {t3} {t4}" if beats == 4 else \
            f"{t1}/8 {t2} {t3} {t4}"
    p2.notes(up(text, k))

# --- Music: drums (half time: the snare on beat 3) ----------------------------
GROOVE = "k/4 h/8 h s/4 h/8 k"
CRASH = "c/4 h/8 h s/4 h/8 k"
FILL = "k/4 h/8 h s/8 t/16 t t/8 s"
CHORUS = "k/8 h h k s/4 h/8 o"
CHORUS_CRASH = "c/8 h h k s/4 h/8 o"
ROLL = "k/4 h/8 h s/16 s s s s/16 s s s"
d = song.track("noise", drums)
for n in range(BARS):
    if n == 0:
        text = "r/1"
    elif n == 1:
        text = "r/2 h/8 h h h"
    elif n < 10:
        text = CRASH if n in (2, 6) else FILL if n == 9 else GROOVE
    elif n == 10:
        text = "k/8 h h h s h h h"
    elif n == 11:
        text = ROLL
    elif n < 16 or 18 <= n < 26:
        text = (CHORUS_CRASH if n in (12, 18, 22) else FILL if n in (15, 21)
                else CHORUS)
    elif n == 16:
        text = "k/2 s/4 h/8 h"
    elif n == 17:
        text = "k/4 h/8 h s/16 s s s t/16 t t t"
    elif n == 26:
        text = "c/2 h/4 h"
    else:
        text = "k/4 h h h"
    d.notes(text)

# The last downbeat rings out after the last note.
b.notes(up("Eb2/2", key_of(BARS)))
p2.use(epiano).notes(up("Bb4/2", key_of(BARS)))
d.notes("c/2")

# --- Chart -----------------------------------------------------------------
chart = song.chart
melody = song.part(lead, name="melody")
LANES = {"L": "SELECT", "T": "START", "B": "B", "A": "A"}
# How NORMAL plays each melody note, by beat: (combo, voice, transpose); the
# chords' second notes (not in the part), by beat: (combo, pitch, beats,
# transpose); and the button long notes (not in the part either):
# (beat, button, pitch, beats, voice, transpose). EASY and HARD start from
# these.
NORMAL_KEYS = {}
NORMAL_CHORDS = {}
BUTTON_HOLDS = []


def chime_sound(pitch, beats):
    """A chord's second note: a short chime on pulse 2."""
    return chime(pitch, beats=min(beats, 1))


def play(beat, text, voice=lead, transpose=0):
    """Chart a phrase from `beat`. Tokens: `PITCH[/DUR]:LANE` (lane L T B A,
    or a combo like LEFT+B), `r[/DUR]` rests, a lane ending in `~` for a
    button long note, and `X:LANE&Y:LANE` for a two-button chord (Y is a
    chime as long as X). Each note plays its pitch on `voice`, transposed,
    for its length."""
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
            NORMAL_CHORDS[n_beat] = (LANES.get(hl, hl), parse_pitch(hp), n_beats, transpose)
            chart.note(LANES.get(hl, hl), n_beat,
                       chime_sound(parse_pitch(hp) + transpose, n_beats))


def chart_note(c, n, combo, voice, transpose):
    """Chart melody note `n` on chart `c` (through from_track, so the note
    counts as played by that chart). A combo of None leaves it out: the game
    plays it as an auto note, with this voice and transpose."""
    c.from_track(melody, lambda _: combo, start=n.beat, end=n.end,
                 voice=voice, transpose=transpose)


# Intro (bars 0-1): the electric piano alone, then a pickup.
play(bar(1), "r/2. Bb4/8:L Eb5/8:T")

# Verse (bars 2-9): long notes on the colours (F = the 9th of Eb, G = the
# maj7 of Ab), the second half climbing.
play(bar(2), "F5/4:T G5/2:B~ r/8 Bb4/8:L")
play(bar(3), "D5/4.:L Eb5/8:T F5/4:B D5/4:L")
play(bar(4), "C5/8:L Eb5:T G5/4:B Bb5/4:A Ab5/8:B G5:T")
play(bar(5), "Ab5/4.:B G5/8:T F5/2:L~")
play(bar(6), "Eb5/4:L G5/8:T Bb5:B C6/4.:A Bb5/8:B")
play(bar(7), "Bb5/4:B D6/4:A Bb5/8:B G5:T F5/4:L")
play(bar(8), "Eb5/4.:L F5/8:T G5/2:B~")
play(bar(9), "F5/2:T~ r/8 F5/8:L G5:T Ab5:B")

# Pre-chorus (bars 10-11): rising to a D long note.
play(bar(10), "Ab5/4.:B G5/8:T F5/4:L Bb5/4:A")
play(bar(11), "C6/4.:A Bb5/8:B D6/2:A~")

# Chorus (bars 12-15): the tune steps down from the top Eb.
CHORUS_1 = "Eb6/4.:A D6/8:B C6/4.:T Bb5/8:L"
CHORUS_2 = "D6/4.:A Bb5/8:B G5/2:T~"
CHORUS_3 = "Ab5/4.:T Bb5/8:B C6/4:A D6/4:A"
play(bar(12), CHORUS_1)
play(bar(13), CHORUS_2)
play(bar(14), CHORUS_3)
play(bar(15), "Eb6/2.:A~ r/4")

# Interlude (bars 16-17): the tune an octave lower under a DOWN hold, up the
# B major chord to the leading tone (D#) of the new key.
chart.hold("DOWN", beat=bar(16), beats=bar(2))           # SILENT shifter: -1 octave
play(bar(16), "Eb5/8:L G5/8:T C6/4.:A Bb5/8:B G5/4:T", transpose=-12)
play(bar(17), "F#5/4:L B5/4:T D#6/2:A~", transpose=-12)

# Last chorus (bars 18-25): a half step up; the second half climbs to a G
# under a RIGHT hold (brass), and ends on a chord.
UP1 = 1
play(bar(18), CHORUS_1, transpose=UP1)
play(bar(19), CHORUS_2, transpose=UP1)
play(bar(20), CHORUS_3, transpose=UP1)
play(bar(21), "Eb6/2:A~ r/8 G5/8:T Bb5:B Db6:A", transpose=UP1)
chart.hold("RIGHT", beat=bar(22), beats=bar(3))          # SILENT shifter: brass
play(bar(22), "Eb6/4.:B G6/8:A F6/4.:A D6/8:B", voice=brass, transpose=UP1)
play(bar(23), "D6/4.:A Bb5/8:T Eb6/2:A~", voice=brass, transpose=UP1)
play(bar(24), "C6/4.:T Ab5/8:L Bb5/4:B D6/4:A", voice=brass, transpose=UP1)
play(bar(25), "Eb6/1:A~&Bb5:B", transpose=UP1)

# Outro (bars 26-27): a falling line on the bell, ending on the 3rd.
chart.hold("LEFT", beat=bar(26), beats=bar(2))           # SILENT shifter: bell
play(bar(26), "C6/4.:A Bb5/8:B G5/4:T Eb5/4:L", voice=bell, transpose=UP1)
play(bar(27), "F5/4:T G5/2.:B~", voice=bell, transpose=UP1)


def add_button_holds(c):
    for start, button, pitch, beats, v, tr in BUTTON_HOLDS:
        c.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))


# --- EASY chart: the beats, plain buttons -----------------------------------
# The melody notes on the beats (no 8ths, no chords), lanes by pitch, and
# every button long note. Every note keeps the sound NORMAL gives it (bell,
# brass, octave, key change) on a plain button. The D-pad only gets the
# interlude's DOWN hold.
easy = song.chart_for("easy", level=1)


def easy_lane(n):
    """Lower notes left, higher right (written pitch)."""
    p = n.value
    return ("SELECT" if p < parse_pitch("Eb5") else "START" if p < parse_pitch("G5")
            else "B" if p < parse_pitch("Bb5") else "A")


for n in melody.note_list:
    _, v, tr = NORMAL_KEYS[n.beat]
    kept = n.beat == int(n.beat)
    # NORMAL's voice and octave for the notes EASY leaves out too, so the
    # game's auto notes sound as they do on NORMAL
    chart_note(easy, n, easy_lane(n) if kept else None, v, tr)
add_button_holds(easy)
easy.hold("DOWN", beat=bar(16), beats=bar(2))

# --- HARD chart: NORMAL plus more D-pad and chords --------------------------
hard = song.chart_for("hard", level=5)
SHIFT = {"LEFT": (bell, 0), "RIGHT": (brass, 0), "UP": (None, 12)}
HARD_HOLDS = [(2, 2, "LEFT"), (3, 1, "UP"), (6, 2, "RIGHT"),   # (bar, bars, dir)
              (10, 2, "RIGHT"), (14, 2, "RIGHT"), (19, 2, "LEFT")]
# silent UP taps: the note an octave higher
HARD_LIFTS = [bar(4) + 0.5, bar(8), bar(9) + 2.5, bar(26) + 3]
HARD_CHORDS = {  # beat: a chord's second note NORMAL doesn't have (pitch, button)
    bar(2) + 1: ("Bb5", "A"), bar(5) + 2: ("Ab5", "START"), bar(8) + 2: ("C6", "A"),
    bar(11) + 2: ("Bb5", "B"), bar(13) + 2: ("Eb5", "SELECT"), bar(15): ("Bb5", "B"),
    bar(21): ("G5", "B"), bar(27) + 1: ("Bb5", "A"),
}


def hard_shift(beat, v, tr):
    """Voice and transpose at `beat` under the HARD chart's extra holds."""
    for start, length, direction in HARD_HOLDS:
        if bar(start) <= beat < bar(start + length):
            dv, dt = SHIFT[direction]
            v, tr = dv or v, tr + dt
    return v, tr


for n in melody.note_list:
    combo, v, tr = NORMAL_KEYS[n.beat]
    v, tr = hard_shift(n.beat, v, tr)
    if n.beat in HARD_LIFTS:
        tr += 12
    chart_note(hard, n, combo, v, tr)
for start, button, pitch, beats, v, tr in BUTTON_HOLDS:
    v, tr = hard_shift(start, v, tr)
    hard.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))
for beat, (c, pitch, beats, tr) in NORMAL_CHORDS.items():
    hard.note(c, beat, chime_sound(pitch + tr, beats))
for beat, (pitch, c) in HARD_CHORDS.items():
    under = next(h for h in BUTTON_HOLDS if h[0] == beat)
    hard.note(c, beat, chime_sound(parse_pitch(pitch) + under[5], under[3]))
for h in chart.holds:                                     # NORMAL's D-pad holds
    if not h.dir & BUTTONS:
        hard.hold(h.dir, beat=h.beat, beats=h.beats, sound=h.sound)
for start, length, direction in HARD_HOLDS:
    hard.hold(direction, beat=bar(start), beats=bar(length))   # SILENT shifters
for lift in HARD_LIFTS:
    hard.tap("UP", beat=lift)                             # silent

# --- Keysounds: free presses play the chord's tones -------------------------
# At every chord the four buttons play its tones (SELECT lowest ... A
# highest) on the lead, from Bb4 up, in the key of the moment.
PRESS = ["SELECT", "START", "B", "A"]
for beat, beats, chord, n in chord_spans():
    pcs = {parse_pitch(t) % 12 for t in TONES[chord]}
    tones, p = [], parse_pitch("Bb4")
    while len(tones) < 4:
        if p % 12 in pcs:
            tones.append(p + key_of(n))
        p += 1
    at = song.keysounds.at(beat=beat)
    for button, tone in zip(PRESS, tones):
        at.set(button, lead(tone, beats=1))
