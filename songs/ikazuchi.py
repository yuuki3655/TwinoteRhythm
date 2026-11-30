"""Ikazuchi (雷, "thunder"): a fast Japanese rock song (wa-rock) in E minor at
196 BPM, 56 bars (~69 s), with a whole-step key change (F# minor) for the
last chorus. A thunder festival at full speed: taiko, a slapped shamisen and
a power-chord guitar.

The player plays the lead on the wave channel, with voices drawn as wave
patterns instead of square waves (harmonics measured with an FFT of the
patterns, relative to the strongest):

    tsugaru     a slapped tsugaru-shamisen: a sharp spike and its rebound
                over a flat body (the bachi hitting skin and string near
                the bridge). Partials 1-4 strong (1.0 0.84 0.59 0.35), 5-6
                weak (0.12 0.10: the pluck point), a buzz at 7-9 (0.3 0.3
                0.2: the sawari): nasal and percussive. The lead.
    fue         a bamboo flute (shinobue): a sine with a little third
                partial (0.16) and almost nothing else, hollow and
                breathy: LEFT held.
    power chord partials 2, 3 and 4 (1.0 0.9 0.6, the fundamental at 0.2),
                hard clipped like a distorted guitar, so one channel sounds
                a power chord rooted on the missing fundamental: RIGHT held.
                It plays the melody an octave down, so the chord sits in
                the lead's register.
    biwa        a biwa's twang: the octave strongest (2: 1.0, 1: 0.8), the
                fourth partial missing (0.07) and a metallic formant at 5-7
                (0.5 0.7 0.5): DOWN held.

UP taps play a crash on the downbeats of the choruses and the outro; at the
end of the verse one also lifts the note under it an octave (UP+B).

The melody uses the Japanese in scale (miyako-bushi: E F A B C): the flat
second (F) falling to E, in-scale runs in the riff, and the Phrygian F chord
(bII) resolving to Em, over a rock progression; the chorus is a pentatonic
tune over C D Bm Em.

    bars  0-3   intro       taiko, the lead's first calls, a run up
    bars  4-11  riff        Em | F Em | Em | Am B (twice, the second time
                            ending F Em): the shamisen riff
    bars 12-19  verse       Am Em F Em | Am Em D B: low call, high response,
                            an UP-tap lift into the pre-chorus
    bars 20-23  pre-chorus  C D Em-D B: dotted quarters (3+3+2), then 8ths
    bars 24-31  chorus      C D Bm Em | Am D B Em: chords on the downbeats,
                            a long E6 to land
    bars 32-35  guitar      the riff on the power-chord voice (RIGHT hold)
    bars 36-39  break       the fue (LEFT hold) over a taiko groove
    bars 40-43  pre-chorus  on the biwa (DOWN hold), a 16th run and a snare
                            roll into the key change
    bars 44-51  last chorus a whole step up; its second half on the
                            power-chord voice (RIGHT hold)
    bars 52-55  outro       the riff in F# minor, a RIGHT+A stab, a last
                            long note

The GB plays a pulse-1 rock bass, pulse 2 (galloping palm-muted chugs,
koto-like arpeggios, off-beat stabs) and noise drums with an odaiko, a shime
taiko and a rim click (ka).

The scene (songs/scenes/ikazuchi.asm, art drawn by
songs/scenes/ikazuchi/make_art.py) is a custom one: a thunderstorm over a
castle keep, a torii and a rope of festival lanterns. The rain thickens as
the song builds, lightning strikes on the sections' downbeats and, more and
more often, on hits (red in the guitar section), every hit swings the
lanterns, Raijin's drum (a taiko head with a mitsudomoe) spins and glows on
the beat in the clouds whenever the taiko leads, the rain stops for the
break, and the sky turns magenta after the key change.

Charts: NORMAL (level 8) is the above, mostly 8ths. EASY (level 4) plays the
notes on the beats, lanes by pitch, no chords; every note keeps NORMAL's
sound on a plain button, and the D-pad keeps the guitar, break and last
chorus holds. HARD (level 10) is NORMAL plus shifter holds in the riff,
verse, pre-chorus and choruses, many more chords, 16th grace notes, silent
UP taps that lift some downbeats an octave, and LEFT+B / RIGHT+B stabs.
"""
import re

from songc import Noise, Pulse, Song, Wave
from songc.chart import BUTTONS
from songc.pitch import parse_pitch

song = Song(name="Ikazuchi", title="IKAZUCHI", album="WA NO OTO", bpm=196, level=8)

# --- Voices ---------------------------------------------------------------
# Wave patterns: 32 samples, 0-15 (drawn by additive synthesis, then
# quantized; the docstring gives each one's measured harmonics).
# Tsugaru shamisen: a plucked string's pulse, plucked at 0.18 of its length
# (partials 5-6 weak), a sawari buzz added at 7-9, the spike clipped.
TSUGARU = [8, 8, 15, 15, 14, 9, 11, 10, 10, 8, 8, 9, 8, 9, 7, 7,
           8, 8, 8, 6, 7, 6, 7, 7, 5, 5, 4, 6, 1, 0, 0, 7]
# Fue: a sine with a little third partial (hollow, like a bamboo flute).
FUE = [7, 10, 12, 14, 15, 15, 15, 15, 15, 14, 14, 14, 14, 13, 12, 10,
       8, 5, 3, 2, 1, 1, 1, 1, 0, 0, 0, 0, 0, 1, 3, 5]
# Power chord: partials 2, 3, 4 (a little of 1 and 6), hard clipped.
POWER = [13, 15, 15, 15, 9, 5, 5, 6, 8, 11, 12, 12, 7, 1, 0, 0,
         2, 9, 15, 15, 15, 15, 14, 11, 7, 2, 0, 0, 0, 0, 0, 5]
# Biwa: a strong octave, no fourth partial, a metallic formant at 5-7.
BIWA = [11, 15, 12, 6, 5, 8, 8, 4, 2, 4, 7, 7, 7, 8, 10, 11,
        11, 7, 3, 2, 4, 5, 3, 1, 0, 1, 2, 4, 6, 5, 2, 3]

tsugaru = Wave(pattern=TSUGARU, volume=1, name="tsugaru shamisen")   # player
fue = Wave(pattern=FUE, volume=1, name="fue")                        # LEFT held
power = Wave(pattern=POWER, volume=1, name="power chord")            # RIGHT held
biwa = Wave(pattern=BIWA, volume=1, name="biwa")                     # DOWN held
POWER_DOWN = -12                     # the power-chord voice plays an octave down
stab = Pulse(duty=2, env=0xF2, channel="pulse2", name="stab")        # combination notes
bass = Pulse(duty=1, env=0xA2, name="bass")                          # pulse 1
chug = Pulse(duty=3, env=0x71, name="chug")                          # pulse 2
arp = Pulse(duty=2, env=0x53, name="koto arp")
arp8 = Pulse(duty=1, env=0x62, name="arp")
offbeat = Pulse(duty=2, env=0x82, name="off-beat stab")
drums = Noise(taiko=(0x91, 0xF5), shime=(0x41, 0xC2), ka=(0x0A, 0x91))

BAR = 4
#        intro
CHORDS = ["Em", "Em", "F", "B",
          # riff
          "Em", "F Em", "Em", "Am B", "Em", "F Em", "Em", "F Em",
          # verse
          "Am", "Em", "F", "Em", "Am", "Em", "D", "B",
          # pre-chorus
          "C", "D", "Em D", "B",
          # chorus
          "C", "D", "Bm", "Em", "Am", "D", "B", "Em",
          # guitar
          "Em", "F Em", "Em", "F Em",
          # break
          "Am", "Em", "F", "B",
          # pre-chorus 2
          "C", "D", "Em D", "B",
          # last chorus (written in E minor, played a whole step up)
          "C", "D", "Bm", "Em", "Am", "D", "B", "Em",
          # outro (a whole step up)
          "Em", "F Em", "Em B", "Em"]
BARS = len(CHORDS)
assert BARS == 56
KEY_CHANGE = 44                          # from this bar on: 2 semitones up
UP2 = 2
TONES = {  # chord tones, low to high (written key), from octave 3
    "Em": ("E", "G", "B"), "F": ("F", "A", "C"), "B": ("B", "D#", "F#"),
    "Am": ("A", "C", "E"), "C": ("C", "E", "G"), "D": ("D", "F#", "A"),
    "Bm": ("B", "D", "F#"),
}
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B"]


def bar(n):
    return n * BAR


def name_of(midi):
    """songc pitch number -> pitch name (C2 = 0)."""
    return f"{NAMES[midi % 12]}{midi // 12 + 2}"


def shift(pitch, semis):
    return name_of(parse_pitch(pitch) + semis)


def halves(b):
    """The bar's chords, one per half bar."""
    cs = CHORDS[b].split()
    return cs if len(cs) == 2 else cs * 2


def key_of(b):
    return UP2 if b >= KEY_CHANGE else 0


def tones(chord, octave, b):
    """The chord's root, third and fifth from `octave`, in bar b's key."""
    root = parse_pitch(f"{TONES[chord][0]}{octave}")
    out = []
    for t in TONES[chord]:
        p = parse_pitch(f"{t}{octave}")
        while p < root:
            p += 12
        out.append(name_of(p + key_of(b)))
    return out


def section(b):
    s = "intro"
    for start, name in [(0, "intro"), (4, "riff"), (12, "verse"), (20, "pre"),
                        (24, "chorus"), (32, "guitar"), (36, "break"),
                        (40, "pre"), (44, "chorus"), (52, "outro")]:
        if b >= start:
            s = name
    return s


# --- Music: bass (pulse 1) --------------------------------------------------
b1 = song.track("pulse1", bass)
for b in range(BARS):
    sec = section(b)
    for h, chord in enumerate(halves(b)):
        r, _, f = tones(chord, 2, b)
        o = shift(r, 12)
        if b == BARS - 1:
            b1.notes(f"{r}/8 {r} {o} {r} {r}/2" if h == 0 else "")
        elif sec == "intro":
            b1.notes(f"{r}/2" if b < 2 else f"{r}/8 {r} {o} {r}")
        elif sec == "break":
            b1.notes(f"{r}/4. {r}/8 {f}/4 {o}/4" if h == 0 else f"{r}/2")
            if h == 0:
                break
        elif sec in ("riff", "guitar", "outro"):     # root 8ths, an octave kick
            b1.notes(f"{r}/8 {r} {r} {o}")
        elif sec == "verse":                         # punchy: quarter, 8ths
            b1.notes(f"{r}/4 {r}/8 {o}")
        elif sec == "pre":
            b1.notes(f"{r}/8*4")
        else:                                        # chorus: octaves
            b1.notes(f"{r}/8 {o} {r} {o}")

# --- Music: pulse 2 ----------------------------------------------------------
p2 = song.track("pulse2", chug)
for b in range(BARS):
    sec = section(b)
    if sec == "intro" and b < 2 or b == BARS - 1:
        p2.rest(BAR)
        continue
    for h, chord in enumerate(halves(b)):
        t1, t2, t3 = tones(chord, 4, b)
        lo = tones(chord, 3, b)[0]
        fifth = shift(lo, 7)
        if sec in ("riff", "guitar", "outro", "intro"):   # galloping chugs
            p2.use(chug)
            p2.notes(f"{lo}/16 {lo} {lo}/8 {fifth}/16 {fifth} {fifth}/8")
        elif sec == "verse":                         # koto 8th arpeggio
            p2.use(arp)
            p2.notes(f"{t1}/8 {t3} {t2} {t3}")
        elif sec == "pre":                           # rising 8ths
            p2.use(arp8)
            p2.notes(f"{t1}/8 {t2} {t3} {shift(t1, 12)}")
        elif sec == "chorus":                        # off-beat stabs
            p2.use(offbeat)
            p2.notes(f"r/8 {t2} r {t3}")
        else:                                        # break: slow koto
            p2.use(arp)
            p2.notes(f"{t1}/4 {t2}/8 {t3}")

# --- Music: drums -----------------------------------------------------------
GROOVE = "k/8 h s h k h s h"
CRASH = "c/8 h s h k h s h"
RIFF = "taiko/8 h s h k h s ka"
VERSE = "k/8 ka s ka k k s ka"
PRE = "k/8 h s h k k s h"
CHORUS = "taiko/8 o s o k o s o"
FILL = "k/8 h s h s/16 s taiko taiko shime shime s s"
BREAK = "taiko/4 ka/8 shime taiko/8 taiko ka/8 shime"
d = song.track("noise", drums)
for b in range(BARS):
    sec, first, last = section(b), section(b - 1) != section(b), section(b + 1) != section(b)
    if b < 2:
        d.notes("taiko/4 taiko/8 taiko taiko/4 ka/8 ka")
    elif b == 2:
        d.notes("taiko/8 ka taiko ka taiko taiko ka taiko")
    elif b == 3:
        d.notes("taiko/8 taiko s/16 s s s taiko/8 taiko s/16 s shime shime")
    elif sec == "break":
        d.notes(BREAK if b < 39 else "taiko/8 taiko ka ka shime/16 shime shime shime s s s s")
    elif b == 43:
        d.notes("s/16*16")
    elif b == BARS - 1:
        d.notes("c/2 taiko/4 c/4")
    elif sec == "outro" and b == BARS - 2:
        d.notes("k/8 h s h s/16 s taiko taiko s s s s")
    elif last and b not in (31, 51):
        d.notes(FILL)
    elif first or b % 4 == 0:
        d.notes(CRASH)
    elif sec in ("riff", "guitar", "outro"):
        d.notes(RIFF)
    elif sec == "verse":
        d.notes(VERSE)
    elif sec == "pre":
        d.notes(PRE)
    elif sec == "chorus":
        d.notes(CHORUS)
    else:
        d.notes(GROOVE)

# --- Chart -----------------------------------------------------------------
chart = song.chart
melody = song.part(tsugaru, name="melody")
LANES = {"L": "SELECT", "T": "START", "B": "B", "A": "A"}
# How NORMAL plays each melody note, by beat: (combo, voice, transpose); the
# chords' second notes (not in the part), by beat; and the button long
# notes. EASY and HARD start from these.
NORMAL_KEYS = {}
NORMAL_CHORDS = {}
BUTTON_HOLDS = []


def play(beat, text, voice=tsugaru, transpose=0):
    """Chart a phrase from `beat`. Tokens: `PITCH[/DUR]:LANE` (lane L T B A,
    or a combo like LEFT+B), `r[/DUR]` rests, a lane ending in `~` for a
    button long note, and `X:LANE&Y:LANE` for a two-button chord (Y has
    X's length). Each note plays its pitch on `voice`, transposed, for its
    length. The power-chord voice is moved an octave down by itself."""
    if voice is power:
        transpose += POWER_DOWN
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


def crash(b):
    chart.tap("UP", beat=bar(b), sound=drums("crash", beats=2))


# Intro (bars 0-3): the lead's first calls, then a run up the in scale.
play(bar(0), "E5/2:L B5/2:B")
play(bar(1), "C6/2:A B5/4:B F5/4:T")
play(bar(2), "F5/8:L A5:T C6:B F6:A E6:B C6:A A5/4:B")
play(bar(3), "D#6/4:A B5:B F#5/8:T A5:B B5/4:A")

# Riff (bars 4-11): the shamisen riff; the flat second (F) falls to E.
RIFF_1 = "E5/8:L F5:T A5:B B5:A C6:B B5:A A5/4:B"
RIFF_2 = "F5/8:L A5:T C6:B F6:A E6/4:A B5/4:B"
RIFF_3 = "E6/8:A D6:B B5:A A5:T B5:B A5:T F5:L A5:T"
RIFF_4A = "C6/8:A A5:B F5:T E5:L D#5/4:T B4/4:L"
RIFF_4B = "C6/8:B B5:A A5:B F5:T E5/2:L"
for b0, last in [(4, RIFF_4A), (8, RIFF_4B)]:
    play(bar(b0), RIFF_1)
    play(bar(b0 + 1), RIFF_2)
    play(bar(b0 + 2), RIFF_3)
    play(bar(b0 + 3), last)

# Verse (bars 12-19): Am Em F Em twice; a low call, then a high response.
play(bar(12), "A4/8:L C5:T E5/4:B D5/8:L C5:T A4/4:L")
play(bar(13), "B4/8:L E5:T G5/4:B F5/8:T E5:L B4/4:T")
play(bar(14), "C5/8:L F5:T A5/4:B G5/8:B F5:T C5:L A4:T")
play(bar(15), "B4/4.:L E5/8:T G5/4:B B5/4:A")
play(bar(16), "A5/4:B C6/8:A B5:B A5/4:T E5/8:L G5:T")
play(bar(17), "B5/8:B A5:T G5:B E5:L F5/4:T E5/4:L")
play(bar(18), "D5/8:L F#5:T A5:B D6:A C6:B A5:T F#5/4:L")
crash(19)
play(bar(19), "B5/2:B", transpose=12)                    # UP+B: an octave up
play(bar(19) + 2, "r/8 D#5:L F#5:T A5:B")

# Pre-chorus (bars 20-23): dotted quarters (3+3+2), then running 8ths.
PRE_1 = "E5/4.:L G5/4.:T C6/4:B"
PRE_2 = "F#5/4.:L A5/4.:T D6/4:B"
PRE_3 = "G5/8:L B5:T E6:A B5:B F#5:L A5:T D6:A A5:B"
PRE_4 = "D#6/8:A B5:B F#5:T B5:B D#6/4:A F#6/4:A"
play(bar(20), PRE_1)
play(bar(21), PRE_2)
play(bar(22), PRE_3)
play(bar(23), PRE_4)


def chorus(b0, transpose=0, power_from=None):
    """The chorus from bar b0; from bar `power_from` on, on the power-chord
    voice (under a RIGHT hold)."""
    phrases = [
        "E6/4.:A&C6:B D6/8:B E6/4:A G6/4:A",
        "F#6/4.:A&D6:B E6/8:A D6/4:B A5/4:T",
        "B5/8:T D6:B F#6/4:A E6/8:A D6:B B5/4:T",
        "E6/2:A&B5:B D6/8:B B5:T A5:L B5:T",
        "C6/4.:B&E6:A B5/8:B A5/4:T E6/4:A",
        "D6/4.:B&F#6:A E6/8:B F#6/4:A A6/4:A",
        "G6/8:A F#6:B E6:A D#6:B B5/4:T F#6/4:A",
        "E6/1:A~&B5:B",
    ]
    for i, text in enumerate(phrases):
        v = power if power_from is not None and b0 + i >= power_from else tsugaru
        play(bar(b0 + i), text, voice=v, transpose=transpose)


crash(24)
chorus(24)

# Guitar (bars 32-35): the riff on the power-chord voice.
chart.hold("RIGHT", beat=bar(32), beats=bar(4))          # SILENT shifter: power chord
play(bar(32), RIFF_1, voice=power)
play(bar(33), RIFF_2, voice=power)
play(bar(34), RIFF_3, voice=power)
play(bar(35), "C6/8:B B5:A A5:B F5:T E5/4:L r/4", voice=power)

# Break (bars 36-39): the fue over taiko.
chart.hold("LEFT", beat=bar(36), beats=bar(4))           # SILENT shifter: fue
play(bar(36), "A5/4.:T C6/8:B E6/2:A", voice=fue)
play(bar(37), "D6/8:A B5:B A5/4:T B5/2:B", voice=fue)
play(bar(38), "C6/4.:B A5/8:T F5/4:L A5/4:T", voice=fue)
play(bar(39), "D#6/4.:A C6/8:B B5/2:B", voice=fue)

# Pre-chorus 2 (bars 40-43) on the biwa, into the key change.
chart.hold("DOWN", beat=bar(40), beats=bar(4))           # SILENT shifter: biwa
play(bar(40), PRE_1, voice=biwa)
play(bar(41), PRE_2, voice=biwa)
play(bar(42), PRE_3, voice=biwa)
play(bar(43), "D#6/8:A B5:B F#5:T B5:B D#6/16:A F#6:B D#6:A B5:B F#6/4:A", voice=biwa)

# Last chorus (bars 44-51): a whole step up; the second half on the
# power-chord voice.
crash(44)
chart.hold("RIGHT", beat=bar(48), beats=bar(4))          # SILENT shifter: power chord
chorus(44, transpose=UP2, power_from=48)

# Outro (bars 52-55): the riff in F# minor, a stab, a last long note.
crash(52)
play(bar(52), RIFF_1, transpose=UP2)
play(bar(53), RIFF_2, transpose=UP2)
play(bar(54), "E6/8:A D6:B B5:A A5:T B5/4:B", transpose=UP2)
play(bar(54) + 3, "D#6/4:RIGHT+A", voice=stab, transpose=UP2)   # combination note
play(bar(55), "E6/1:A~&B5:B", transpose=UP2)


def add_button_holds(c):
    for start, button, pitch, beats, v, tr in BUTTON_HOLDS:
        c.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))


# --- EASY chart: the beats, plain buttons -----------------------------------
# The melody notes on the beats (no 8ths or 16ths, no chords), lanes by
# pitch, and every button long note. Every note keeps the sound NORMAL gives
# it on a plain button. The D-pad keeps the guitar's RIGHT hold, the break's
# LEFT hold and the last chorus's RIGHT hold.
easy = song.chart_for("easy", level=4)


def easy_lane(n):
    p = n.value
    if p < parse_pitch("E5"):
        return "SELECT"
    if p < parse_pitch("A5"):
        return "START"
    if p < parse_pitch("D6"):
        return "B"
    return "A"


for n in melody.note_list:
    combo, v, tr = NORMAL_KEYS[n.beat]
    keep = n.beat == int(n.beat)
    chart_note(easy, n, easy_lane(n) if keep else None, v, tr)
add_button_holds(easy)
easy.hold("RIGHT", beat=bar(32), beats=bar(4))
easy.hold("LEFT", beat=bar(36), beats=bar(4))
easy.hold("RIGHT", beat=bar(48), beats=bar(4))

# --- HARD chart: NORMAL plus more D-pad, chords and grace notes --------------
hard = song.chart_for("hard", level=10)
SHIFT_VOICE = {"LEFT": (fue, 0), "RIGHT": (power, POWER_DOWN), "DOWN": (biwa, 0)}
HARD_HOLDS = [(9, 1, "RIGHT"), (13, 1, "LEFT"), (15, 1, "DOWN"),   # (bar, bars, dir)
              (17, 1, "RIGHT"), (22, 1, "RIGHT"), (26, 1, "DOWN"),
              (29, 1, "LEFT"), (45, 1, "LEFT"), (46, 1, "DOWN")]
HARD_LIFTS = [bar(12), bar(14), bar(18)]  # silent UP tap: the note an octave higher
HARD_COMBOS = {bar(20) + 3: ("LEFT+B", stab), bar(21) + 3: ("RIGHT+B", stab)}
HARD_CHORDS = {  # beat: a chord's second note that NORMAL doesn't have (pitch, button)
    bar(5) + 2: ("B5", "B"), bar(9) + 2: ("B5", "B"),
    bar(6): ("B5", "B"), bar(10): ("B5", "B"),
    bar(14) + 1: ("C6", "A"), bar(15) + 3: ("G5", "B"), bar(16): ("E6", "A"),
    bar(22) + 1: ("B5", "B"), bar(22) + 3: ("A5", "B"),
    bar(23) + 2: ("B5", "B"), bar(23) + 3: ("D#6", "B"),
    bar(36) + 2: ("C6", "B"), bar(37) + 2: ("E6", "A"), bar(39) + 2: ("D#6", "A"),
    bar(4) + 3: ("E6", "A"), bar(8) + 3: ("E6", "A"), bar(52) + 3: ("E6", "A"),
    bar(6) + 1: ("G5", "B"), bar(10) + 1: ("G5", "B"),
    bar(12) + 1: ("A5", "A"), bar(13) + 1: ("B5", "A"), bar(17): ("E6", "A"),
}
for b0 in (24, 44):                       # both choruses
    HARD_CHORDS.update({
        bar(b0) + 2: ("C6", "B"), bar(b0) + 3: ("E6", "B"),
        bar(b0 + 2) + 1: ("D6", "B"), bar(b0 + 5) + 3: ("F#6", "B"),
        bar(b0 + 6) + 3: ("D#6", "B"),
    })
# beat of a melody 8th: a 16th grace note after it (pitch, button)
HARD_GRACES = {
    bar(4) + 1.5: ("A5", "B"), bar(8) + 1.5: ("A5", "B"), bar(52) + 1.5: ("A5", "B"),
    bar(6) + 0.5: ("C6", "A"), bar(10) + 0.5: ("C6", "A"),
    bar(22) + 0.5: ("D6", "B"), bar(42) + 0.5: ("D6", "B"),
    bar(26) + 0.5: ("E6", "A"), bar(46) + 0.5: ("E6", "A"),
    bar(30) + 0.5: ("G6", "A"),
}


def hard_keys(n):
    """(combo, voice, transpose) of melody note `n` on HARD."""
    combo, v, tr = NORMAL_KEYS[n.beat]
    for start, bars, direction in HARD_HOLDS:
        if bar(start) <= n.beat < bar(start + bars):
            base = tr - (POWER_DOWN if v is power else 0)
            v, down = SHIFT_VOICE[direction]
            tr = base + down
    if n.beat in HARD_COMBOS:
        combo, v = HARD_COMBOS[n.beat]
        tr = key_of(int(n.beat // BAR))
    if n.beat in HARD_LIFTS:
        tr += 12
    return combo, v, tr


for n in melody.note_list:
    combo, v, tr = hard_keys(n)
    chart_note(hard, n, combo, v, tr)
    if n.beat in NORMAL_CHORDS:
        c, pitch, beats, _, _ = NORMAL_CHORDS[n.beat]
        hard.note(c, n.beat, v(pitch + tr, beats=beats))
    if n.beat in HARD_CHORDS:
        pitch, c = HARD_CHORDS[n.beat]
        hard.note(c, n.beat, v(parse_pitch(pitch) + tr, beats=n.beats))
    if n.beat in HARD_GRACES:
        pitch, c = HARD_GRACES[n.beat]
        hard.note(c, n.beat + 0.25, v(parse_pitch(pitch) + tr, beats=0.25))
for start, button, pitch, beats, v, tr in BUTTON_HOLDS:
    hard.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))
    if start in NORMAL_CHORDS:
        c, hp, hb, hv, htr = NORMAL_CHORDS[start]
        hard.note(c, start, hv(hp + htr, beats=hb))
for h in chart.holds:                                     # NORMAL's D-pad holds
    if not h.dir & BUTTONS:
        hard.hold(h.dir, beat=h.beat, beats=h.beats, sound=h.sound)
for start, bars, direction in HARD_HOLDS:
    hard.hold(direction, beat=bar(start), beats=bar(bars))   # SILENT shifters
for t in chart.notes:                                     # NORMAL's D-pad taps
    if not t.combo & BUTTONS:
        hard.tap(t.combo, beat=t.beat, sound=t.sound)
for b in HARD_LIFTS:
    hard.tap("UP", beat=b)                                # silent
