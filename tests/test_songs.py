"""Every songc score (songs/*.py) can be played perfectly through the joypad,
from the first note to the results screen, and its perfect play sounds like
music (not silent, no channel stuck, sensible loudness).

The chart is read back from songc's output (build/songs/<stem>.asm), so the
test checks exactly what is in the ROM. A perfect play also writes
build/<stem>_play.wav.

The songs of each expansion (Makefile EXPANSIONS) get the same tests on that
expansion's ROM, read back from build/<name>/songs/<stem>.asm. `make test`
builds that ROM first and passes the names in EXPANSION_NAMES; an expansion
built earlier but not listed there is not tested.
"""
import os
import pathlib
import re
import wave

import numpy as np
import pytest

from conftest import BOOT_FRAMES, ROOT, STATE_MENU, STATE_PLAY, STATE_RESULTS, Emu, expansion_rom
from test_play import GREAT, press_at, run_to, start, state

PAD = {"PAD_A": "A", "PAD_B": "B", "PAD_SELECT": "SELECT", "PAD_START": "START",
       "PAD_RIGHT": "RIGHT", "PAD_LEFT": "LEFT", "PAD_UP": "UP", "PAD_DOWN": "DOWN"}
DPAD = {"UP", "DOWN", "LEFT", "RIGHT"}
SMALL_BUTTONS = {"SELECT", "START"}
JACK_MIN_FRAMES = 14        # same small button twice: at least ~0.23 s apart

SCORES = sorted((ROOT / "songs").glob("*.py"))
SONGS_DIR = ROOT / "build" / "songs"
# build/<name>/songs of every expansion in EXPANSION_NAMES whose ROM is built
EXPANSION_SONGS_DIRS = [ROOT / "build" / name / "songs"
                        for name in sorted(os.environ.get("EXPANSION_NAMES", "").split())
                        if expansion_rom(name).exists()]
# Chart labels (songc): <Name>_Chart (NORMAL), <Name>_ChartEasy, <Name>_ChartHard
DIFFS = {"easy": "Easy", "normal": "", "hard": "Hard"}
DIFF_IDS = {"easy": 0, "normal": 1, "hard": 2}         # DIFF_*


def song_charts(path):
    """The difficulties a compiled song has charts for."""
    text = path.read_text() if path.exists() else ""
    return [d for d, suffix in DIFFS.items()
            if re.search(rf"^\w+_Chart{suffix}:", text, re.M)] or ["normal"]


def cases(songs_dir, stems):
    return [(songs_dir, stem, d) for stem in stems for d in song_charts(songs_dir / f"{stem}.asm")]


# (directory of songc output, stem, difficulty): every chart of every public
# score, then of each expansion's
CASES = cases(SONGS_DIR, [p.stem for p in SCORES])
for d in EXPANSION_SONGS_DIRS:
    CASES += cases(d, [p.stem for p in sorted(d.glob("*.asm"))])


def case_id(case):
    songs_dir, stem, diff = case
    name = stem if songs_dir == SONGS_DIR else f"{songs_dir.parent.name}/{stem}"
    return name if diff == "normal" else f"{name}-{diff}"
NAME = re.compile(r"""Song\(\s*name\s*=\s*["'](\w+)["']""")
# song_begin Name, "TITLE", bpm, audio, chart, sounds, scene, length, lead[, scene_def[, level]]
HEADER = re.compile(r'^\s*song_begin (\w+), "[^"]*", \d+, \w+, \w+, \w+, \w+, (\d+), (\d+)\b', re.M)
LEAD_FRAMES = TAIL_FRAMES = round(2 * 59.7275)     # 2 s of silence at each end


class Chart:
    """One chart of a compiled song (NORMAL by default): notes (frame, keys),
    holds (start, end, direction), button holds (start, end, button), the
    song length and the lead-in in frames."""

    def __init__(self, stem, songs_dir=SONGS_DIR, difficulty="normal"):
        text = (songs_dir / f"{stem}.asm").read_text()
        self.name, length, lead = HEADER.search(text).groups()
        self.length, self.lead = int(length), int(lead)
        self.difficulty = difficulty
        self.notes, self.holds, self.btn_holds = [], [], []
        lines = text.splitlines()
        start = lines.index(f"{self.name}_Chart{DIFFS[difficulty]}:") + 1
        for line in lines[start:]:
            if line.strip().startswith("chart_end"):
                break
            # sound names: a number, SOUND_SILENT or SOUND_NONE
            if m := re.match(r"\s*chart_note (\d+), ([^,]+), (\w+)", line):
                self.notes.append((int(m[1]), frozenset(PAD[p.strip()] for p in m[2].split("|"))))
            elif m := re.match(r"\s*chart_hold (\d+), (\d+), ([^,]+), (\w+)", line):
                keys = {PAD[p.strip()] for p in m[3].split("|")}
                if keys <= DPAD:
                    self.holds.append((int(m[1]), int(m[2]), keys.pop()))
                else:   # its D-pad keys are held or tapped by other events
                    self.btn_holds.append((int(m[1]), int(m[2]), (keys - DPAD).pop()))

    def last_event(self):
        return max([f for f, _ in self.notes] + [e for _, e, _ in self.holds + self.btn_holds])

    def dpad_presses(self, d):
        """(press, release) frames of direction d for each press of it: taps
        are held for 1 frame, button notes for 2 (see autoplay), holds from
        start to end. Button notes inside a hold of d need no press."""
        out = [(s, e) for s, e, dd in self.holds if dd == d]
        for f, keys in self.notes:
            if d in keys and not any(s <= f < e for s, e, dd in self.holds if dd == d):
                out.append((f, f + (2 if keys - DPAD else 1)))
        merged = {}                     # a tap and a note at one frame: one press
        for f, r in out:
            merged[f] = max(r, merged.get(f, r))
        return sorted(merged.items())

    def new_dpad_presses(self):
        """frame -> D-pad directions that must be newly pressed then: taps,
        hold starts, and the directions of button notes that no hold covers."""
        out = {}
        for f, keys in self.notes:
            held = {d for s, e, d in self.holds if s <= f < e}
            out.setdefault(f, set()).update((keys & DPAD) - held)
        for s, _, d in self.holds:
            out.setdefault(s, set()).add(d)
        return out


def autoplay(emu, chart, wav_path=None):
    """Press exactly what the chart asks for, on time, until the song ends
    (results screen). A press made while wSongFrame = n is judged at frame
    n + 1; hold directions are released at the hold's end frame; the D-pad
    keys of a button note stay held for the frame after it.

    A key is only let go once the game has read the joypad with it down.
    The game reads it once per frame, right after the VBlank handler; when
    that handler runs long (every channel starting a note at once), the read
    comes a few lines after the emulator's frame boundary (LY 0), so a
    1-frame tap would be over before the game saw it. A person's press lasts
    many frames, so this only matters to an exact-frame autoplay."""
    by_frame = {}
    for f, keys in chart.notes:
        by_frame.setdefault(f, set()).update(keys)
    combo_dirs = {f + 1: set() for f, _ in chart.notes}
    for f, keys in chart.notes:
        if keys - DPAD:
            combo_dirs[f + 1] |= keys & DPAD
    reads = {"count": 0}                 # joypad reads by the playfield so far

    def on_read(_):
        reads["count"] += 1

    bank, addr = emu.syms["ReadJoypad.sampled"]
    emu.pb.hook_register(bank, addr, on_read, None)
    try:
        return _autoplay(emu, chart, wav_path, by_frame, combo_dirs, reads)
    finally:
        emu.pb.hook_deregister(bank, addr)


def _autoplay(emu, chart, wav_path, by_frame, combo_dirs, reads):
    held, chunks, last_t = set(), [], -1
    pressed_at = {}                      # key -> reads["count"] when it was pressed
    for _ in range(chart.length + 600):
        if emu.read("hGameState") != STATE_PLAY:
            break
        n = emu.read16("wSongFrame")
        t = (n + 1) & 0xFFFF
        want = set()
        if n != 0xFFFF:
            # notes from frames skipped over (frame 0 while the song was being
            # started) are pressed now; 1-2 frames late is still Great
            for f in range(last_t + 1, t + 1):
                want |= by_frame.get(f, set())
            last_t = t
        want |= {d for s, e, d in chart.holds if s <= t < e}
        # button holds: let go a frame early (fine), so a note of that
        # button on the end frame is a new press
        want |= {b for s, e, b in chart.btn_holds if s <= t < max(e - 1, s + 1)}
        want |= held & combo_dirs.get(t, set())
        # not read yet since it was pressed: keep it down until it is
        want |= {k for k in held if pressed_at[k] == reads["count"]}
        emu.release(*(held - want))
        emu.hold(*(want - held))
        for k in want - held:
            pressed_at[k] = reads["count"]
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
        return pcm.reshape(-1, 2), emu.pb.sound.sample_rate
    return None, None


def test_every_score_is_listed():
    """Each score names its song, and the parametrized tests cover them all."""
    assert SCORES
    for p in SCORES:
        assert NAME.search(p.read_text()), p


@pytest.fixture
def song_emu(request, rom):
    """Like `emu`, on the ROM that holds the song of the test's `case`."""
    songs_dir, _, _ = request.getfixturevalue("case")
    if songs_dir == SONGS_DIR:
        yield request.getfixturevalue("emu")
        return
    e = Emu(expansion_rom(songs_dir.parent.name))
    e.run(BOOT_FRAMES)
    if e.read("hGameState") != STATE_MENU:
        e.go_to(STATE_MENU)
    yield e
    e.stop()


@pytest.mark.parametrize("case", CASES, ids=case_id)
def test_chart_is_readable(rom, case):
    """Charting conventions the compiler doesn't enforce."""
    chart = Chart(case[1], case[0], case[2])
    assert chart.notes, "empty chart"
    # no fast jacks on the small SELECT/START buttons
    last = {}
    for f, keys in sorted(chart.notes, key=lambda n: n[0]):
        for k in keys & SMALL_BUTTONS:
            if k in last:
                assert f - last[k] >= JACK_MIN_FRAMES, f"{k} jack at frame {f}"
            last[k] = f
    # the playfield judges all D-pad keys pressed in one frame as one press:
    # a tap or a hold start can't share its frame with another new direction
    taps = {f for f, keys in chart.notes if not keys - DPAD}
    starts = {s for s, _, _ in chart.holds}
    for f, dirs in chart.new_dpad_presses().items():
        if f in taps or f in starts:
            assert len(dirs) == 1, f"frame {f}: {sorted(dirs)} pressed together"
    # a direction is released at least one frame before it is pressed again
    for d in DPAD:
        presses = sorted(chart.dpad_presses(d))
        for (s0, e0), (s1, _) in zip(presses, presses[1:]):
            assert s1 > e0, f"{d} pressed at frame {s1}, released only at frame {e0}"


@pytest.mark.parametrize("case", CASES, ids=case_id)
def test_lead_in_and_tail(rom, case):
    """2 s before the first note can be judged, 2 s after the last one."""
    chart = Chart(case[1], case[0], case[2])
    assert chart.lead == LEAD_FRAMES == 119
    first = min([f for f, _ in chart.notes] + [s for s, _, _ in chart.holds + chart.btn_holds])
    assert first >= chart.lead
    assert chart.length - chart.last_event() >= TAIL_FRAMES


@pytest.mark.parametrize("case", CASES, ids=case_id)
def test_perfect_play(song_emu, case):
    songs_dir, stem, diff = case
    emu = song_emu
    chart = Chart(stem, songs_dir, diff)
    emu.pb.memory[emu.addr("wDifficulty")] = DIFF_IDS[diff]
    emu.start_song(chart.name, settle=0)
    assert emu.read("wPlayDiff") == DIFF_IDS[diff]
    wav = f"{stem}_play.wav" if diff == "normal" else f"{stem}_{diff}_play.wav"
    pcm, rate = autoplay(emu, chart, wav_path=songs_dir.parent / wav)

    # the song ended by itself and went to the results screen, 2 s after the
    # last note (the clock stops when the results screen comes up)
    assert emu.read("hGameState") == STATE_RESULTS
    assert chart.length <= emu.read16("wSongFrame") <= chart.length + 2
    assert chart.length - chart.last_event() >= TAIL_FRAMES
    great, good, bad, miss = (emu.read16("wJudgeCounts", 2 * i) for i in range(4))
    assert (bad, miss) == (0, 0)
    holds = len(chart.holds) + len(chart.btn_holds)
    assert great + good == len(chart.notes) + holds
    assert emu.read16("wHoldsCompleted") == holds
    assert emu.read16("wMaxCombo") == len(chart.notes) + 2 * holds

    # listen: 2 s of silence (the lead-in; nothing to press yet), then the
    # music plays the whole song, at a sensible level
    mono = pcm.astype(np.float64).mean(axis=1)
    lead_samples = int(chart.lead / 59.7275 * rate)
    # (up to a frame before: the emulator's samples per frame are rounded, so
    # music that starts on beat 0 can start a few samples before lead_samples)
    lead = mono[:lead_samples - rate // 60]
    assert np.abs(lead - lead.mean()).max() < 50, "sound during the lead-in"
    song_samples = int(chart.last_event() / 59.7275 * rate)
    music = mono[lead_samples:song_samples]
    assert len(music) > rate * 10
    win = rate // 2                                    # half-second windows
    rms = np.array([np.sqrt(np.mean((music[i:i + win] - music[i:i + win].mean()) ** 2))
                    for i in range(0, len(music) - win, win)])
    peak = np.abs(pcm).max()
    assert peak < 32767, "clipped"
    assert rms.mean() > 400, f"too quiet: mean RMS {rms.mean():.0f}"
    assert (rms > 100).mean() > 0.9, "silent stretches inside the song"
    # no channel stuck: the sound changes all the time (a stuck tone is a
    # constant spectrum)
    spectra = np.array([np.abs(np.fft.rfft(music[i:i + win]))[: win // 4]
                        for i in range(0, len(music) - win, win)])
    spectra /= spectra.sum(axis=1, keepdims=True) + 1e-9
    change = np.abs(np.diff(spectra, axis=0)).sum(axis=1)
    assert (change > 0.2).mean() > 0.8, "the sound hardly changes (stuck channel?)"


def header_lead(emu, name):
    bank, addr = emu.syms[f"Song_{name}"]
    return emu.pb.memory[bank, addr + 33]                # SONGHDR_LEAD


def test_lead_in_has_no_music_and_nothing_to_judge(emu):
    """FirstSteps: 2 s pass before the first note (SELECT at the lead's frame)
    reaches the judgment line; the music starts at that frame too."""
    assert header_lead(emu, "FirstSteps") == LEAD_FRAMES
    assert (min(f for f, _ in Chart("first_steps").notes)) == LEAD_FRAMES
    start(emu, "FirstSteps")
    trig = emu.read("wAudioTrigCount", 4)
    sound = []
    while emu.read16("wSongFrame") < 60:
        emu.run(1)
        sound.append(emu.sound())
    sound = np.concatenate(sound)
    assert (sound == sound[0]).all(), "silent lead-in"
    assert emu.read("wAudioTrigCount", 4) == trig, "no music note yet"
    # presses during the lead-in: free presses only, nothing judged or missed
    for i, button in enumerate(["A", "B", "SELECT", "START"] * 3):
        press_at(emu, 62 + 4 * i, button)
    run_to(emu, LEAD_FRAMES - 10)
    s = state(emu)
    assert s["counts"] == [0, 0, 0, 0] and s["combo"] == 0
    # the first note, on time
    press_at(emu, LEAD_FRAMES, "SELECT")
    s = state(emu)
    assert s["judgment"] == GREAT and s["offset"] == 0 and s["counts"] == [1, 0, 0, 0]
    assert emu.read("wAudioTrigCount", 4)[1] > trig[1], "the bass started"


@pytest.mark.parametrize("offset", [-20, 20])
def test_offset_at_the_start(emu, offset):
    """The lead-in leaves room for the whole offset range: the first note can
    be hit on time with the offset at either end."""
    emu.pb.memory[emu.addr("wSettingOffset")] = offset & 0xFF
    start(emu, "FirstSteps")
    press_at(emu, LEAD_FRAMES + offset, "SELECT")
    s = state(emu)
    assert s["judgment"] == GREAT and s["offset"] == 0 and s["counts"] == [1, 0, 0, 0]
