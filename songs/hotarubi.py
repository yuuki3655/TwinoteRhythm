"""Hotarubi (蛍火, "firefly light"): a slow Japanese ballad for a summer
night by a garden pond, 4/4 at 72 BPM, 22 bars (~73 s). A minor with the
in scale (miyako-bushi: A Bb D E F), then a modal shift to the brighter yo
scale (A B D E F#) for the last section, as the night turns to dawn.

The player plays the lead on the wave channel, with voices drawn as wave
patterns (harmonic levels in dB from 1 up, measured on the 4-bit samples):

    kokyu   a bowed fiddle, warm and singing: a sawtooth that rolls off
            above the 5th partial (0 -7 -9 -16 -14 -22 -24, the rest
            below -30): the lead
    sho     the mouth organ's cluster chord on one note: partials 2, 3,
            4, 6 and 9 as loud as the note itself (-6 -3 0 -5 . -3 . .
            -8), so one channel plays octaves, fifths and a 9th: LEFT held
    koto    a plucked string, bright and nasal (a pluck at 0.22 of the
            string: 0 -3 -8 -17 -21 -14 -15 -19 -41), cut off after half a
            beat like a pluck: RIGHT held
    suzu    a little bell: partials 1, 4, 6 and 9 only (0 . . -4 . -9 . .
            -13), an octave up, cut off after half a beat: UP held
    chant   a warm low voice, an "oh" with its 2nd partial on top (-3 0 -4
            -14 -22), an octave down: DOWN held

The melody leans on the in scale's half steps (F falling to E, Bb falling
to A); in the last section F and Bb become F# and B.

    bars  0-1   intro       Asus | Fmaj7: the koto alone, then a falling call
    bars  2-5   A           A5 | Fmaj7 | Dm9 | Bbmaj7 E7sus4: the tune
    bars  6-9   A'          A5 | Fmaj7 | Dm7 Bbmaj7 | Am9: the answer, Bb
                            falling to A, a long A with a chord
    bars 10-13  B           Fmaj7 | G6 | Em7 Am7 | Dm9 E: brighter; the koto
                            (RIGHT hold) for its first half
    bars 14-15  interlude   Bbmaj7#11 | E7sus4 E: drumless, a temple bell, the
                            chant (DOWN hold) up to B, the yo scale's note
    bars 16-19  dawn        Asus2 | F#m7 | Dmaj9 | Bm7 E7sus4: the tune in the
                            yo scale, its second half on the sho (LEFT hold)
    bars 20-21  outro       Dmaj9 | Aadd9: the bell (UP hold), a long A

The GB plays a soft bass in open fifths (pulse 1; a deep bell in the
interlude), a koto arpeggio (pulse 2: quarters in the intro, 8ths, rolling
16ths at dawn) and soft percussion (noise: a low taiko, a rim click, a
shaker and wind). A chord's second note is a short koto pluck on pulse 2,
so both notes sound. Free presses fit the harmony: at every chord the four
buttons play its tones on the kokyu (SELECT lowest ... A highest).

The scene (songs/scenes/hotarubi.asm, art drawn by
songs/scenes/hotarubi/make_art.py) is a custom one: a garden pond at night
with a stone lantern, reeds and a willow; the moon crosses the sky and
shimmers in the water, fireflies drift and blink, and every hit sends a
ripple across the pond. The sky goes from dusk to night to midnight and,
with the yo scale, to dawn; the fireflies leave as the sun comes up.

Charts: NORMAL (level 3) is the above: 8th notes at most, button long notes
on the phrase ends, four D-pad shifter holds and four chords. EASY (level
1) plays the notes on the beats, lanes by pitch, no chords; every note keeps
NORMAL's sound on a plain button, and the D-pad only gets the interlude's
DOWN hold. HARD (level 6) is NORMAL with the D-pad shaping most phrases:
more shifter holds (the sho in A and B, the koto in A'), a DOWN+RIGHT
diagonal (the koto an octave down) in the interlude, the sho over all of
the dawn, RIGHT taps that pluck single notes, silent UP taps that ring a
note on the bell; grace notes (kobushi: a 16th on the scale's neighbour
before eight phrase heads) and eight more chords.
"""
import re

from songc import Noise, Pulse, Song, Wave
from songc.pitch import parse_pitch, show_name
from songc.timing import to_beats

song = Song(name="Hotarubi", title="HOTARUBI", album="WA NO OTO", bpm=72, level=3)

# --- Voices ---------------------------------------------------------------
# Wave patterns: 32 samples, 0-15, drawn from target harmonic levels (each
# starts at its lowest sample, so a note starts without a click).
KOKYU = [1, 0, 1, 3, 4, 4, 4, 3, 4, 5, 6, 6, 5, 5, 5, 8,
         11, 14, 15, 14, 13, 13, 11, 8, 5, 3, 3, 4, 4, 4, 3, 2]
SHO = [0, 0, 7, 11, 12, 14, 15, 13, 14, 15, 8, 0, 1, 7, 11, 12,
       12, 8, 4, 6, 6, 2, 1, 8, 14, 14, 11, 7, 2, 1, 5, 5]
KOTO = [1, 0, 0, 3, 6, 6, 7, 5, 2, 3, 4, 3, 3, 2, 3, 7,
        7, 4, 5, 8, 10, 11, 11, 13, 15, 14, 13, 11, 9, 7, 4, 2]
SUZU = [2, 0, 1, 2, 4, 7, 7, 7, 9, 9, 7, 5, 9, 13, 15, 15,
        13, 9, 7, 10, 12, 10, 10, 11, 9, 6, 4, 2, 1, 4, 8, 7]
CHANT = [1, 0, 0, 1, 2, 4, 6, 8, 9, 9, 7, 5, 3, 2, 2, 3,
         5, 6, 6, 5, 5, 5, 7, 9, 11, 14, 15, 15, 14, 11, 7, 4]


class Pluck(Wave):
    """A wave voice whose sounds stop after `cap` beats, however long the
    note: the wave channel has no envelope, so a short sound is a pluck."""

    def __init__(self, pattern, volume=1, *, cap, name=None):
        super().__init__(pattern, volume, name=name)
        self.cap = to_beats(cap)

    def __call__(self, pitch, beats=None, frames=None):
        if beats is not None:
            beats = min(to_beats(beats), self.cap)
        return super().__call__(pitch, beats=beats, frames=frames)


kokyu = Wave(pattern=KOKYU, volume=1, name="kokyu")              # player
sho = Wave(pattern=SHO, volume=1, name="sho")                    # LEFT held
koto = Pluck(KOTO, 1, cap=0.5, name="koto")                      # RIGHT held
suzu = Pluck(SUZU, 2, cap=0.5, name="suzu")                      # UP held: +1 octave
chant = Wave(pattern=CHANT, volume=1, name="chant")              # DOWN held: -1 octave
pluck = Pulse(duty=1, env=0x93, channel="pulse2", name="koto pluck")   # chord notes
bass = Pulse(duty=2, env=0x77, name="bass")                      # pulse 1
temple = Pulse(duty=2, env=0xA7, name="temple bell")
arp = Pulse(duty=2, env=0x63, name="koto arp")                   # pulse 2
arp_soft = Pulse(duty=2, env=0x53, name="soft koto")
arp_roll = Pulse(duty=1, env=0x52, name="koto roll")
drums = Noise(standard=False, taiko=(0x81, 0xA3), rim=(0x02, 0x61),
              shaker=(0x00, 0x31), wind=(0x14, 0x57))

BAR = 4
CHORDS = [
    ["Asus"], ["Fmaj7"],                                         # intro
    ["A5"], ["Fmaj7"], ["Dm9"], ["Bbmaj7", "E7sus4"],            # A
    ["A5"], ["Fmaj7"], ["Dm7", "Bbmaj7"], ["Am9"],               # A'
    ["Fmaj7"], ["G6"], ["Em7", "Am7"], ["Dm9", "E"],             # B
    ["Bbmaj7#11"], ["E7sus4", "E"],                              # interlude
    ["Asus2"], ["F#m7"], ["Dmaj9"], ["Bm7", "E7sus4"],           # dawn (yo)
    ["Dmaj9"], ["Aadd9"],                                        # outro
]
BARS = len(CHORDS)
assert BARS == 22
TONES = {  # arpeggio voicings, low to high
    "Asus": ("A3", "E4", "A4", "D5"), "A5": ("A3", "E4", "A4", "E5"),
    "Fmaj7": ("F3", "C4", "E4", "A4"), "Dm9": ("D3", "A3", "E4", "F4"),
    "Dm7": ("D3", "A3", "C4", "F4"), "Bbmaj7": ("Bb2", "F3", "A3", "D4"),
    "E7sus4": ("E3", "B3", "D4", "A4"), "E": ("E3", "B3", "E4", "G#4"),
    "Am9": ("A3", "E4", "B4", "C5"), "G6": ("G3", "D4", "E4", "B4"),
    "Em7": ("E3", "B3", "D4", "G4"), "Am7": ("A3", "E4", "G4", "C5"),
    "Bbmaj7#11": ("Bb2", "F3", "A3", "E4"), "Asus2": ("A3", "E4", "A4", "B4"),
    "F#m7": ("F#3", "C#4", "E4", "A4"), "Dmaj9": ("D3", "A3", "C#4", "E4"),
    "Bm7": ("B2", "F#3", "A3", "D4"), "Aadd9": ("A3", "E4", "B4", "C#5"),
}
ROOT = {"Asus": "A2", "A5": "A2", "Fmaj7": "F2", "Dm9": "D3", "Dm7": "D3",
        "Bbmaj7": "Bb2", "E7sus4": "E2", "E": "E2", "Am9": "A2", "G6": "G2",
        "Em7": "E2", "Am7": "A2", "Bbmaj7#11": "Bb2", "Asus2": "A2",
        "F#m7": "F#2", "Dmaj9": "D3", "Bm7": "B2", "Aadd9": "A2"}


def bar(n):
    return n * BAR


def shift(pitch, semis):
    return show_name(parse_pitch(pitch) + semis)


def section(b):
    s = "intro"
    for start, name in [(0, "intro"), (2, "A"), (10, "B"), (14, "interlude"),
                        (16, "dawn"), (20, "outro")]:
        if b >= start:
            s = name
    return s


def chord_spans():
    """(beat, beats, chord, bar) of every chord, in order."""
    for n, chords in enumerate(CHORDS):
        beats = BAR // len(chords)
        for i, chord in enumerate(chords):
            yield bar(n) + i * beats, beats, chord, n


# --- Music: bass in open fifths (pulse 1) ------------------------------------
b1 = song.track("pulse1", bass)
for beat, beats, chord, n in chord_spans():
    r = ROOT[chord]
    f, o = shift(r, 7), shift(r, 12)
    sec = section(n)
    if sec == "interlude":                         # a deep temple bell
        b1.use(temple)
        b1.notes(f"{r}/1" if beats == 4 else f"{r}/2")
        continue
    b1.use(bass)
    if n == 0:
        b1.notes(f"r/2 {r}/2")
    elif n == BARS - 1:
        b1.notes(f"{r}/2 {f}/2")
    elif beats == 2:
        b1.notes(f"{r}/4. {f}/8")
    elif sec in ("intro", "outro"):
        b1.notes(f"{r}/2 {f}/2")
    elif sec == "A":
        b1.notes(f"{r}/4. {f}/8 {o}/4 {f}/4")
    else:                                          # B, dawn: a little more motion
        b1.notes(f"{r}/4. {f}/8 {o}/8 {f}/8 {r}/8 {f}/8")

# --- Music: koto arpeggio (pulse 2) ----------------------------------------
p2 = song.track("pulse2", arp)
for beat, beats, chord, n in chord_spans():
    t1, t2, t3, t4 = TONES[chord]
    t5 = shift(t2, 12)
    sec = section(n)
    if sec == "intro" or n == BARS - 1:            # slow quarters
        p2.use(arp)
        text = f"{t1}/4 {t2} {t3} {t4}"
    elif sec == "interlude":                       # sparse, soft
        p2.use(arp_soft)
        text = f"{t1}/4 {t3} {t2} {t4}" if beats == 4 else f"{t1}/4 {t3}"
    elif sec == "dawn":                            # rolling 16ths
        p2.use(arp_roll)
        text = f"{t1}/16 {t2} {t3} {t4} {t5} {t4} {t3} {t2} " * (beats // 2)
    else:                                          # 8ths up and down
        p2.use(arp)
        text = (f"{t1}/8 {t2} {t3} {t4} {t5} {t4} {t3} {t2}" if beats == 4
                else f"{t1}/8 {t2} {t3} {t4}")
    p2.notes(text)

# --- Music: soft percussion (noise) ----------------------------------------
GROOVE = "taiko/4 shaker/8 shaker rim/4 shaker/8 shaker"
TURN = "taiko/4 shaker/8 shaker rim/8 shaker taiko/8 taiko"
LILT = "taiko/8 shaker shaker taiko rim/4 shaker/8 shaker"
FILL = "taiko/8 shaker rim shaker taiko/16 taiko taiko/8 rim rim"
ROLL = "r/2 taiko/8 taiko taiko/16 taiko taiko taiko"
d = song.track("noise", drums)
for n in range(BARS):
    sec = section(n)
    if n == 0:
        text = "r/2 wind/2"
    elif n == 1:
        text = "wind/2 r/4 shaker/8 shaker"
    elif n == 14:
        text = "wind/2 r/2"
    elif n == 15:
        text = ROLL
    elif n == BARS - 1:
        text = "taiko/2 wind/2"
    elif n in (5, 9):
        text = TURN
    elif n in (13, 19):
        text = FILL
    elif sec in ("B", "dawn"):
        text = LILT
    else:
        text = GROOVE
    d.notes(text)

# The last chord rings out after the last note.
b1.use(bass).notes("A2/2")
p2.use(arp).notes("A4/2")
d.notes("wind/2")

# --- Chart -----------------------------------------------------------------
chart = song.chart
melody = song.part(kokyu, name="melody")
LANES = {"L": "SELECT", "T": "START", "B": "B", "A": "A"}
# How NORMAL plays each melody note, by beat: (combo, voice, transpose); the
# chords' second notes (not in the part), by beat: (combo, pitch, beats,
# transpose); and the button long notes (not in the part either):
# (beat, button, pitch, beats, voice, transpose). EASY and HARD start from
# these.
NORMAL_KEYS = {}
NORMAL_CHORDS = {}
BUTTON_HOLDS = []


def pluck_sound(pitch, beats):
    """A chord's second note: a koto pluck on pulse 2."""
    return pluck(pitch, beats=min(beats, 1))


def play(beat, text, voice=kokyu, transpose=0):
    """Chart a phrase from `beat`. Tokens: `PITCH[/DUR]:LANE` (lane L T B A,
    or a combo like RIGHT+B), `r[/DUR]` rests, a lane ending in `~` for a
    button long note, and `X:LANE&Y:LANE` for a two-button chord (Y is a
    koto pluck). Each note plays its pitch on `voice`, transposed, for its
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
            NORMAL_CHORDS[n_beat] = (LANES.get(hl, hl), parse_pitch(hp), n_beats, transpose)
            chart.note(LANES.get(hl, hl), n_beat,
                       pluck_sound(parse_pitch(hp) + transpose, n_beats))


def chart_note(c, n, combo, voice, transpose):
    """Chart melody note `n` on chart `c` (through from_track, so the note
    counts as played by that chart). A combo of None leaves it out: the game
    plays it as an auto note, with this voice and transpose."""
    c.from_track(melody, lambda _: combo, start=n.beat, end=n.end,
                 voice=voice, transpose=transpose)


# Intro (bars 0-1): the koto alone, then a falling call.
play(bar(1), "r/4 E5/8:B D5/8:T A4/2:L~")

# A (bars 2-5): the tune; F falls to E.
TUNE_1 = "E5/4.:B F5/8:A E5/8:B D5/8:T A4/4:L"
play(bar(2), TUNE_1)
play(bar(3), "D5/8:T E5/8:B A5/2.:A~&E5:B")
play(bar(4), "Bb5/4.:A A5/8:B F5/8:T E5/8:T D5/4:L")
play(bar(5), "F5/8:B E5/8:T D5/8:L F5/8:B E5/2:T~")

# A' (bars 6-9): the answer; Bb falls to A, a long A with a chord.
play(bar(6), TUNE_1)
play(bar(7), "D5/8:L E5/8:T A5/4:B C6/4.:A Bb5/8:B")
play(bar(8), "A5/4.:A F5/8:B E5/4:T D5/8:L Bb4/8:L")
play(bar(9), "A4/2.:L~&E5:T")

# B (bars 10-13): brighter, on the koto (RIGHT hold) for two bars.
chart.hold("RIGHT", beat=bar(10), beats=bar(2))          # SILENT shifter: koto
play(bar(10), "C6/8:B A5/8:T G5/8:L A5/8:T C6/4:B E6/4:A", voice=koto)
play(bar(11), "D6/8:B E6/8:A D6/8:B B5/8:T G5/4:T E5/4:L", voice=koto)
play(bar(12), "G5/4.:B A5/8:A E5/4:T D5/8:L C5/8:L")
play(bar(13), "D5/4:L C5/8:L D5/8:T E5/2:B~")

# Interlude (bars 14-15): the chant an octave down (DOWN hold), up to B.
chart.hold("DOWN", beat=bar(14), beats=bar(2))           # SILENT shifter: chant
play(bar(14), "D5/2:T~ F5/4:B E5/4:T", voice=chant, transpose=-12)
play(bar(15), "A4/4:L B4/4:T E5/2:B~", voice=chant, transpose=-12)

# Dawn (bars 16-19): the tune in the yo scale; its second half on the sho.
play(bar(16), "E5/4.:B F#5/8:A E5/8:B D5/8:T A4/4:L")
play(bar(17), "D5/8:T E5/8:B A5/2.:A~&E5:B")
chart.hold("LEFT", beat=bar(18), beats=bar(2))           # SILENT shifter: sho
play(bar(18), "B5/4.:A A5/8:B F#5/8:T E5/8:T D5/4:L", voice=sho)
play(bar(19), "F#5/8:B E5/8:T D5/8:L B4/8:L E5/2:T~", voice=sho)

# Outro (bars 20-21): the bell an octave up (UP hold), a long A.
chart.hold("UP", beat=bar(20), beats=bar(1))             # SILENT shifter: suzu
play(bar(20), "A4/8:L B4/8:T D5/8:B E5/8:A F#5/4:A E5/4:B", voice=suzu, transpose=12)
play(bar(21), "A4/1:L~&E5:T")


def add_button_holds(c):
    for start, button, pitch, beats, v, tr in BUTTON_HOLDS:
        c.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))


# --- EASY chart: the beats, plain buttons -----------------------------------
# The melody notes on the beats (no 8ths, no chords), lanes by pitch, and
# every button long note. Every note keeps the sound NORMAL gives it on a
# plain button. The D-pad only gets the interlude's DOWN hold.
easy = song.chart_for("easy", level=1)


def easy_lane(n):
    """Lower notes left, higher right (written pitch)."""
    p = n.value
    return ("SELECT" if p < parse_pitch("D5") else "START" if p < parse_pitch("F5")
            else "B" if p < parse_pitch("A5") else "A")


for n in melody.note_list:
    _, v, tr = NORMAL_KEYS[n.beat]
    kept = n.beat == int(n.beat)
    chart_note(easy, n, easy_lane(n) if kept else None, v, tr)
add_button_holds(easy)
easy.hold("DOWN", beat=bar(14), beats=bar(2))

# --- HARD chart: the D-pad shapes most phrases ------------------------------
# HARD's own shifter holds (NORMAL's are among them); the voice comes from
# the directions held: UP the bell an octave up, LEFT the sho, RIGHT the
# koto, DOWN an octave down (the chant when nothing else is held).
hard = song.chart_for("hard", level=6)
HARD_HOLDS = [(4, 2, "LEFT"), (8, 1, "RIGHT"), (10, 2, "RIGHT"),     # (bar, bars, dir)
              (12, 1, "LEFT"), (14, 2, "DOWN"), (15, 1, "RIGHT"),
              (16, 4, "LEFT"), (20, 1, "UP")]
# taps on single notes: RIGHT plucks the note on the koto (a combination
# note), a silent UP tap rings it on the bell an octave up
HARD_TAPS = {bar(3) + 0.5: "RIGHT", bar(7) + 0.5: "RIGHT",
             bar(2) + 3: "UP", bar(6) + 3: "UP", bar(13) + 1: "UP"}
HARD_CHORDS = {  # beat: a chord's second note NORMAL doesn't have (pitch, button)
    bar(5) + 2: ("A4", "SELECT"), bar(7) + 1: ("E6", "A"), bar(10): ("E6", "A"),
    bar(13) + 2: ("A5", "A"), bar(14): ("A4", "SELECT"), bar(15) + 2: ("B5", "A"),
    bar(19) + 2: ("B4", "SELECT"), bar(20): ("E5", "START"),
}
# Grace notes (kobushi): the note at this beat starts a 16th later, after a
# 16th on its neighbour in the scale: beat: (grace pitch, grace button, the
# note's button or None to keep NORMAL's)
HARD_GRACES = {
    bar(2): ("F5", "A", None), bar(4): ("A5", "B", None), bar(6): ("D5", "START", None),
    bar(8): ("Bb5", "A", "B"), bar(12): ("A5", "A", None), bar(13): ("E5", "START", None),
    bar(16): ("F#5", "A", None), bar(18): ("D6", "A", "B"),
}
GRACE = to_beats("1/4")


def hard_dirs(beat):
    dirs = {d for start, length, d in HARD_HOLDS if bar(start) <= beat < bar(start + length)}
    if beat in HARD_TAPS:
        dirs.add(HARD_TAPS[beat])
    return dirs


def hard_voice(beat):
    """(voice, transpose) at `beat` under HARD's holds and taps."""
    dirs = hard_dirs(beat)
    if "UP" in dirs:
        return suzu, 12
    v = sho if "LEFT" in dirs else koto if "RIGHT" in dirs else None
    if "DOWN" in dirs:
        return v or chant, -12
    return v or kokyu, 0


for n in melody.note_list:
    combo, _, _ = NORMAL_KEYS[n.beat]
    v, tr = hard_voice(n.beat)
    if HARD_TAPS.get(n.beat) == "RIGHT":
        combo = f"RIGHT+{combo}"
    if n.beat in HARD_GRACES:
        # left out (its auto note gives way to the grace note on its frame)
        grace, grace_button, button = HARD_GRACES[n.beat]
        chart_note(hard, n, None, v, tr)
        hard.note(grace_button, n.beat, v(parse_pitch(grace) + tr, beats=GRACE))
        hard.note(button or combo, n.beat + GRACE, v(n.value + tr, beats=n.beats - GRACE))
        continue
    chart_note(hard, n, combo, v, tr)
for start, button, pitch, beats, _, _ in BUTTON_HOLDS:
    v, tr = hard_voice(start)
    hard.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))
for beat, (c, pitch, beats, tr) in NORMAL_CHORDS.items():
    hard.note(c, beat, pluck_sound(pitch + hard_voice(beat)[1], beats))
for beat, (pitch, c) in HARD_CHORDS.items():
    under = next((n.beats for n in melody.note_list if n.beat == beat), None)
    if under is None:
        under = next(h[3] for h in BUTTON_HOLDS if h[0] == beat)
    hard.note(c, beat, pluck_sound(parse_pitch(pitch) + hard_voice(beat)[1], under))
for start, length, direction in HARD_HOLDS:
    hard.hold(direction, beat=bar(start), beats=bar(length))   # SILENT shifters
for beat, direction in HARD_TAPS.items():
    if direction == "UP":
        hard.tap("UP", beat=beat)                         # silent

# --- Keysounds: free presses play the chord's tones -------------------------
# At every chord the four buttons play its tones (SELECT lowest ... A
# highest) on the kokyu, from A4 up.
PRESS = ["SELECT", "START", "B", "A"]
for beat, beats, chord, n in chord_spans():
    pcs = {parse_pitch(t) % 12 for t in TONES[chord]}
    tones, p = [], parse_pitch("A4")
    while len(tones) < 4:
        if p % 12 in pcs:
            tones.append(p)
        p += 1
    at = song.keysounds.at(beat=beat)
    for button, tone in zip(PRESS, tones):
        at.set(button, kokyu(tone, beats=1))
