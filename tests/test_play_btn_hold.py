"""Button long notes: songs/test_play_btn_hold.asm.

The same rules as D-pad long notes (test_play_hold.py), with the button as
the key (src/play/playfield.asm: TrackHolds, ResumeButton):
- The head is hit by the button, whatever the D-pad state (each lane is
  judged on its own: the D-pad part of a combination hold is a tap of its
  own).
- A hold completes at its end frame, whether or not it is still held.
- It breaks (Miss) only when its button has been released for more than
  HOLD_DROPOUT = 4 frames in a row, and that release began more than
  HOLD_EARLY = 10 frames before the end.
- Pressing the button again while its hold is still going resumes the hold:
  no sound, nothing judged, unless a new note of that button is in its
  window (then it is hit).
- The other buttons are judged as usual during a button hold.

Timing (see test_play.py): after run_to(n), a button pressed or released is
seen at frame n + 1.
"""
import statistics

import pytest

from test_play import A, BAD, B, GOOD, GREAT, MISS, SEL, hold_at, press_at, run_to, start, state


def completed(emu):
    return emu.read16("wHoldsCompleted")


def misses(emu):
    return state(emu)["counts"][3]


# --- the head and the end -------------------------------------------------------------

@pytest.mark.parametrize("delta, judgment", [(-4, GOOD), (0, GREAT), (2, GREAT), (6, BAD)])
def test_head_is_judged_like_a_note(emu, delta, judgment):
    start(emu, "TestPlayBtnHold")
    hold_at(emu, 60 + delta, "A")
    emu.run(2)
    s = state(emu)
    assert (s["judgment"], s["offset"], s["sound"]) == (judgment, delta, 0)
    run_to(emu, 119)
    emu.release("A")
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == 0


@pytest.mark.parametrize("release_at", [110, 120, 123])
def test_hold_completes_at_its_end(emu, release_at):
    """Released up to 10 frames early, at the end, or held past it (until
    just before the next A note's window)."""
    start(emu, "TestPlayBtnHold")
    hold_at(emu, 60, "A")
    emu.run(2)
    run_to(emu, release_at - 1)
    emu.release("A")
    run_to(emu, 124)
    s = state(emu)
    assert completed(emu) == 1 and misses(emu) == 0
    assert s["combo"] == 2                  # the head, then the completed hold


def test_early_release_breaks_the_hold(emu):
    start(emu, "TestPlayBtnHold")
    hold_at(emu, 60, "A")
    run_to(emu, 89)
    emu.release("A")                        # 30 frames early
    emu.run(4)
    assert misses(emu) == 0                 # a dropout, so far
    emu.run(2)
    s = state(emu)
    assert s["judgment"] == MISS and s["combo"] == 0 and misses(emu) == 1
    run_to(emu, 121)
    assert completed(emu) == 0 and misses(emu) == 1


# --- dropouts -----------------------------------------------------------------------

def play_b_head(emu):
    start(emu, "TestPlayBtnHold")
    hold_at(emu, 180, "B")                  # B hold 180-240 (sound 2)
    emu.run(2)
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 2)
    return misses(emu)


@pytest.mark.parametrize("frames", [1, 4])
def test_short_dropout_keeps_the_hold(emu, frames):
    base = play_b_head(emu)
    combo, requests = state(emu)["combo"], state(emu)["requests"]
    run_to(emu, 195)
    emu.release("B")
    emu.run(frames)
    emu.hold("B")                           # resumes: no sound, nothing judged
    run_to(emu, 205)
    s = state(emu)
    assert s["requests"] == requests and s["combo"] == combo and misses(emu) == base
    press_at(emu, 210, "A")
    run_to(emu, 241)
    emu.release("B")
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == base


@pytest.mark.parametrize("frames", [5, 12])
def test_long_dropout_breaks_the_hold(emu, frames):
    base = play_b_head(emu)
    run_to(emu, 195)
    emu.release("B")
    emu.run(frames)
    emu.hold("B")
    emu.run(2)
    s = state(emu)
    assert s["judgment"] == MISS and s["combo"] == 0 and misses(emu) == base + 1
    run_to(emu, 241)
    emu.release("B")
    emu.run(2)
    assert completed(emu) == 0 and misses(emu) == base + 2   # (and the A at 210)


def test_other_button_during_the_hold(emu):
    """A at 210 during the B hold: hit as usual, and the B hold goes on."""
    base = play_b_head(emu)
    press_at(emu, 210, "A")
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 3)
    run_to(emu, 241)
    emu.release("B")
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == base


def test_pressing_again_near_the_end_hits_the_next_note(emu):
    start(emu, "TestPlayBtnHold")
    hold_at(emu, 60, "A")                   # A hold 60-120, A note at 124
    run_to(emu, 113)
    emu.release("A")                        # 6 early: fine
    hold_at(emu, 119, "A")                  # the hold is still going, but this
    emu.run(2)                              # is the note at 124 (5 early)
    s = state(emu)
    assert (s["judgment"], s["offset"], s["sound"]) == (GOOD, -5, 1)
    emu.release("A")
    run_to(emu, 130)
    assert completed(emu) == 1 and misses(emu) == 0


def test_pressing_again_with_no_note_near_plays_nothing(emu):
    start(emu, "TestPlayBtnHold")
    hold_at(emu, 60, "A")
    run_to(emu, 89)
    emu.release("A")
    emu.run(2)
    requests = state(emu)["requests"]
    emu.hold("A")                           # resumes the hold
    emu.run(2)
    assert state(emu)["requests"] == requests
    run_to(emu, 121)
    emu.release("A")
    assert completed(emu) == 1 and misses(emu) == 0


# --- combination holds, with D-pad holds, missed ---------------------------------------

def test_start_alone_hits_the_start_hold_of_a_left_start_hold(emu):
    """LEFT+START hold = a Left tap and a START hold: START alone hits the
    hold and misses only the tap."""
    start(emu, "TestPlayBtnHold")
    run_to(emu, 290)
    base = misses(emu)
    hold_at(emu, 300, "START")
    emu.run(2)
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 4)
    run_to(emu, 401)
    emu.release("START")
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == base + 1


def test_left_and_start_together(emu):
    start(emu, "TestPlayBtnHold")
    run_to(emu, 290)
    base = misses(emu)
    hold_at(emu, 300, "LEFT", "START")
    emu.run(2)
    emu.release("LEFT")                     # Left is a tap: let go at once
    run_to(emu, 401)
    emu.release("START")
    emu.run(2)
    great = state(emu)["counts"][0]
    assert completed(emu) == 1 and misses(emu) == base and great >= 2


def test_button_hold_during_a_d_pad_hold(emu):
    start(emu, "TestPlayBtnHold")
    run_to(emu, 450)
    base = misses(emu)
    hold_at(emu, 460, "UP")                 # Up hold 460-560
    hold_at(emu, 480, "SELECT")             # SELECT hold 480-540 (UP+SELECT)
    emu.run(2)
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 6)
    run_to(emu, 541)
    emu.release("SELECT")
    run_to(emu, 561)
    emu.release("UP")
    emu.run(2)
    assert completed(emu) == 2 and misses(emu) == base


def test_missed_button_hold_is_one_miss(emu):
    """B never pressed: the hold is one Miss; the A note during it is hit."""
    start(emu, "TestPlayBtnHold")
    run_to(emu, 630)
    base = misses(emu)
    press_at(emu, 670, "A")
    assert misses(emu) == base + 1
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 8)
    run_to(emu, 710)
    assert completed(emu) == 0 and misses(emu) == base + 1


# --- drawing ------------------------------------------------------------------------------

def body_level(emu, xs, y0, y1):
    """Median brightness (R+G+B) of the body's middle column over lines
    y0-y1: ~408 normal (note color), ~600 held (highlight), ~168 dimmed."""
    screen = emu.screen()
    x = xs.start + 8
    return statistics.median(int(screen[y, x, 0]) + int(screen[y, x, 1]) + int(screen[y, x, 2])
                             for y in range(y0, y1))


def test_body_styles(emu):
    """The A hold's body: normal before the head is hit, bright while held,
    dimmed once broken."""
    start(emu, "TestPlayBtnHold")
    run_to(emu, 30)                         # head at line 88, cap near line 6
    assert 380 < body_level(emu, A, 20, 70) < 450
    hold_at(emu, 60, "A")
    run_to(emu, 80)
    assert body_level(emu, A, 60, 120) > 550
    emu.release("A")                        # broken at 86
    run_to(emu, 105)
    assert body_level(emu, A, 100, 120) < 250
    emu.release("A")


def test_body_stays_in_its_lane(emu):
    """Before the A hold reaches the line, its body is in the A lane only."""
    start(emu, "TestPlayBtnHold")
    run_to(emu, 30)
    assert 380 < body_level(emu, A, 20, 70) < 450
    for lane in (SEL, B):
        assert body_level(emu, lane, 20, 70) < 250
