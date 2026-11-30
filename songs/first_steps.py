"""First Steps: 4 bars in C major (C, Am, F, G) at 120 BPM, played 4 times.

The player plays the lead melody: lower notes on SELECT/START, higher notes
on B/A. The GB plays the bass (pulse 2) and the drums (noise).

Per 4-bar phrase:
  bar 1  C   lead on pulse 1; 2nd and 4th time a RIGHT hold: the lead plays
             on the wave voice while it is held
  bar 2  Am  UP hold: the lead plays an octave higher while it is held
  bar 3  F   RIGHT tap switches the lead to the wave voice; an UP tap plays
             the note under it an octave higher (with a crash)
  bar 4  G   DOWN hold: an octave lower; LEFT+B switches back to pulse

The D-pad is a shifter: on its own it is silent (SILENT, the default for taps
and holds) unless the chart gives it a sound, as every tap and hold here does.

Charts: NORMAL (level 3) is the above. EASY (level 1) is buttons only, in
the same lanes: the first two phrases on beats 1 and 3, the last two on
every beat, no 8th notes. Its notes keep the sounds NORMAL's D-pad gives
them (wave voice, octave up/down) on plain buttons.
"""
from songc import SILENT, Noise, Pulse, Song, Wave, WAVE_TRIANGLE

song = Song(name="FirstSteps", title="FIRST STEPS", album="WARM UP", bpm=120, level=3)

lead = Pulse(duty=2, env=0xF3, name="lead")      # player sounds on pulse 1
wave = Wave(pattern=WAVE_TRIANGLE, volume=1, name="wave lead")
bass = Pulse(duty=1, env=0xA2, name="bass")
drums = Noise()

REPEATS = 4
PHRASE = 16  # beats (4 bars of 4/4)

# --- The melody: not in the music, the player plays it -------------------
melody = song.part(lead, name="melody")
with melody.repeat(REPEATS):
    melody.notes("C5/4 E5 G5 E5 |"            # bar 1 (C)
                 " A5 G5/8 E5 C6/4 A5 |"      # bar 2 (Am)
                 " F5 A5 C6 A5 |"             # bar 3 (F)
                 " G5 B5/8 A5 G5/4 D5")       # bar 4 (G)

# --- Music ------------------------------------------------------------------
b = song.track("pulse2", bass)
with b.repeat(REPEATS):
    b.notes("C3/8 C4 C3 C4 C3 C4 C3 C4 |"
            " A2 A3 A2 A3 A2 A3 A2 A3 |"
            " F2 F3 F2 F3 F2 F3 F2 F3 |"
            " G2 G3 G2 G3 G2 G3 B2/4")

d = song.track("noise", drums)
with d.repeat(REPEATS):
    d.pattern("k/8 h s h k k s h", repeat=3)
    d.notes("k/8 h s h s/16 s s s c/4")

# --- Chart ----------------------------------------------------------------
LANES = {"C5": "SELECT", "D5": "SELECT", "E5": "START", "F5": "START",
         "G5": "B", "A5": "B", "B5": "A", "C6": "A"}
chart = song.chart

# Free presses of the voice-switch taps play a sample of the voice.
song.keysounds.at(beat=0).set("LEFT", lead("C5")).set("RIGHT", wave("C5"))

for rep in range(REPEATS):
    at = rep * PHRASE
    if rep % 2 == 0:
        # bar 1: plain lead
        chart.from_track(melody, LANES, start=at, end=at + 4)
    else:
        # bar 1: RIGHT hold = the wave voice (songc adds RIGHT to these combos).
        # A crash marks the phrase (without a sound the hold would be SILENT).
        chart.hold("RIGHT", beat=at, beats=4, sound=SILENT)  # the D-pad is a shifter: silent
        chart.from_track(melody, LANES, start=at, end=at + 4, voice=wave)
    # bar 2: UP hold = one octave up (songc adds the held UP to these combos).
    # Holds start together with a note, so their own sound is a drum.
    chart.hold("UP", beat=at + 4, beats=4, sound=drums("open", beats=1))
    chart.from_track(melody, LANES, start=at + 4, end=at + 8, transpose=12)
    # bar 3: RIGHT tap plays the first note on the wave voice and keeps it
    # (through from_track, so the melody's F5 counts as played: no auto note)
    chart.from_track(melody, {"F5": "RIGHT"}, start=at + 8, end=at + 9, voice=wave)
    chart.from_track(melody, LANES, start=at + 9, end=at + 10, voice=wave)
    # UP tap: crash, and the note under it an octave higher
    chart.tap("UP", beat=at + 10, sound=drums("crash", beats=2))
    chart.from_track(melody, LANES, start=at + 10, end=at + 11, voice=wave, transpose=12)
    chart.from_track(melody, LANES, start=at + 11, end=at + 12, voice=wave)
    # bar 4: DOWN hold = one octave down; LEFT+B switches back to pulse
    chart.hold("DOWN", beat=at + 12, beats=4, sound=drums("tom", beats=1))
    chart.from_track(melody, LANES, start=at + 12, end=at + 14, voice=wave, transpose=-12)
    chart.from_track(melody, LANES, start=at + 14, end=at + 15, transpose=-12, dpad="LEFT")
    chart.from_track(melody, LANES, start=at + 15, end=at + 16, transpose=-12)

# --- EASY chart: buttons only ---------------------------------------------
# The same lanes, no D-pad: every note keeps the sound NORMAL's D-pad gives it
# (wave voice, octave up, octave down), on a plain button. The first two
# phrases play beats 1 and 3, the last two every beat; the 8th-note pairs
# are left out.
easy = song.chart_for("easy", level=1)


def phrase_sounds(rep):
    """(start, end, voice, transpose) spans of a phrase: what NORMAL's holds
    and taps make its notes sound like."""
    at = rep * PHRASE
    return [(at, at + 4, lead if rep % 2 == 0 else wave, 0),   # RIGHT hold on reps 2, 4
            (at + 4, at + 8, lead, 12),                        # UP hold
            (at + 8, at + 10, wave, 0),                        # RIGHT tap: wave
            (at + 10, at + 11, wave, 12),                      # UP tap
            (at + 11, at + 12, wave, 0),
            (at + 12, at + 14, wave, -12),                     # DOWN hold
            (at + 14, at + 16, lead, -12)]                     # LEFT+B: pulse again


def easy_lane(rep):
    def lane(n):
        beat = n.beat - rep * PHRASE
        if beat % 1 or (rep < 2 and beat % 2):
            return None                     # 8th notes; beats 2 and 4 at first
        return LANES[n.name]
    return lane


for rep in range(REPEATS):
    for s, e, v, tr in phrase_sounds(rep):
        easy.from_track(melody, easy_lane(rep), start=s, end=e, voice=v, transpose=tr)
