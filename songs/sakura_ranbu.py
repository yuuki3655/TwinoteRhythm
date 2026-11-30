"""Sakura Ranbu (桜乱舞): an up-tempo Japanese rock song (wa-rock) in D minor
at 164 BPM, 52 bars (~76 s), with a whole-step key change (E minor) for the
last chorus.

The player plays the lead on the wave channel, with voices drawn as wave
patterns instead of square waves:

    shamisen    a bright, buzzing saw (the strings' sawari): the lead
    shakuhachi  a soft, slightly lopsided sine, half volume: LEFT held
    power chord partials 2, 3 and 4 of the note (octave, fifth, octave)
                clipped like a distorted guitar, so one channel sounds a
                power chord rooted on the missing fundamental: RIGHT held.
                It plays the melody an octave down, so the chord sits in
                the lead's register.

The melody leans on the Japanese in scale (miyako-bushi): the flat second
(Eb) falling to D in the hook, over a rock progression.

    bars  0-3   intro       the hook, slowed down, over taiko
    bars  4-7   hook        Dm | Bb C | Dm | Gm A: the shamisen riff
    bars  8-15  verse       Dm C Bb A (twice): low call, high response
    bars 16-19  pre-chorus  Bb C Dm A: a climb around a pedal note
    bars 20-27  chorus      Bb C Am Dm | Bb C Gm A Dm: chords on the
                            downbeats, a long D6 to land
    bars 28-31  guitar      the hook on the power-chord voice (RIGHT hold)
    bars 32-35  break       the shakuhachi (LEFT hold) over taiko
    bars 36-39  pre-chorus  again, a snare roll into the key change
    bars 40-47  last chorus a whole step up; its second half on the
                            power-chord voice (RIGHT hold)
    bars 48-51  outro       the hook in E minor, a last long note

The GB plays a pulse-1 rock bass, pulse 2 (palm-muted chugs, koto-like
arpeggios, off-beat stabs) and noise drums with a taiko and a rim click.
LEFT+B / RIGHT+A are koto stabs on pulse 2.

The scene (songs/scenes/sakura_ranbu.asm, art drawn by
songs/scenes/sakura_ranbu/make_art.py) is a custom one: a crimson night
with a full moon, a five-storied pagoda and a cherry tree in bloom; petals
fall faster and thicker as the song builds, every hit blows a gust, the
moon turns red for the guitar and the sky goes indigo for the break.

Charts: NORMAL (level 7) is the above. EASY (level 3) plays the notes on
the beats, lanes by pitch, no chords; every note keeps NORMAL's sound on a
plain button, and the D-pad keeps the guitar and break holds and the last
chorus's RIGHT hold. HARD (level 9) is NORMAL plus shifter holds in the
verse, pre-choruses and chorus, more chords, silent UP taps that lift some
downbeats an octave, and more stabs.
"""
import re

from songc import Noise, Pulse, Song, Wave
from songc.chart import BUTTONS
from songc.pitch import parse_pitch

song = Song(name="SakuraRanbu", title="SAKURA RANBU", album="WA NO OTO", bpm=164, level=7)

# --- Voices ---------------------------------------------------------------
# Wave patterns: 32 samples, 0-15.
# Shamisen: a falling saw with a sharp front and ripples all the way down
# (strong upper partials, like the buzz of the shamisen's sawari).
SHAMISEN = [8, 15, 14, 11, 12, 13, 10, 11, 10, 8, 10, 9, 7, 9, 8, 6,
            8, 7, 5, 7, 6, 4, 6, 5, 3, 5, 4, 2, 4, 3, 1, 0]
# Shakuhachi: a sine with a little second partial, so it is breathier and
# lopsided rather than pure.
SHAKUHACHI = [10, 12, 13, 14, 15, 15, 15, 15, 14, 14, 14, 14, 14, 13, 13, 11,
              10, 8, 6, 5, 3, 2, 1, 0, 0, 0, 0, 1, 2, 4, 5, 8]
# Power chord: partials 2, 3, 4 (and a bit of 1 and 6), hard clipped.
POWER = [10, 15, 15, 15, 15, 11, 8, 6, 5, 5, 7, 10, 10, 6, 2, 2,
         5, 9, 11, 10, 9, 10, 12, 13, 10, 6, 2, 0, 0, 0, 0, 0]

sham = Wave(pattern=SHAMISEN, volume=1, name="shamisen")        # player
shaku = Wave(pattern=SHAKUHACHI, volume=1, name="shakuhachi")   # LEFT held
power = Wave(pattern=POWER, volume=1, name="power chord")       # RIGHT held
POWER_DOWN = -12                     # the power-chord voice plays an octave down
koto = Pulse(duty=2, env=0xF2, channel="pulse2", name="koto stab")   # LEFT+B / RIGHT+A
bass = Pulse(duty=1, env=0xB2, name="bass")                     # pulse 1
chug = Pulse(duty=3, env=0x91, name="chug")                     # pulse 2
arp = Pulse(duty=2, env=0x53, name="koto arp")
arp16 = Pulse(duty=1, env=0x52, name="arp")
offbeat = Pulse(duty=2, env=0x82, name="off-beat stab")
drums = Noise(taiko=(0x81, 0xF4), ka=(0x02, 0x91))

BAR = 4
#        intro                       hook
CHORDS = ["Dm", "Bb C", "Dm", "Gm A", "Dm", "Bb C", "Dm", "Gm A",
          # verse
          "Dm", "C", "Bb", "A", "Dm", "C", "Bb", "A",
          # pre-chorus
          "Bb", "C", "Dm", "A",
          # chorus
          "Bb", "C", "Am", "Dm", "Bb", "C", "Gm A", "Dm",
          # guitar
          "Dm", "Bb C", "Dm", "Gm A",
          # break
          "Bb", "C", "A", "Dm",
          # pre-chorus 2
          "Bb", "C", "Dm", "A",
          # last chorus (written in D minor, played a whole step up)
          "Bb", "C", "Am", "Dm", "Bb", "C", "Gm A", "Dm",
          # outro (a whole step up)
          "Dm", "Bb C", "Dm", "Dm"]
BARS = len(CHORDS)
assert BARS == 52
KEY_CHANGE = 40                          # from this bar on: 2 semitones up
UP2 = 2
TONES = {  # chord tones, low to high (written key), from octave 3
    "Dm": ("D", "F", "A"), "C": ("C", "E", "G"), "Bb": ("Bb", "D", "F"),
    "A": ("A", "C#", "E"), "Am": ("A", "C", "E"), "Gm": ("G", "Bb", "D"),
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
    for start, name in [(0, "intro"), (4, "hook"), (8, "verse"), (16, "pre"),
                        (20, "chorus"), (28, "guitar"), (32, "break"),
                        (36, "pre"), (40, "chorus"), (48, "outro")]:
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
            b1.notes(f"{r}/2" if h == 0 else "r/2")
        elif sec == "intro":
            b1.notes(f"{r}/2" if b < 2 else f"{r}/8*4")
        elif sec == "break":
            b1.notes(f"{r}/4. {r}/8 {f}/4 {o}/4" if h == 0 else f"{r}/2")
            if h == 0:
                break
        elif sec in ("hook", "guitar", "outro"):
            b1.notes(f"{r}/8 {r} {o} {r}")
        elif sec == "pre":
            b1.notes(f"{r}/8*4")
        elif sec == "chorus":
            b1.notes(f"{r}/8 {o} {r} {o}")
        else:                                       # verse: a driving gallop
            b1.notes(f"{r}/8 {r}/16 {r} {o}/8 {r}")

# --- Music: pulse 2 ----------------------------------------------------------
p2 = song.track("pulse2", chug)
for b in range(BARS):
    sec = section(b)
    if sec == "intro" or b == BARS - 1:
        p2.rest(BAR)
        continue
    for h, chord in enumerate(halves(b)):
        t1, t2, t3 = tones(chord, 4, b)
        lo = tones(chord, 3, b)[0]
        if sec in ("hook", "guitar", "outro"):       # palm-muted chugs
            p2.use(chug)
            p2.notes(f"{lo}/8 {lo} {shift(lo, 7)} {lo}")
        elif sec == "verse":                         # koto 8th arpeggio
            p2.use(arp)
            p2.notes(f"{t1}/8 {t2} {t3} {t2}")
        elif sec == "pre":                           # rising 16ths
            p2.use(arp16)
            p2.notes(f"{t1}/16 {t2} {t3} {shift(t1, 12)} " * 2)
        elif sec == "chorus":                        # off-beat stabs
            p2.use(offbeat)
            p2.notes(f"r/8 {t3} r {t2}")
        else:                                        # break: slow koto
            p2.use(arp)
            p2.notes(f"{t1}/4 {t3}")

# --- Music: drums -----------------------------------------------------------
GROOVE = "k/8 h s h k k s h"
CRASH = "c/8 h s h k k s h"
FILL = "k/8 h s h s/16 s t t t t s s"
DRIVE = "k/8 o s o k o s o"
GALLOP = "k/8 h/16 h s/8 h k h/16 h s/8 h"
TAIKO = "taiko/4 ka/8 taiko taiko/4 ka/4"
d = song.track("noise", drums)
for b in range(BARS):
    sec, first, last = section(b), section(b - 1) != section(b), section(b + 1) != section(b)
    if b < 2:
        d.notes("taiko/4 taiko taiko/8 taiko taiko/4")
    elif b == 2:
        d.notes("taiko/8 ka taiko ka taiko taiko ka ka")
    elif b == 3:
        d.notes("taiko/8 taiko s/16 s s s s/8 s s/16 s s s")
    elif sec == "break":
        d.notes(TAIKO if b < 35 else "taiko/8 taiko ka ka s/16 s s s s s s s")
    elif b == 39:
        d.notes("s/16*16")
    elif b == BARS - 1:
        d.notes("c/2 r/2")
    elif sec == "outro" and b == BARS - 2:
        d.notes("k/8 h s h s/16 s s s s s s s")
    elif last and b != 27 and b != 47:
        d.notes(FILL)
    elif first or b % 4 == 0:
        d.notes(CRASH)
    elif sec == "verse":
        d.notes(GALLOP)
    elif sec == "chorus":
        d.notes(DRIVE)
    else:
        d.notes(GROOVE)

# --- Chart -----------------------------------------------------------------
chart = song.chart
melody = song.part(sham, name="melody")
LANES = {"L": "SELECT", "T": "START", "B": "B", "A": "A"}
# How NORMAL plays each melody note, by beat: (combo, voice, transpose); the
# chords' second notes (not in the part), by beat; and the button long
# notes. EASY and HARD start from these.
NORMAL_KEYS = {}
NORMAL_CHORDS = {}
BUTTON_HOLDS = []


def play(beat, text, voice=sham, transpose=0):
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


# Intro (bars 0-3): the hook slowed down, one lane at a time.
play(bar(0), "D5/4:L r/4 A5/4:B r/4")
play(bar(1), "Bb5/4:B r/4 C6/4:A r/4")
play(bar(2), "D6/4:A C6/4:B A5/4:T G5/4:L")
play(bar(3), "G5/8:B Eb5:T r/4 D5/2:L")

# Hook (bars 4-7): the shamisen riff; the flat second (Eb) falls to D.
HOOK_1 = "D5/8:L Eb5:T G5:B A5:A Bb5:B A5:A G5/4:B"
HOOK_2 = "F5/8:L G5:T A5:B C6:A D6/4:A C6/8:B A5:T"
HOOK_3 = "D5/8:L Eb5:T G5:B A5:A Bb5:B C6:A D6/4:A"
HOOK_4 = "C6/8:A G5:B Eb5:T r D5/2:L"
play(bar(4), HOOK_1)
play(bar(5), HOOK_2)
play(bar(6), HOOK_3)
play(bar(7), HOOK_4)

# Verse (bars 8-15): Dm C Bb A twice; a low call, then a high response.
play(bar(8), "A4/4:L D5/8:T F5:B E5/4:T D5/8:L r")
play(bar(9), "C5/8:L E5:T G5/4:B E5/8:T D5:L r/4")
play(bar(10), "D5/8:L F5:T Bb5/4:B A5/8:B G5:T F5/4:L")
play(bar(11), "E5/4.:T C#5/8:L E5:T G5:B A5/4:A")
play(bar(12), "A5/4:B D6/8:A C6:B A5/4:B G5/8:T F5:L")
play(bar(13), "E5/8:T G5:B C6/4:A A5/8:B G5:T E5/4:L")
play(bar(14), "D5/8:L F5:T Bb5/4:B D6/8:A C6:B Bb5/4:B")
chart.tap("UP", beat=bar(15), sound=drums("crash", beats=2))
play(bar(15), "A5/2:B", transpose=12)                    # UP+B: an octave up
play(bar(15) + 2, "r/8 C#5:L E5:T G5:B")

# Pre-chorus (bars 16-19): a climb around a pedal note.
PRE_1 = "D5/8:L F5:T Bb5:B F5:T D6:A F5:T Bb5:B F5:T"
PRE_2 = "E5/8:L G5:T C6:B G5:T E6:A G5:T C6:B G5:T"
PRE_3 = "F5/8:L A5:T D6:B A5:T F6:A A5:T D6:B A5:B"
PRE_4 = "A5/8:T C#6:B E6:A C#6:B A5:T C#6:B E6/4:A"
play(bar(16), PRE_1)
play(bar(17), PRE_2)
play(bar(18), PRE_3)
play(bar(19), PRE_4)


def chorus(b0, transpose=0, power_from=None):
    """The chorus from bar b0; from bar `power_from` on, on the power-chord
    voice (under a RIGHT hold)."""
    phrases = [
        "D6/4.:B&F6:A C6/8:T D6:B F6:A D6/4:B",
        "E6/4.:A&C6:B D6/8:B C6/4:T G5/4:L",
        "A5/8:L C6:T E6/4:A D6/8:B C6:T A5/4:L",
        "D6/2:B&F6:A F5/8:L G5:T A5:B C6:A",
        "D6/4.:B&F6:A C6/8:T D6:B F6:A G6/4:A",
        "F6/4.:A&D6:B E6/8:A C6/4:T G5/4:L",
        "Bb5/4:B A5:T G5/8:L A5:T C#6/4:B",
        "D6/1:A~&A5:B",
    ]
    for i, text in enumerate(phrases):
        v = power if power_from is not None and b0 + i >= power_from else sham
        play(bar(b0 + i), text, voice=v, transpose=transpose)


chart.tap("UP", beat=bar(20), sound=drums("crash", beats=2))
chorus(20)

# Guitar (bars 28-31): the hook on the power-chord voice.
chart.hold("RIGHT", beat=bar(28), beats=bar(4))          # SILENT shifter: power chord
play(bar(28), HOOK_1, voice=power)
play(bar(29), HOOK_2, voice=power)
play(bar(30), HOOK_3, voice=power)
play(bar(31), "C6/8:A G5:B Eb5:T r D5/4:L r/4", voice=power)

# Break (bars 32-35): the shakuhachi over taiko.
chart.hold("LEFT", beat=bar(32), beats=bar(4))           # SILENT shifter: shakuhachi
play(bar(32), "D5/4.:L F5/8:T Bb5/2:B", voice=shaku)
play(bar(33), "A5/4.:B G5/8:T E5/2:L", voice=shaku)
play(bar(34), "C#5/4.:L E5/8:T A5/4:B G5/8:T F5:L", voice=shaku)
play(bar(35), "E5/4.:T F5/8:B D5/2:L", voice=shaku)

# Pre-chorus 2 (bars 36-39), into the key change.
play(bar(36), PRE_1)
play(bar(37), PRE_2)
play(bar(38), PRE_3)
play(bar(39), "A5/8:T C#6:B E6:A C#6:B A5/16:T C#6:B E6:A C#6:B E6/4:A")

# Last chorus (bars 40-47): a whole step up; the second half on the
# power-chord voice.
chart.tap("UP", beat=bar(40), sound=drums("crash", beats=2))
chart.hold("RIGHT", beat=bar(44), beats=bar(4))          # SILENT shifter: power chord
chorus(40, transpose=UP2, power_from=44)

# Outro (bars 48-51): the hook in E minor, a last long note.
chart.tap("UP", beat=bar(48), sound=drums("crash", beats=2))
play(bar(48), HOOK_1, transpose=UP2)
play(bar(49), HOOK_2, transpose=UP2)
play(bar(50), "D5/8:L Eb5:T G5:B A5:A Bb5/4:B", transpose=UP2)
play(bar(50) + 3, "C6/4:RIGHT+A", voice=koto, transpose=UP2)   # combination note
play(bar(51), "D6/1:A~&A5:B", transpose=UP2)


def add_button_holds(c):
    for start, button, pitch, beats, v, tr in BUTTON_HOLDS:
        c.hold(button, beat=start, beats=beats, sound=v(pitch + tr, beats=beats))


# --- EASY chart: the beats, plain buttons -----------------------------------
# The melody notes on the beats (no 8ths or 16ths, no chords), lanes by
# pitch, and every button long note. Every note keeps the sound NORMAL gives
# it on a plain button. The D-pad keeps the guitar's RIGHT hold, the break's
# LEFT hold and the last chorus's RIGHT hold.
easy = song.chart_for("easy", level=3)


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
easy.hold("RIGHT", beat=bar(28), beats=bar(4))
easy.hold("LEFT", beat=bar(32), beats=bar(4))
easy.hold("RIGHT", beat=bar(44), beats=bar(4))

# --- HARD chart: NORMAL plus more D-pad and chords --------------------------
hard = song.chart_for("hard", level=9)
SHIFT_VOICE = {"LEFT": (shaku, 0), "RIGHT": (power, POWER_DOWN)}
HARD_HOLDS = [(9, 1, "LEFT"), (11, 1, "RIGHT"), (13, 1, "LEFT"),   # (bar, bars, dir)
              (18, 1, "RIGHT"), (22, 2, "LEFT"), (26, 1, "RIGHT"),
              (37, 1, "LEFT"), (42, 2, "LEFT")]
HARD_LIFTS = [bar(12), bar(14), bar(41)]  # silent UP tap: the note an octave higher
HARD_COMBOS = {bar(10) + 3: ("LEFT+B", koto), bar(17) + 3.5: ("RIGHT+A", koto)}
HARD_CHORDS = {  # beat: a chord's second note that NORMAL doesn't have (pitch, button)
    bar(5) + 2: ("A5", "B"), bar(7) + 2: ("F5", "START"),
    bar(8): ("D5", "START"), bar(12): ("D6", "A"),
    bar(16) + 2: ("Bb5", "B"), bar(17) + 2: ("C6", "B"), bar(18) + 2: ("D6", "B"),
    bar(36) + 2: ("Bb5", "B"), bar(37) + 2: ("C6", "B"), bar(38) + 2: ("D6", "B"),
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
