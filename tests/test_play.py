"""Playfield: judgment, keysounds, holds, scrolling and the fixed HUD.

Uses songs/test_play.asm (one note at a time), songs/test_play_show.asm
(a busy chart for the screenshot), songs/test_play_long.asm (Left/Right holds,
a two-direction combo note, a long run of notes to miss for the auto-pause)
and songs/test_play_end.asm (no notes, ends at frame 700).

Timing in PyBoy: after emu.run(), wSongFrame = n and emu.screen() shows the
picture of frame n - 1; a button pressed then is judged at frame n + 1.
"""
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]

SPEED_88 = 0x0140   # default scroll speed (setting 5) in 8.8 px/frame
JUDGE_LINE = 126           # note bottoms land on this line at their frame
LINE = JUDGE_LINE + 1      # the judgment line; the input icons are under it
GREAT, GOOD, BAD, MISS = 1, 2, 3, 4
SOUND_NONE, SOUND_SILENT = 0xFF, 0xFE
STATE_MENU, STATE_PLAY, STATE_RESULTS = 0, 1, 2
AUTO_PAUSE = 60            # frames (1 s) from the first miss, once 2 notes are missed
PAUSE_NONE, PAUSE_MENU, PAUSE_COUNT = 0, 1, 2

# lanes: x ranges
DPAD = range(6, 22)
SEL, STA, B, A = (range(x, x + 16) for x in (24, 40, 56, 72))


def P(f):
    return (f * SPEED_88) >> 8


def bcd(emu, name, n):
    v = 0
    for i, b in enumerate(emu.read(name, n)):
        v += ((b >> 4) * 10 + (b & 15)) * 100 ** i
    return v


def frame(emu):
    return emu.read16("wSongFrame")


def start(emu, song="TestPlay"):
    """Start a song and run until its frame 2 (the first picture is up)."""
    emu.start_song(song, settle=0)
    while emu.read("wDebugStartSong"):
        emu.run(1)
    while frame(emu) == 0xFFFF or frame(emu) < 2:
        emu.run(1)


def no_auto_pause(emu):
    """Clear the auto-pause timer (as a press would, but without pressing).
    Tests skip notes on purpose; with a 1 s auto-pause that would pause."""
    emu.pb.memory[emu.addr("wIdle")] = 0
    emu.pb.memory[emu.addr("wIdleMiss")] = 0


def run_to(emu, f, auto_pause=False):
    """Run until wSongFrame == f. Unless auto_pause, skipped notes don't
    start the auto-pause timer."""
    assert frame(emu) <= f, f"already past frame {f}"
    stuck = 0
    while frame(emu) < f:
        before = frame(emu)
        emu.run(1)
        if not auto_pause:
            no_auto_pause(emu)
        stuck = stuck + 1 if frame(emu) == before else 0
        assert stuck < 120, f"song clock stopped at frame {before} (paused?)"


def press_at(emu, f, *buttons, frames=2):
    """Press so that the press is judged at song frame f."""
    run_to(emu, f - 1)
    emu.press(*buttons, frames=frames)


def hold_at(emu, f, *buttons):
    run_to(emu, f - 1)
    emu.hold(*buttons)


def state(emu):
    return {
        "judgment": emu.read("wLastJudgment"),
        "offset": (emu.read("wLastHitOffset") + 128) % 256 - 128,
        "combo": emu.read16("wCombo"),
        "score": bcd(emu, "wScore", 4),
        "sound": emu.read("wLastSoundRequest"),
        "requests": emu.read("wSoundRequests"),
        "counts": [emu.read16("wJudgeCounts", 2 * i) for i in range(4)],
    }


def keysound(emu, combo):
    """wKeysounds entry for a combo: D-pad state * 4 + button, or a D-pad tap."""
    states = {0: 0, 0x40: 1, 0x80: 2, 0x20: 3, 0x10: 4, 0x60: 5, 0x50: 6, 0xA0: 7, 0x90: 8}
    st = states[combo & 0xF0]
    buttons = combo & 0x0F
    idx = st * 4 + buttons.bit_length() - 1 if buttons else 36 + st - 1
    return emu.read("wKeysounds", offset=idx)


PAD = {"A": 0x01, "B": 0x02, "SELECT": 0x04, "START": 0x08,
       "RIGHT": 0x10, "LEFT": 0x20, "UP": 0x40, "DOWN": 0x80}


def combo(*names):
    return sum(PAD[n] for n in names)


def bright_rows(screen, xs, y0=0, y1=JUDGE_LINE + 1):
    """Rows in [y0, y1) with a bright (note-colored) pixel in the x range.
    The threshold is above the key beams' brightest color (R+G+B 328) and
    below every note color (>= 408)."""
    return [y for y in range(y0, y1)
            if any(int(screen[y, x, 0]) + int(screen[y, x, 1]) + int(screen[y, x, 2]) > 360 for x in xs)]


# --- judgment -------------------------------------------------------------------

def test_great_on_time(emu):
    start(emu)
    press_at(emu, 120, "B")
    s = state(emu)
    assert s["judgment"] == GREAT and s["offset"] == 0
    assert s["combo"] == 1 and s["score"] == 100
    assert s["sound"] == 0 and s["requests"] == 1


@pytest.mark.parametrize("delta, judgment, combo, score", [
    (-2, GREAT, 1, 100), (2, GREAT, 1, 100),
    (-4, GOOD, 1, 50), (5, GOOD, 1, 50),
    (-8, BAD, 0, 10), (7, BAD, 0, 10),
])
def test_early_and_late(emu, delta, judgment, combo, score):
    start(emu)
    press_at(emu, 120 + delta, "B")
    s = state(emu)
    assert (s["judgment"], s["offset"], s["combo"], s["score"]) == (judgment, delta, combo, score)
    assert s["sound"] == 0          # a hit plays the note's own sound


def test_miss_when_not_pressed(emu):
    start(emu)
    run_to(emu, 128)
    assert state(emu)["judgment"] == 0      # still inside the window
    run_to(emu, 130)
    s = state(emu)
    assert s["judgment"] == MISS and s["counts"] == [0, 0, 0, 1]
    assert s["combo"] == 0 and s["requests"] == 0   # a miss plays nothing


def test_press_outside_window_is_no_hit(emu):
    start(emu)
    press_at(emu, 111, "B")
    s = state(emu)
    assert s["judgment"] == 0 and s["requests"] == 1
    assert s["sound"] == 0                  # entry B starts as its first note's sound
    press_at(emu, 120, "B")                 # the note is still there
    assert state(emu)["judgment"] == GREAT


def test_combo_and_score_add_up(emu):
    start(emu)
    press_at(emu, 120, "B")
    press_at(emu, 180, "A")
    press_at(emu, 240, "SELECT")
    press_at(emu, 300, "START")
    s = state(emu)
    assert s["combo"] == 4 and s["score"] == 400 and s["counts"] == [4, 0, 0, 0]


# --- keysounds ------------------------------------------------------------------

def test_wrong_button_plays_combo_sound(emu):
    start(emu)
    press_at(emu, 120, "A")                 # the note is B
    s = state(emu)
    assert s["judgment"] == 0 and s["sound"] == 1 and s["requests"] == 1   # A's first note


def test_keysound_defaults_are_first_notes(emu):
    start(emu)
    expected = {
        combo("B"): 0, combo("A"): 1, combo("SELECT"): 2, combo("START"): 3,
        combo("LEFT", "B"): 4, combo("UP", "A"): 8,
        combo("DOWN", "A"): SOUND_NONE,         # only a chart_keysound event (at 720)
        combo("DOWN", "B"): SOUND_NONE, combo("UP", "LEFT", "START"): SOUND_NONE,
        combo("UP"): 5,
        combo("LEFT"): SOUND_SILENT,            # the LEFT+B note's Left tap (360)
        combo("DOWN"): 9,                       # the Down hold
        combo("RIGHT"): SOUND_SILENT,           # D-pad taps without a note: silent
        combo("UP", "LEFT"): SOUND_SILENT, combo("DOWN", "RIGHT"): SOUND_SILENT,
    }
    for c, sound in expected.items():
        assert keysound(emu, c) == sound, hex(c)


def test_dpad_tap_without_note_is_silent(emu):
    start(emu)
    press_at(emu, 60, "RIGHT")
    s = state(emu)
    assert s["sound"] == SOUND_SILENT and s["judgment"] == 0
    press_at(emu, 70, "UP")                 # Up's entry: the Up tap at 420 (sound 5)
    assert state(emu)["sound"] == 5


def test_keysound_entry_becomes_next_note_with_same_combo(emu):
    start(emu)
    press_at(emu, 120, "B")                 # hit (sound 0)
    press_at(emu, 150, "B")                 # free press: next PAD_B note is at 780 (sound 11)
    assert state(emu)["sound"] == 11
    press_at(emu, 180, "A")                 # hit (sound 1)
    press_at(emu, 200, "A")                 # next PAD_A note: the chord at 840 (sound 13)
    assert state(emu)["sound"] == 13


def test_miss_also_updates_keysound_entry(emu):
    start(emu)
    run_to(emu, 140)                        # B at 120 missed
    press_at(emu, 150, "B")
    assert state(emu)["sound"] == 11


def test_dpad_state_is_part_of_the_combo(emu):
    start(emu)
    hold_at(emu, 350, "LEFT")
    press_at(emu, 360, "B")                 # LEFT+B note
    emu.release("LEFT")
    s = state(emu)
    assert s["judgment"] == GREAT and s["sound"] == 4


def test_combination_note_is_two_notes(emu):
    """LEFT+B is a Left tap and a B note, each judged on its own: B alone hits
    the B note (and plays its sound), only the Left tap is missed."""
    start(emu)
    run_to(emu, 340)
    before = state(emu)["counts"]
    press_at(emu, 360, "B")
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 4)
    run_to(emu, 380)
    after = state(emu)["counts"]
    assert after[0] == before[0] + 1 and after[3] == before[3] + 1


def test_left_alone_hits_the_tap_of_a_combination_note(emu):
    start(emu)
    run_to(emu, 340)
    before = state(emu)["counts"]
    press_at(emu, 360, "LEFT")
    assert state(emu)["judgment"] == GREAT
    run_to(emu, 380)
    after = state(emu)["counts"]
    assert after[0] == before[0] + 1 and after[3] == before[3] + 1


@pytest.mark.parametrize("extra", ["UP", "DOWN"])
def test_extra_direction_on_a_diagonal_is_fine(emu, extra):
    """The thumb rolled to a corner: Up+Left+B still hits the LEFT+B note."""
    start(emu)
    hold_at(emu, 350, "LEFT", extra)
    press_at(emu, 360, "B")
    emu.release("LEFT", extra)
    s = state(emu)
    assert s["judgment"] == GREAT and s["sound"] == 4


@pytest.mark.parametrize("f, button, held, sound", [
    (120, "B", ("UP", "LEFT"), 0),          # a B note: a diagonal held
    (180, "A", ("LEFT",), 1),               # an A note: Left held
])
def test_extra_directions_are_fine_for_a_button_note(emu, f, button, held, sound):
    """Each lane is judged on its own: directions the note doesn't need may be
    held."""
    start(emu)
    hold_at(emu, f - 10, *held)
    press_at(emu, f, button)
    emu.release(*held)
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, sound)


def test_dpad_tap(emu):
    start(emu)
    press_at(emu, 420, "UP")
    s = state(emu)
    assert s["judgment"] == GREAT and s["sound"] == 5


def test_chart_keysound_event(emu):
    start(emu)
    press_at(emu, 400, "RIGHT")             # (any press keeps the auto-pause away)
    hold_at(emu, 700, "DOWN")
    press_at(emu, 710, "A")                 # DOWN+A not set yet
    assert state(emu)["sound"] == SOUND_NONE
    press_at(emu, 730, "A")                 # set to sound 10 at frame 720
    assert state(emu)["sound"] == 10
    emu.release("DOWN")


def test_chord(emu):
    start(emu)
    press_at(emu, 400, "RIGHT")
    press_at(emu, 840, "B", "A")
    s = state(emu)
    assert s["counts"][0] == 2 and s["combo"] == 2


# --- holds ------------------------------------------------------------------------

def test_hold_completed(emu):
    start(emu)
    hold_at(emu, 480, "UP")                 # hold head (sound 6)
    emu.run(2)
    assert state(emu)["judgment"] == GREAT and state(emu)["sound"] == 6
    press_at(emu, 509, "A")                 # UP+A note at 510, Up still held
    assert state(emu)["sound"] == 8
    press_at(emu, 511, "LEFT")              # Left tap inside the hold (510)
    assert state(emu)["sound"] == 7
    run_to(emu, 545)
    emu.release("UP")
    emu.run(2)
    s = state(emu)
    assert emu.read16("wHoldsCompleted") == 1
    assert s["combo"] == 4 and s["counts"] == [3, 0, 0, s["counts"][3]]
    assert emu.read16("wMaxCombo") == 4


def test_hold_released_early_breaks(emu):
    start(emu)
    hold_at(emu, 480, "UP")
    run_to(emu, 520)
    emu.release("UP")
    emu.run(6)                              # released for more than 4 frames
    s = state(emu)
    assert s["judgment"] == MISS and s["combo"] == 0
    assert emu.read16("wHoldsCompleted") == 0


@pytest.mark.parametrize("early, done", [(1, True), (5, True), (10, True), (11, False), (15, False)])
def test_hold_release_window(emu, early, done):
    """A release up to 10 frames before the end completes the hold (at its end
    frame); one more frame early breaks it (once released for 5 frames)."""
    start(emu)
    hold_at(emu, 480, "UP")
    emu.run(2)
    run_to(emu, 540 - early - 1)            # end is 540; released from 540 - early
    before = state(emu)
    emu.release("UP")
    run_to(emu, 541)
    s = state(emu)
    assert emu.read16("wHoldsCompleted") == (1 if done else 0)
    assert s["counts"][3] - before["counts"][3] == (0 if done else 1)
    assert s["combo"] == (before["combo"] + 1 if done else 0)


def test_restart_resets(emu):
    start(emu)
    press_at(emu, 120, "B")
    assert state(emu)["combo"] == 1
    start(emu)
    s = state(emu)
    assert (s["combo"], s["score"], s["judgment"], s["requests"]) == (0, 0, 0, 0)
    press_at(emu, 120, "B")
    assert state(emu)["judgment"] == GREAT


def test_joypad_exports(emu):
    start(emu)
    emu.hold("A", "LEFT")
    emu.run(2)
    assert emu.read("hJoyHeld") == 0x21
    emu.release("A", "LEFT")
    emu.run(2)
    assert emu.read("hJoyHeld") == 0


# --- screen -----------------------------------------------------------------------

def test_note_scrolls_down_in_its_lane(emu):
    start(emu)
    last = None
    for n in (40, 70, 100, 118):
        run_to(emu, n)
        s = emu.screen()
        rows = bright_rows(s, B)
        assert rows, f"no B note on screen at frame {n}"
        # the gem's lowest bright row is one above its bottom row
        expected = JUDGE_LINE - 1 - (P(120) - P(n - 1))
        assert abs(rows[-1] - expected) <= 2
        if last is not None:
            assert rows[-1] > last
        last = rows[-1]
        if n == 40:                         # nothing else is on screen yet
            for lane in (DPAD, SEL, STA, A):
                assert not bright_rows(s, lane), "note drawn in the wrong lane"


def test_hit_note_disappears(emu):
    start(emu)
    run_to(emu, 117)
    assert bright_rows(emu.screen(), B, 100)
    press_at(emu, 120, "B")
    emu.run(3)
    assert not bright_rows(emu.screen(), B, 90)


def test_dpad_arrow_drawn_in_dpad_lane(emu):
    start(emu)
    run_to(emu, 380)                        # UP tap at 420
    s = emu.screen()
    rows = bright_rows(s, DPAD)
    assert rows
    expected = JUDGE_LINE - (P(420) - P(379))
    assert abs(rows[-1] - expected) <= 2
    r, g, b = (int(v) for v in s[rows[-1] - 2, 13, :3])
    assert r > 200 and b < 120, "Up arrows are orange"


def test_strip_and_panel_do_not_scroll(emu):
    start(emu)
    run_to(emu, 60)
    a = emu.screen()
    run_to(emu, 97)
    b = emu.screen()
    assert (a[:LINE, :88] != b[:LINE, :88]).any(), "lanes should scroll"
    assert (a[LINE:, :88] == b[LINE:, :88]).all(), "bottom strip moved"
    # the panel stays put; its animation box (y 16-71) belongs to the scene
    assert (a[:16, 88:] == b[:16, 88:]).all(), "panel moved"
    assert (a[72:, 88:] == b[72:, 88:]).all(), "panel moved"
    # judgment line is bright across both lane groups
    assert all(int(a[LINE, x, :3].sum()) > 400 for x in list(DPAD) + list(range(24, 88)))


def test_icons_right_under_the_judgment_line(emu):
    """No receptor row: the lanes scroll down to line 126, the judgment line
    is line 127 and the input icons start right under it (y 128-143)."""
    assert LINE == 127 and JUDGE_LINE + 1 == LINE
    start(emu)
    s = emu.screen()
    for lane in (DPAD, SEL, STA, B, A):
        icon = bright_rows(s, lane, LINE + 1, 144)
        assert icon and icon[0] <= LINE + 6 and icon[-1] >= 136, "icon right under the line"
    # the lane area really reaches line 126: a note is drawn there
    run_to(emu, 121)                        # shows frame 120: the B note is on the line
    assert bright_rows(emu.screen(), B, JUDGE_LINE - 2, LINE)


def lane_sum(screen, xs, y0, y1):
    return int(screen[y0:y1, xs.start:xs.stop, :3].sum())


BEAM = (JUDGE_LINE - 7, LINE)   # beam lines 119-126
ICONS = (LINE + 1, 144)


def test_held_lane_lights_up(emu):
    start(emu)                              # frame 2: no note near the bottom yet
    idle = emu.screen()
    emu.hold("B")
    emu.run(3)
    lit = emu.screen()
    # the B lane glows above the judgment line, and its icon area brightens
    assert lane_sum(lit, B, *BEAM) > lane_sum(idle, B, *BEAM) * 3 // 2
    assert lane_sum(lit, B, *ICONS) > lane_sum(idle, B, *ICONS)
    assert int(lit[LINE + 1, B.start + 4, :3].sum()) > int(idle[LINE + 1, B.start + 4, :3].sum())
    # the lane's left separator (x 56) stays on top of the beam
    assert (lit[BEAM[0]:BEAM[1], B.start] == idle[BEAM[0]:BEAM[1], B.start]).all()
    # nothing else lights: other lanes match their idle picture (beat lines
    # scroll, so compare the beam lines with the STA lane of the same frame)
    for lane in (DPAD, SEL, STA, A):
        assert (lit[LINE:, lane.start:lane.stop] == idle[LINE:, lane.start:lane.stop]).all()
    assert (lit[BEAM[0]:BEAM[1], A.start + 1:A.stop] == lit[BEAM[0]:BEAM[1], STA.start + 1:STA.stop]).all()
    # released: the beam fades over a few frames, then everything is back
    emu.release("B")
    emu.run(3)
    fading = emu.screen()
    assert lane_sum(lit, B, *BEAM) > lane_sum(fading, B, *BEAM)
    assert (fading[LINE:, :88] == idle[LINE:, :88]).all(), "icon back at once"
    emu.run(6)
    after = emu.screen()
    assert (after[LINE:, :88] == idle[LINE:, :88]).all()
    assert (after[BEAM[0]:BEAM[1], B.start + 1:B.stop] == after[BEAM[0]:BEAM[1], STA.start + 1:STA.stop]).all()


def test_dpad_lane_lights_for_any_direction(emu):
    start(emu)
    idle = emu.screen()
    for d in ("LEFT", "UP", "DOWN", "RIGHT"):
        emu.hold(d)
        emu.run(3)
        lit = emu.screen()
        emu.release(d)
        emu.run(10)
        assert lane_sum(lit, DPAD, *BEAM) > lane_sum(idle, DPAD, *BEAM) * 3 // 2, d
        assert lane_sum(lit, DPAD, *ICONS) > lane_sum(idle, DPAD, *ICONS), d
        for lane in (SEL, STA, B, A):
            assert (lit[LINE:, lane.start:lane.stop] == idle[LINE:, lane.start:lane.stop]).all()


def beam_sprites(emu):
    oam = emu.read("wShadowOAM", 160)
    return [oam[i:i + 4] for i in range(32 * 4, 40 * 4, 4) if oam[i]]


def test_key_beams_are_sprites_behind_the_notes(emu):
    start(emu)
    assert beam_sprites(emu) == []
    emu.hold("B")
    emu.run(2)
    sprites = beam_sprites(emu)
    assert [s[1] - 8 for s in sprites] == [B.start, B.start + 8]
    assert all(s[0] - 16 == JUDGE_LINE - 7 for s in sprites)
    assert all(s[3] & 0x80 for s in sprites), "BG colors 1-3 (notes) stay on top"
    assert all(s[3] & 7 in (6, 7) for s in sprites), "the playfield's OBJ palettes"
    # all five lanes: the 8 slots give beams to the first four
    emu.hold("LEFT", "SELECT", "START", "A")
    emu.run(2)
    xs = sorted(s[1] - 8 for s in beam_sprites(emu))
    assert xs == [6, 14, 24, 32, 40, 48, 56, 64]
    emu.release("LEFT", "SELECT", "START", "A", "B")
    emu.run(10)
    assert beam_sprites(emu) == []


BEAM_PAL, BEAM_PAL_GREAT = 6, 7


def beam_palettes(emu, lane):
    """OBJ palettes of the beam sprites over a lane (range of x)."""
    return {s[3] & 7 for s in beam_sprites(emu) if s[1] - 8 in lane}


def test_great_lights_its_lane_yellow(emu):
    """A Great makes its lane's beam yellow until that lane's next press;
    other judgments and presses without a note keep the normal beam."""
    start(emu)
    hold_at(emu, 120, "B")                  # B note at 120: Great
    emu.run(2)
    assert state(emu)["judgment"] == GREAT
    assert beam_palettes(emu, B) == {BEAM_PAL_GREAT}
    emu.hold("SELECT")                      # another lane, no note: normal,
    emu.run(2)                              # the B lane stays yellow
    assert beam_palettes(emu, SEL) == {BEAM_PAL}
    assert beam_palettes(emu, B) == {BEAM_PAL_GREAT}
    emu.release("B", "SELECT")
    emu.run(10)
    emu.hold("B")                           # a new press without a note: normal
    emu.run(2)
    assert beam_palettes(emu, B) == {BEAM_PAL}
    emu.release("B")
    hold_at(emu, 176, "A")                  # A note at 180, 4 early: Good
    emu.run(2)
    assert state(emu)["judgment"] == GOOD
    assert beam_palettes(emu, A) == {BEAM_PAL}
    emu.release("A")
    hold_at(emu, 420, "UP")                 # the D-pad lane too (Up tap at 420)
    emu.run(2)
    assert state(emu)["judgment"] == GREAT
    assert beam_palettes(emu, DPAD) == {BEAM_PAL_GREAT}
    emu.release("UP")


COUNT_ROW, COUNT_COL = 13, 6                # window rows 13-16 (Great .. Miss), columns 6-8


def count_tiles(emu, judgment):
    a = 0x9C00 + (COUNT_ROW + judgment - 1) * 32 + COUNT_COL
    return list(emu.pb.memory[0, a:a + 3])


def digit_tile(emu, d):
    return emu.pb.memory[emu.addr("GfxScoreDigits") + d]


def shown(emu, n):
    """Map tiles of a counter showing n: 3 digits, leading zeros blank."""
    blank = emu.pb.memory[0, 0x9C00 + 12 * 32]      # an empty panel tile (row 12)
    return [blank if c == " " else digit_tile(emu, int(c)) for c in f"{n:3d}"]


def panel_lines(emu):
    """Runs (first, last) of screen lines below the COMBO label with panel pixels."""
    s = emu.screen()[:, 88:, :3].astype(int)
    lit = [y for y in range(80, 144) if (s[y] != s[96, 0]).any()]
    runs = []
    for y in lit:
        if runs and runs[-1][1] == y - 1:
            runs[-1][1] = y
        else:
            runs.append([y, y])
    return runs


def test_judgment_word_between_combo_and_counters(emu):
    """The word is halfway between the combo digits and the counters, on every
    frame it is shown, also while the pause menu is open."""
    start(emu)
    press_at(emu, 120, "B")
    emu.run(2)
    assert state(emu)["judgment"] == GREAT
    for _ in range(10):
        combo, word, great = panel_lines(emu)[:3]
        assert (word[0], word[1]) == (100, 106)
        assert word[0] - combo[1] == great[0] - word[1] == 6
        assert great[0] == 112
        emu.run(1)
    emu.pb.memory[emu.addr("wPlayDebugPause")] = 1
    emu.run(8)
    assert emu.read("wPauseState") == PAUSE_MENU
    assert panel_lines(emu)[1] == [100, 106]


def test_panel_counts_each_judgment(emu):
    """The bottom of the panel counts Great, Good, Bad and Miss (up to 999)."""
    start(emu)
    for j in (GREAT, GOOD, BAD, MISS):
        assert count_tiles(emu, j) == shown(emu, 0)
    press_at(emu, 120, "B")                 # Great
    press_at(emu, 176, "A")                 # Good (4 early)
    run_to(emu, 300)                        # SELECT at 240 missed
    emu.run(2)
    assert state(emu)["counts"] == [1, 1, 0, 1]
    assert [count_tiles(emu, j) for j in (GREAT, GOOD, BAD, MISS)] == \
        [shown(emu, 1), shown(emu, 1), shown(emu, 0), shown(emu, 1)]
    # more digits, and 999 at most
    for n, judgment in ((40, BAD), (1234, MISS), (305, GOOD)):
        a = emu.addr("wJudgeCounts") + 2 * (judgment - 1)
        emu.pb.memory[a], emu.pb.memory[a + 1] = n & 0xFF, n >> 8
    emu.run(4)                              # one row per frame
    assert count_tiles(emu, GOOD) == shown(emu, 305)
    assert count_tiles(emu, BAD) == shown(emu, 40)
    assert count_tiles(emu, MISS) == shown(emu, 999)


def test_panel_shows_combo_and_judgment(emu):
    start(emu)
    before = emu.screen()
    press_at(emu, 120, "B")
    emu.run(2)
    after = emu.screen()
    assert (before[72:104, 88:] != after[72:104, 88:]).any(), "combo / judgment not drawn"
    assert (before[0:8, 88:] != after[0:8, 88:]).any(), "score not updated"


def test_screenshot(emu):
    """Play the busy chart without a miss, save build/play.png mid-song."""
    f = lambda step: 60 + 15 * step         # songs/test_play_show.asm
    start(emu, "TestPlayShow")
    for step, button in ((0, "B"), (2, "A"), (3, "B"), (4, "START"), (6, "SELECT")):
        press_at(emu, f(step), button)
    hold_at(emu, f(8), "UP")                # Up hold + Up+SELECT on the same frame
    emu.press("SELECT")
    for step, button in ((10, "START"), (11, "B"), (12, "START"), (14, "A")):
        press_at(emu, f(step), button)
    run_to(emu, f(15))
    emu.release("UP")
    press_at(emu, f(16) - 2, "A")           # A, then the Right tap
    press_at(emu, f(16), "RIGHT")
    press_at(emu, f(17), "B")
    press_at(emu, f(18), "START")
    press_at(emu, f(20) - 2, "B")
    press_at(emu, f(20), "UP")
    press_at(emu, f(22), "SELECT")
    press_at(emu, f(23), "START")
    hold_at(emu, f(24), "DOWN")             # Down hold + Down+SELECT
    emu.press("SELECT")
    run_to(emu, 441)
    s = state(emu)
    assert s["counts"][3] == 0 and s["combo"] == 22   # 21 notes + 1 completed hold
    out = ROOT / "build" / "play.png"
    emu.screenshot(out)
    screen = emu.screen()
    assert bright_rows(screen, DPAD) and bright_rows(screen, B) and bright_rows(screen, A)
    emu.release("DOWN")


# --- combo, combo notes, long notes in 4 directions ----------------------

def test_max_combo(emu):
    start(emu)
    press_at(emu, 120, "B")
    press_at(emu, 180, "A")
    run_to(emu, 250)                        # SELECT at 240 missed
    press_at(emu, 300, "START")
    assert emu.read16("wCombo") == 1 and emu.read16("wMaxCombo") == 2


COMBO_AREA = (slice(72, 96), slice(96, 160))    # panel rows 9-11: label + big digits


def test_combo_hidden_while_zero(emu):
    start(emu)
    run_to(emu, 100)
    empty = emu.screen()[COMBO_AREA]
    assert (empty == empty[0, 0]).all(), "combo shown at 0"
    press_at(emu, 120, "B")
    emu.run(2)
    assert (emu.screen()[COMBO_AREA] != empty).any(), "combo 1 not shown"
    run_to(emu, 190)                        # A at 180 missed: combo back to 0
    emu.run(2)
    assert (emu.screen()[COMBO_AREA] == empty).all(), "combo shown at 0"


def note_slots(emu):
    """Combos of the taps and button notes in the used note slots."""
    mem, base = emu.pb.memory, emu.addr("wNotes")
    return [mem[base + 16 * i + 2] for i in range(64)
            if mem[base + 16 * i] and mem[base + 16 * i + 1] == 1]     # used, CHART_NOTE


def is_green(px):
    r, g, b = (int(v) for v in px[:3])
    return g > 150 and g > r + 40


def test_combo_note_draws_arrow_in_dpad_lane(emu):
    start(emu)
    run_to(emu, 330)                        # LEFT+B note at 360
    s = emu.screen()
    b_rows = bright_rows(s, B)
    assert b_rows
    d_rows = bright_rows(s, DPAD, b_rows[0] - 2, b_rows[-1] + 3)
    assert d_rows, "no arrow next to the LEFT+B note"
    assert any(is_green(s[y, x]) for y in d_rows for x in DPAD), "Left arrows are green"
    assert {combo("LEFT"), combo("LEFT", "B")} <= set(note_slots(emu)), "a Left tap draws it"


def test_button_note_draws_no_arrow_once_its_tap_is_hit(emu):
    """The arrow is the Left tap's: hit early, it is gone while the B note of
    LEFT+B is still on its way."""
    start(emu)
    press_at(emu, 353, "LEFT")              # 7 early: Bad, the tap is gone
    run_to(emu, 356)
    s = emu.screen()
    b_rows = bright_rows(s, B)
    assert b_rows, "the B note is still there"
    assert not bright_rows(s, DPAD, b_rows[0] - 2, b_rows[-1] + 3)


def test_combo_note_direction_covered_by_hold_has_no_tap(emu):
    start(emu)
    run_to(emu, 440)                        # UP+A at 510 inside the Up hold 480-540
    assert combo("UP", "A") in note_slots(emu) and combo("UP") not in note_slots(emu)


def test_combo_note_with_two_directions(emu):
    start(emu, "TestPlayLong")
    run_to(emu, 260)                        # UP+LEFT+A at 300: a diagonal tap + A
    assert {combo("UP", "LEFT"), combo("UP", "LEFT", "A")} <= set(note_slots(emu))
    s = emu.screen()
    a_rows = bright_rows(s, A)
    assert a_rows and bright_rows(s, DPAD, a_rows[0] - 2, a_rows[-1] + 3)
    hold_at(emu, 299, "UP", "LEFT")
    press_at(emu, 300, "A")
    emu.release("UP", "LEFT")
    assert state(emu)["judgment"] == GREAT and state(emu)["sound"] == 2


@pytest.mark.parametrize("button, start_f, end_f, sound", [
    ("LEFT", 60, 120, 0), ("RIGHT", 180, 240, 1)])
def test_left_and_right_holds(emu, button, start_f, end_f, sound):
    start(emu, "TestPlayLong")
    if start_f > 100:
        press_at(emu, 100, "UP")            # (silent tap: no Up notes)
    run_to(emu, start_f - 25)
    s = emu.screen()
    rows = bright_rows(s, DPAD)
    assert rows and any(is_green(s[y, x]) for y in rows for x in DPAD), "green hold"
    hold_at(emu, start_f, button)
    emu.run(2)
    assert state(emu)["judgment"] == GREAT and state(emu)["sound"] == sound
    run_to(emu, start_f + 30)               # body still drawn while held
    s = emu.screen()
    assert any(is_green(s[y, x]) for y in range(60, 118) for x in DPAD)
    run_to(emu, end_f + 2)
    emu.release(button)
    emu.run(2)
    assert emu.read16("wHoldsCompleted") == 1 and emu.read16("wCombo") == 2


# --- song end, auto-pause, pause menu ---------------------------------------

def wait_for(emu, cond, frames):
    for _ in range(frames):
        emu.run(1)
        if cond():
            return True
    return False


def test_song_end_goes_to_results(emu):
    start(emu, "TestPlayEnd")
    run_to(emu, 690)
    assert emu.read("wPauseState") == PAUSE_NONE    # no misses: no auto-pause
    assert emu.read("hGameState") == STATE_PLAY
    assert wait_for(emu, lambda: emu.read("hGameState") == STATE_RESULTS, 30)


def misses(emu):
    return emu.read16("wJudgeCounts", 6)


def test_auto_pause_1s_after_first_miss_without_input(emu):
    start(emu, "TestPlayLong")
    press_at(emu, 400, "DOWN")              # (silent tap) B notes every 30 frames from 420
    before = misses(emu)
    assert wait_for(emu, lambda: misses(emu) > before, 60)
    first_miss = frame(emu)
    assert wait_for(emu, lambda: emu.read("wPauseState") == PAUSE_MENU, AUTO_PAUSE + 30)
    f = frame(emu)
    assert abs(f - (first_miss + AUTO_PAUSE)) <= 3
    assert misses(emu) == before + 2
    assert emu.read("wAudioPaused") == 1 and emu.read("wPauses") == 1
    emu.run(60)
    assert frame(emu) == f, "song clock must stay frozen"


def test_one_miss_then_a_rest_does_not_pause(emu):
    start(emu, "TestPlayLong")              # Left hold head (60) is missed at 69,
    run_to(emu, 179, auto_pause=True)       # the next note is at 180
    assert misses(emu) == 1
    assert emu.read("wPauseState") == PAUSE_NONE
    hold_at(emu, 180, "RIGHT")
    emu.run(2)
    assert state(emu)["judgment"] == GREAT
    emu.release("RIGHT")


def test_first_miss_before_the_song_starts_counts(emu):
    """Not playing from the start: the second miss pauses at once when it
    comes more than 1 s after the first."""
    start(emu, "TestPlayLong")
    assert wait_for(emu, lambda: emu.read("wPauseState") == PAUSE_MENU, 200)
    assert misses(emu) == 2 and abs(frame(emu) - 189) <= 2   # Left 60, Right 180


def test_press_restarts_auto_pause_timer(emu):
    start(emu, "TestPlayLong")
    press_at(emu, 400, "DOWN")
    before = misses(emu)
    run_to(emu, 469, auto_pause=True)       # B at 420, 450 missed
    assert misses(emu) == before + 2 and emu.read("wPauseState") == PAUSE_NONE
    emu.press("DOWN")                       # silent tap: resets the timer
    before = misses(emu)
    assert wait_for(emu, lambda: misses(emu) > before, 60)   # B at 480
    first_miss = frame(emu)
    run_to(emu, first_miss + AUTO_PAUSE - 10, auto_pause=True)
    assert emu.read("wPauseState") == PAUSE_NONE
    assert wait_for(emu, lambda: emu.read("wPauseState") == PAUSE_MENU, 30)
    assert abs(frame(emu) - (first_miss + AUTO_PAUSE)) <= 3


def open_menu(emu, song="TestPlay", at=60):
    start(emu, song)
    run_to(emu, at)
    emu.pb.memory[emu.addr("wPlayDebugPause")] = 1
    emu.run(2)
    assert emu.read("wPauseState") == PAUSE_MENU and emu.read("wPauseCursor") == 0


def test_nothing_judged_while_paused(emu):
    open_menu(emu, at=112)
    f = frame(emu)
    for _ in range(3):
        emu.press("B")
        emu.run(10)
    s = state(emu)
    assert frame(emu) == f and s["judgment"] == 0 and s["requests"] == 0


def test_menu_continue_resumes_the_clock(emu):
    open_menu(emu)
    f = frame(emu)
    emu.run(20)
    assert frame(emu) == f
    emu.press("A")
    emu.run(10)
    assert emu.read("wPauseState") == PAUSE_COUNT and frame(emu) == f   # count-in
    assert wait_for(emu, lambda: emu.read("wPauseState") == PAUSE_NONE, 60)
    emu.run(10)
    assert frame(emu) > f and emu.read("wAudioPaused") == 0
    press_at(emu, 120, "B")                 # play goes on
    assert state(emu)["judgment"] == GREAT


def test_menu_retry_restarts_the_song(emu):
    open_menu(emu)
    starts = emu.read("wSongStarts")
    emu.press("DOWN")
    emu.run(2)
    assert emu.read("wPauseCursor") == 1
    emu.press("A")
    assert wait_for(emu, lambda: emu.read("wSongStarts") != starts, 60)
    assert emu.read("wPauseState") == PAUSE_NONE and emu.read("hGameState") == STATE_PLAY


def test_menu_quit_goes_to_song_select(emu):
    open_menu(emu)
    emu.press("UP")                         # wraps to QUIT
    emu.run(2)
    assert emu.read("wPauseCursor") == 2
    emu.press("A")
    assert wait_for(emu, lambda: emu.read("hGameState") == STATE_MENU, 30)


def test_pause_menu_screenshot(emu):
    start(emu, "TestPlayShow")
    run_to(emu, 150)
    before = emu.screen()
    emu.pb.memory[emu.addr("wPlayDebugPause")] = 1
    emu.run(8)
    s = emu.screen()
    emu.screenshot(ROOT / "build" / "pause.png")
    white = [y for y in range(JUDGE_LINE) if all(int(s[y, x, :3].sum()) > 600 for x in range(88))]
    assert len(white) == 2 and white[1] - white[0] == 55, "menu frame over the lanes"
    assert 10 <= white[0] <= 40
    # lanes, strip dimmed; panel (window) untouched, but for the level badge
    # (row 1, column 8), which has a lane palette
    assert int(s[LINE, 24:88, :3].sum()) < int(before[LINE, 24:88, :3].sum()) // 2
    assert (s[:8, 88:] == before[:8, 88:]).all()
    assert (s[8:16, 88:152] == before[8:16, 88:152]).all()
    assert int(s[8:16, 152:, :3].sum()) < int(before[8:16, 152:, :3].sum()) // 2


def test_no_key_beams_while_paused(emu):
    start(emu)
    emu.hold("B")
    emu.run(2)
    assert beam_sprites(emu)
    emu.pb.memory[emu.addr("wPlayDebugPause")] = 1
    emu.run(3)
    assert emu.read("wPauseState") == PAUSE_MENU
    assert beam_sprites(emu) == []
    emu.release("B")
