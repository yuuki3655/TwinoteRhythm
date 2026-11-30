"""Options screen (src/menu/options.asm): offset, speed, calibration."""
import pathlib

import pytest

from conftest import STATE_OPTIONS, STATE_TITLE

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Layout (src/menu/menu_gfx.inc)
OFFSET_ROW, SPEED_ROW, CAL_ROW, BACK_ROW, STATUS_ROW = 5, 8, 10, 12, 14
VALUE_END, LT_COL, GT_COL = 15, 12, 18
ITEM_OFFSET, ITEM_SPEED, ITEM_CAL, ITEM_BACK = range(4)
CAL_IDLE, CAL_RUN, CAL_RESULT = range(3)
OPAL_BEAT_ON, OPAL_BEAT_OFF = 2, 3
CAL_COUNT_IN, CAL_TAPS, CAL_BEAT = 4, 8, 40


def map_text(emu, row, col, n):
    a = 0x9800 + row * 32 + col
    return "".join(chr(t) if 0x20 <= t < 0x60 else " " for t in emu.pb.memory[0, a:a + n])


def signed(v):
    return v - 256 if v >= 128 else v


def wait_state(emu, state, frames=60):
    for _ in range(frames):
        emu.run(1)
        if emu.read("hGameState") == state and emu.io(0xFF40) & 0x80:
            emu.run(4)
            return
    raise AssertionError(f"state {emu.read('hGameState')}, wanted {state}")


@pytest.fixture
def opts(emu):
    emu.pb.memory[emu.addr("wOptionsCursor")] = 0
    emu.go_to(STATE_OPTIONS)
    emu.run(4)
    return emu


def tap(emu, *keys, n=1):
    for _ in range(n):
        emu.press(*keys)
        emu.run(2)


def select(emu, item):
    while emu.read("wOptionsCursor") != item:
        tap(emu, "DOWN")


def test_options_show_the_settings(opts):
    assert opts.read("hGameState") == STATE_OPTIONS
    assert map_text(opts, OFFSET_ROW, 2, 6) == "OFFSET"
    assert map_text(opts, SPEED_ROW, 2, 5) == "SPEED"
    assert map_text(opts, CAL_ROW, 2, 9) == "CALIBRATE"
    assert map_text(opts, BACK_ROW, 2, 4) == "BACK"
    off = signed(opts.read("wSettingOffset"))
    assert map_text(opts, OFFSET_ROW, VALUE_END, 2) == f"{abs(off) % 10}F"
    assert map_text(opts, SPEED_ROW, VALUE_END, 1) == str(opts.read("wSettingSpeed"))
    assert map_text(opts, OFFSET_ROW, LT_COL, 1) == "<"
    assert map_text(opts, OFFSET_ROW, GT_COL, 1) == ">"


def test_cursor_moves_and_wraps(opts):
    tap(opts, "DOWN")
    assert opts.read("wOptionsCursor") == ITEM_SPEED
    assert map_text(opts, SPEED_ROW, LT_COL, 1) == "<"
    assert map_text(opts, OFFSET_ROW, LT_COL, 1) == " "
    tap(opts, "DOWN", n=3)
    assert opts.read("wOptionsCursor") == ITEM_OFFSET
    tap(opts, "UP")
    assert opts.read("wOptionsCursor") == ITEM_BACK


def test_offset_changes_and_clamps(opts):
    opts.pb.memory[opts.addr("wSettingOffset")] = 0
    tap(opts, "RIGHT", n=3)
    assert signed(opts.read("wSettingOffset")) == 3
    opts.run(2)
    assert map_text(opts, OFFSET_ROW, VALUE_END - 2, 4) == " +3F"
    assert map_text(opts, OFFSET_ROW + 1, VALUE_END - 3, 6) == " +50MS"
    tap(opts, "LEFT", n=5)
    assert signed(opts.read("wSettingOffset")) == -2
    opts.run(2)
    assert map_text(opts, OFFSET_ROW, VALUE_END - 2, 4) == " -2F"
    assert map_text(opts, OFFSET_ROW + 1, VALUE_END - 3, 6) == " -34MS"
    # holding repeats, and the value stops at -20
    opts.hold("LEFT")
    opts.run(200)
    opts.release("LEFT")
    opts.run(3)
    assert signed(opts.read("wSettingOffset")) == -20
    assert map_text(opts, OFFSET_ROW, VALUE_END - 2, 4) == "-20F"
    assert map_text(opts, OFFSET_ROW + 1, VALUE_END - 3, 6) == "-335MS"
    opts.hold("RIGHT")
    opts.run(300)
    opts.release("RIGHT")
    opts.run(3)
    assert signed(opts.read("wSettingOffset")) == 20


def test_speed_changes_and_clamps(opts):
    select(opts, ITEM_SPEED)
    opts.pb.memory[opts.addr("wSettingSpeed")] = 5
    tap(opts, "RIGHT", n=2)
    assert opts.read("wSettingSpeed") == 7
    assert map_text(opts, SPEED_ROW, VALUE_END, 1) == "7"
    tap(opts, "RIGHT", n=5)
    assert opts.read("wSettingSpeed") == 9
    tap(opts, "LEFT", n=12)
    assert opts.read("wSettingSpeed") == 1
    assert map_text(opts, SPEED_ROW, VALUE_END, 1) == "1"


@pytest.mark.parametrize("how", ["B", "BACK"])
def test_leaving_saves_settings(opts, how):
    saves = opts.read("wSettingsSaves")
    tap(opts, "RIGHT")
    if how == "B":
        opts.press("B")
    else:
        select(opts, ITEM_BACK)
        opts.press("A")
    wait_state(opts, STATE_TITLE)
    assert opts.read("wSettingsSaves") == saves + 1


# --- calibration ---------------------------------------------------------------
def start_calibration(emu):
    select(emu, ITEM_CAL)
    emu.press("A")
    emu.run(1)
    assert emu.read("wCalState") == CAL_RUN


def next_click(emu):
    """Run until the next metronome click; return its frame (hFrameCounter)."""
    beats = emu.read("wCalBeats")
    for _ in range(60):
        emu.run(1)
        if emu.read("wCalBeats") != beats:
            return emu.read16("wCalLast")
    raise AssertionError("no click")


def tap_at(emu, frame):
    """Press A so that the game reads it at hFrameCounter == frame."""
    while emu.read16("hFrameCounter") < frame - 1:
        emu.run(1)
    emu.hold("A")
    emu.run(1)
    emu.release("A")


def calibrate(emu, offsets):
    """Tap once per click at click + offset (negative = early). The clicks
    come every CAL_BEAT frames after the last count-in click."""
    start_calibration(emu)
    for _ in range(CAL_COUNT_IN):
        last = next_click(emu)
    for k, off in enumerate(offsets):
        tap_at(emu, last + CAL_BEAT * (k + 1) + off)
        assert emu.read("wCalTaps") == k + 1
        assert signed(emu.read("wCalLastDiff")) == off
    emu.run(2)


@pytest.mark.parametrize("offset", [0, 3, -4, 12])
def test_calibration_measures_the_offset(opts, offset):
    trig = opts.read("wAudioTrigCount", 4)
    calibrate(opts, [offset] * CAL_TAPS)
    assert opts.read("wCalState") == CAL_RESULT
    assert abs(signed(opts.read("wCalResult")) - offset) <= 1
    assert opts.read("wAudioTrigCount", 4) != trig, "the clicks play on the noise channel"
    sign = "+" if offset > 0 else "-" if offset < 0 else " "
    assert map_text(opts, STATUS_ROW, 2, 6) == "RESULT"
    assert map_text(opts, STATUS_ROW, 8, 4) == f"{sign}{abs(offset)}F".rjust(4)
    if offset == 3:
        opts.screenshot(ROOT / "build" / "options.png")
    # A keeps it
    opts.press("A")
    opts.run(3)
    assert opts.read("wCalState") == CAL_IDLE
    assert signed(opts.read("wSettingOffset")) == offset


def test_calibration_averages_and_rounds(opts):
    taps = [2, 3, 4, 5, 2, 3, 4, 6]        # mean 3.625 -> 4
    calibrate(opts, taps)
    assert signed(opts.read("wCalResult")) == round(sum(taps) / len(taps))


def test_calibration_result_can_be_discarded(opts):
    opts.pb.memory[opts.addr("wSettingOffset")] = 2
    calibrate(opts, [-6] * CAL_TAPS)
    assert signed(opts.read("wCalResult")) == -6
    opts.press("B")
    opts.run(3)
    assert opts.read("wCalState") == CAL_IDLE
    assert signed(opts.read("wSettingOffset")) == 2
    assert opts.read("hGameState") == STATE_OPTIONS


def test_calibration_can_be_cancelled(opts):
    start_calibration(opts)
    next_click(opts)
    opts.press("B")
    opts.run(3)
    assert opts.read("wCalState") == CAL_IDLE
    assert opts.read("hGameState") == STATE_OPTIONS


def test_taps_during_count_in_are_ignored(opts):
    start_calibration(opts)
    click = next_click(opts)
    tap_at(opts, click + 2)
    assert opts.read("wCalTaps") == 0


def test_beat_marker_flashes_with_the_click(opts):
    start_calibration(opts)
    next_click(opts)
    opts.run(1)
    oam = opts.addr("wShadowOAM")
    m = opts.pb.memory
    assert m[oam + 4] != 0, "marker visible"
    assert m[oam + 4 + 3] & 7 == OPAL_BEAT_ON
    opts.run(12)
    assert m[oam + 4 + 3] & 7 == OPAL_BEAT_OFF, "marker dims between clicks"
    opts.screenshot(ROOT / "build" / "options_calibrate.png")
