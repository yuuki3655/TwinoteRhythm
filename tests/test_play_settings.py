"""Playfield settings: timing offset and scroll speed (read at PlayfieldStartSong).

wSettingOffset (signed frames): notes are judged and drawn against
wSongFrame - offset. wSettingSpeed 1-9: scroll speed (SpeedTable in
src/play/playfield.asm; 5 = 1.25 px/frame, the default). The tests write the
settings to WRAM before starting a song. Songs: songs/test_play*.asm.
"""
import pytest

from conftest import BOOT_FRAMES, STATE_MENU, Emu
from test_play import (AUTO_PAUSE, B, GOOD, GREAT, JUDGE_LINE, PAUSE_MENU, SOUND_NONE, STATE_PLAY,
                       STATE_RESULTS, bright_rows, frame, hold_at, misses, press_at, run_to,
                       start, state, wait_for)

SPEEDS = {1: 0x00C0, 2: 0x00E0, 3: 0x0100, 4: 0x0120, 5: 0x0140,
          6: 0x0170, 7: 0x01A0, 8: 0x01D0, 9: 0x0200}


def P(f, speed=0x0140):
    return (f * speed) >> 8


def settings(emu, offset=0, speed=5):
    emu.pb.memory[emu.addr("wSettingOffset")] = offset & 0xFF
    emu.pb.memory[emu.addr("wSettingSpeed")] = speed


def signed16(v):
    return v - 0x10000 if v & 0x8000 else v


def note_bottom(emu):
    rows = bright_rows(emu.screen(), B)
    assert rows, f"no B note on screen at frame {frame(emu)}"
    return rows[-1]


# --- defaults ---------------------------------------------------------------------

def test_defaults(emu):
    assert (emu.read("wSettingOffset"), emu.read("wSettingSpeed")) == (0, 5)
    start(emu)
    assert emu.read16("wSpeed") == 0x0140 and emu.read16("wOffset") == 0
    assert emu.read16("wSongLength") == 1200


@pytest.mark.parametrize("setting", sorted(SPEEDS))
def test_speed_table(emu, setting):
    settings(emu, speed=setting)
    start(emu)
    assert emu.read16("wSpeed") == SPEEDS[setting]


@pytest.mark.parametrize("offset, speed", [(21, 0), (-21, 10), (0x80, 0xFF)])
def test_out_of_range_settings_use_defaults(emu, offset, speed):
    settings(emu, offset, speed)
    start(emu)
    assert emu.read16("wSpeed") == 0x0140 and emu.read16("wOffset") == 0


# --- offset: judgment ---------------------------------------------------------------

@pytest.mark.parametrize("offset", [3, 6, 15, 20, -6, -20])
def test_press_offset_frames_late_is_great(emu, offset):
    settings(emu, offset)
    start(emu)
    assert emu.read16("wOffset") == offset & 0xFFFF
    press_at(emu, 120 + offset, "B")
    s = state(emu)
    assert s["judgment"] == GREAT and s["offset"] == 0 and s["combo"] == 1


def test_offset_moves_the_window(emu):
    settings(emu, 4)
    start(emu)
    press_at(emu, 120, "B")                 # on the music's beat = 4 frames early
    s = state(emu)
    assert s["judgment"] == GOOD and s["offset"] == -4


def test_offset_press_on_the_music_misses_the_window(emu):
    settings(emu, 10)
    start(emu)
    press_at(emu, 120, "B")                 # 10 early: outside +-8
    assert state(emu)["judgment"] == 0
    press_at(emu, 132, "B")
    s = state(emu)
    assert s["judgment"] == GREAT and s["offset"] == 2


def test_now_is_song_frame_minus_offset(emu):
    settings(emu, 20)
    start(emu)
    assert signed16(emu.read16("wNow")) == frame(emu) - 20     # negative at the start
    run_to(emu, 50)
    emu.run(1)
    assert signed16(emu.read16("wNow")) in (frame(emu) - 20, frame(emu) - 21)


def test_miss_with_offset(emu):
    settings(emu, 10)
    start(emu)
    run_to(emu, 138)                        # note 120 + offset 10 + window 8
    assert state(emu)["judgment"] == 0
    run_to(emu, 140)
    assert state(emu)["counts"] == [0, 0, 0, 1]


def test_hold_with_offset(emu):
    settings(emu, 8)
    start(emu)
    hold_at(emu, 488, "UP")
    emu.run(2)
    assert state(emu)["judgment"] == GREAT and state(emu)["sound"] == 6
    press_at(emu, 517, "A")                 # UP+A note at 510
    assert state(emu)["sound"] == 8
    press_at(emu, 520, "LEFT")              # Left tap at 510
    assert state(emu)["sound"] == 7
    run_to(emu, 553)
    emu.release("UP")
    emu.run(2)
    assert emu.read16("wHoldsCompleted") == 1
    assert state(emu)["combo"] == 4


def test_hold_with_offset_released_early_breaks(emu):
    settings(emu, -8)
    start(emu)
    hold_at(emu, 472, "UP")
    run_to(emu, 520)                        # end 540 - 8 = 532: 12 early
    emu.release("UP")
    emu.run(6)
    assert emu.read16("wHoldsCompleted") == 0 and state(emu)["combo"] == 0


def test_keysound_event_with_offset(emu):
    settings(emu, 10)
    start(emu)
    press_at(emu, 400, "RIGHT")
    hold_at(emu, 700, "DOWN")
    press_at(emu, 728, "A")                 # judged time 718: not set yet
    assert state(emu)["sound"] == SOUND_NONE
    press_at(emu, 732, "A")                 # 722: set to sound 10 at 720
    assert state(emu)["sound"] == 10
    emu.release("DOWN")


# --- offset: song end, auto-pause -----------------------------------------------------

def test_song_end_waits_for_a_positive_offset(emu):
    settings(emu, 15)
    start(emu, "TestPlayEnd")
    assert emu.read16("wSongLength") == 715
    run_to(emu, 712)
    assert emu.read("hGameState") == STATE_PLAY
    assert wait_for(emu, lambda: emu.read("hGameState") == STATE_RESULTS, 30)


def test_song_end_with_a_negative_offset(emu):
    settings(emu, -15)
    start(emu, "TestPlayEnd")
    assert emu.read16("wSongLength") == 700
    run_to(emu, 690)
    assert emu.read("hGameState") == STATE_PLAY
    assert wait_for(emu, lambda: emu.read("hGameState") == STATE_RESULTS, 30)


def test_auto_pause_with_offset(emu):
    settings(emu, 20)
    start(emu, "TestPlayLong")
    press_at(emu, 420, "DOWN")              # (silent) B notes every 30 frames from 420
    before = misses(emu)
    assert wait_for(emu, lambda: misses(emu) > before, 60)
    first_miss = frame(emu)
    assert first_miss - 449 in (0, 1)       # 420 + offset 20 + window 8, + 1
    assert wait_for(emu, lambda: emu.read("wPauseState") == PAUSE_MENU, AUTO_PAUSE + 30)
    assert abs(frame(emu) - (first_miss + AUTO_PAUSE)) <= 3


# --- offset: drawing --------------------------------------------------------------------

@pytest.mark.parametrize("offset", [12, -12, 20])
def test_notes_drawn_offset_frames_later(emu, offset):
    settings(emu, offset)
    start(emu)
    for n in (70, 100, 110, 118):
        run_to(emu, n)
        # the picture of frame n - 1, as if now were n - 1 - offset
        expected = JUDGE_LINE - 1 - (P(120) - P(n - 1 - offset))
        if expected > JUDGE_LINE - 2:
            continue                        # below the judgment line already
        assert abs(note_bottom(emu) - expected) <= 1, n


def test_offset_picture_equals_default_picture_offset_frames_earlier(emu, rom):
    offset = 12
    ref = Emu(rom)
    try:
        ref.run(BOOT_FRAMES)
        if ref.read("hGameState") != STATE_MENU:
            ref.go_to(STATE_MENU)
        start(ref)
        settings(emu, offset)
        start(emu)
        for n in (60, 110, 200, 430):       # 430: Up tap (420) in the D-pad lane
            run_to(ref, n)
            run_to(emu, n + offset)
            lanes, lanes_ref = emu.screen()[:JUDGE_LINE + 1, :88], ref.screen()[:JUDGE_LINE + 1, :88]
            assert (lanes == lanes_ref).all(), n
    finally:
        ref.stop()


# --- speed ----------------------------------------------------------------------------

@pytest.mark.parametrize("setting", [1, 5, 9])
def test_speed_moves_the_note(emu, setting):
    settings(emu, speed=setting)
    start(emu)
    speed = SPEEDS[setting]
    last = None
    for n in (70, 90, 110, 118):
        run_to(emu, n)
        y = note_bottom(emu)
        expected = JUDGE_LINE - 1 - (P(120, speed) - P(n - 1, speed))
        assert abs(y - expected) <= 1, n
        if last is not None:
            assert y > last
        last = y


def test_faster_speed_note_is_higher_at_the_same_frame(rom):
    ys = {}
    for setting in (1, 5, 9):
        e = Emu(rom)
        try:
            e.run(BOOT_FRAMES)
            settings(e, speed=setting)
            start(e)
            run_to(e, 80)
            ys[setting] = note_bottom(e)
        finally:
            e.stop()
    assert ys[9] < ys[5] < ys[1]
    assert ys[1] - ys[9] > 40


@pytest.mark.parametrize("setting", [1, 9])
def test_speed_does_not_change_judgment(emu, setting):
    settings(emu, speed=setting)
    start(emu)
    press_at(emu, 120, "B")
    assert state(emu)["judgment"] == GREAT
    press_at(emu, 183, "A")
    s = state(emu)
    assert s["judgment"] == GOOD and s["offset"] == 3


@pytest.mark.parametrize("setting", [1, 9])
def test_busy_chart_same_misses_at_any_speed(rom, setting):
    """Every note of the busy chart is loaded and missed, whatever the speed."""
    counts = {}
    for s in (5, setting):
        e = Emu(rom)
        try:
            e.run(BOOT_FRAMES)
            settings(e, speed=s)
            start(e, "TestPlayShow")
            for f in range(100, 700, 100):
                run_to(e, f)
                counts.setdefault(s, []).append(misses(e))
        finally:
            e.stop()
    assert counts[setting] == counts[5]
    assert counts[5][-1] > 0
