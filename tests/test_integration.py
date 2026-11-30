"""End to end: songc's First Steps, played through the joypad, judged by the
playfield, voiced by the audio driver."""
import re
import wave

import numpy as np

from conftest import ROOT

PAD = {"PAD_A": "A", "PAD_B": "B", "PAD_SELECT": "SELECT", "PAD_START": "START",
       "PAD_RIGHT": "RIGHT", "PAD_LEFT": "LEFT", "PAD_UP": "UP", "PAD_DOWN": "DOWN"}
DPAD = {"UP", "DOWN", "LEFT", "RIGHT"}


def load_chart(path=ROOT / "build" / "songs" / "first_steps.asm"):
    """The NORMAL chart (the one the song plays by default)."""
    notes, holds = [], []
    lines = path.read_text().splitlines()
    for line in lines[lines.index("FirstSteps_Chart:") + 1:]:
        if line.strip().startswith("chart_end"):
            break
        if m := re.match(r"\s*chart_note (\d+), ([^,]+), (\w+)", line):
            notes.append((int(m[1]), {PAD[p.strip()] for p in m[2].split("|")}))
        elif m := re.match(r"\s*chart_hold (\d+), (\d+), (\w+), (\w+)", line):
            holds.append((int(m[1]), int(m[2]), PAD[m[3]]))
    return notes, holds


def autoplay(emu, notes, holds, end, wav_path=None):
    """Press exactly what the chart asks for, on time. A press made while
    wSongFrame = n is judged at frame n + 1."""
    by_frame = {}
    for f, keys in notes:
        by_frame.setdefault(f, set()).update(keys)
    held, chunks, last_t = set(), [], -1
    while True:
        n = emu.read16("wSongFrame")
        if n != 0xFFFF and n >= end:
            break
        t = (n + 1) & 0xFFFF
        # notes from frames we skipped over (e.g. frame 0 while the song was
        # being started) are pressed now; 1-2 frames late is still Great
        want = set()
        for f in range(last_t + 1, t + 1):
            want |= by_frame.get(f, set())
        last_t = t
        want |= {d for s, e, d in holds if s <= t < e}  # end frame = released
        # keep D-pad directions of a button combo held until the frame after
        want |= {k for k in held if k in DPAD and any(
            k in keys for f, keys in notes if f == t - 1 and keys - DPAD)}
        emu.release(*(held - want))
        emu.hold(*(want - held))
        held = want
        emu.run(1)
        if wav_path:
            chunks.append(emu.sound())
    emu.release(*held)
    if wav_path:
        pcm = (np.concatenate(chunks).astype(np.int16) * 200).astype("<i2")
        with wave.open(str(wav_path), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(emu.pb.sound.sample_rate)
            w.writeframes(pcm.tobytes())


def restart(emu, name):
    """Start a song; returns once it has started (see Emu.start_song)."""
    emu.start_song(name, settle=0)


def test_first_steps_perfect_play(emu):
    notes, holds = load_chart()
    assert len(notes) > 50 and len(holds) >= 2
    restart(emu, "FirstSteps")
    autoplay(emu, notes, holds, end=max(f for f, _ in notes) + 30,
             wav_path=ROOT / "build" / "first_steps_integration.wav")
    great, good, bad, miss = (emu.read16("wJudgeCounts", 2 * i) for i in range(4))
    assert (bad, miss) == (0, 0)
    assert great + good == len(notes) + len(holds)
    assert emu.read16("wHoldsCompleted") == len(holds)
    # every note and hold head asked the audio driver for its sound
    assert emu.read("wSoundRequests") >= len(notes)
    emu.screenshot(ROOT / "build" / "first_steps_end.png")
