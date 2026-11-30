"""Forgiving long notes: songs/test_play_hold.asm.

Rules (src/play/playfield.asm: TrackHolds, ResumeHolds, PressButton):
- A hold completes at its end frame, whether or not it is still held.
- It breaks (Miss) only when its direction has been released for more than
  HOLD_DROPOUT = 4 frames in a row, and that release began more than
  HOLD_EARLY = 10 frames before the end.
- Pressing the direction again while its hold is still going resumes the hold:
  no sound, nothing judged (unless a new note of that direction is in its
  window).
- Each lane is judged on its own: a button note is hit by its button whatever
  the D-pad state (an exact combo first, then the earliest note with that
  button), so near a hold's end, at its head (e.g. A a moment before Right on
  a RIGHT+A head), during a dropout and on a missed hold the button notes
  are still hit and play their own sound. The hold head itself is still hit
  only by pressing the direction.
- A missed hold (head not hit) or a broken one is judged once (Miss).

Timing (see test_play.py): after run_to(n), a button pressed or released is
seen at frame n + 1.
"""
import pytest

from test_play import BAD, GOOD, GREAT, MISS, hold_at, press_at, run_to, start, state


def completed(emu):
    return emu.read16("wHoldsCompleted")


def misses(emu):
    return state(emu)["counts"][3]


# --- release late: a button note on / after the end frame, direction still held ---

@pytest.mark.parametrize("delta, judgment", [(-4, GOOD), (0, GREAT), (1, GREAT), (5, GOOD), (8, BAD)])
def test_button_note_at_the_end_with_direction_still_held(emu, delta, judgment):
    start(emu, "TestPlayHold")
    hold_at(emu, 60, "UP")                  # Up hold 60-120 (sound 0)
    press_at(emu, 120 + delta, "B")         # B at 120 has no Up: UP+B is pressed
    s = state(emu)
    assert (s["judgment"], s["offset"], s["sound"]) == (judgment, delta, 1)
    assert s["counts"][3] == 0
    run_to(emu, 130)
    emu.release("UP")
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == 0


def test_direction_held_long_after_the_end_is_an_extra_direction(emu):
    """Up held long after its hold: an extra direction, which is fine. The
    Down hold was not played (missed), so Down is free: A hits DOWN+A."""
    start(emu, "TestPlayHold")
    hold_at(emu, 60, "UP")
    run_to(emu, 200)                        # the B at 120 was missed
    press_at(emu, 236, "A")                 # UP+A
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 3)
    emu.release("UP")


# --- release early: a button note near the end that includes the direction -------

def test_button_note_near_the_end_after_an_early_release(emu):
    start(emu, "TestPlayHold")
    hold_at(emu, 180, "DOWN")               # Down hold 180-240 (sound 2)
    emu.run(2)
    base = misses(emu)
    run_to(emu, 231)
    emu.release("DOWN")                     # 8 frames early: fine
    press_at(emu, 236, "A")                 # the note is DOWN+A
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 3)
    run_to(emu, 245)
    assert completed(emu) == 1 and misses(emu) == base


# --- dropouts -----------------------------------------------------------------------

def play_left_head(emu):
    """Start, hold Left at 300 (hold 300-400), hit LEFT+B at 330."""
    start(emu, "TestPlayHold")
    hold_at(emu, 300, "LEFT")
    press_at(emu, 330, "B")
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 5)
    return misses(emu)


@pytest.mark.parametrize("extra", ["UP", "DOWN"])
def test_hold_played_on_a_diagonal(emu, extra):
    """Left hold 300-400 held as Up+Left (or Down+Left): the LEFT+B notes on
    it are hit (the extra direction is fine) and the hold completes."""
    start(emu, "TestPlayHold")
    hold_at(emu, 300, "LEFT", extra)
    emu.run(2)
    base = misses(emu)
    for f, sound in ((330, 5), (360, 6)):
        press_at(emu, f, "B")
        s = state(emu)
        assert (s["judgment"], s["sound"]) == (GREAT, sound)
    run_to(emu, 401)
    emu.release("LEFT", extra)
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == base


@pytest.mark.parametrize("frames", [1, 2, 3, 4])
def test_short_dropout_keeps_the_hold(emu, frames):
    base = play_left_head(emu)
    combo, requests = state(emu)["combo"], state(emu)["requests"]
    run_to(emu, 340)
    emu.release("LEFT")
    emu.run(frames)
    emu.hold("LEFT")                        # resumes: no sound, nothing judged
    run_to(emu, 350)
    s = state(emu)
    assert s["requests"] == requests and s["combo"] == combo and misses(emu) == base
    press_at(emu, 360, "B")
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 6)
    run_to(emu, 401)
    emu.release("LEFT")
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == base


@pytest.mark.parametrize("frames", [5, 12])
def test_long_dropout_breaks_the_hold(emu, frames):
    base = play_left_head(emu)
    run_to(emu, 340)
    emu.release("LEFT")
    emu.run(frames)
    emu.hold("LEFT")
    emu.run(2)
    s = state(emu)
    assert s["judgment"] == MISS and s["combo"] == 0 and misses(emu) == base + 1
    run_to(emu, 401)
    emu.release("LEFT")
    emu.run(2)
    assert completed(emu) == 0


def test_button_notes_on_a_broken_hold_are_judged_on_their_own(emu):
    """A broken hold is one Miss: the LEFT+B note after it is hit with B alone."""
    base = play_left_head(emu)
    run_to(emu, 340)
    emu.release("LEFT")                     # for good: the hold breaks
    run_to(emu, 350)
    assert misses(emu) == base + 1
    press_at(emu, 360, "B")                 # the note is LEFT+B
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 6)
    run_to(emu, 401)
    assert completed(emu) == 0 and misses(emu) == base + 1


def test_button_notes_on_a_missed_hold_are_judged_on_their_own(emu):
    """Left never pressed: the hold head is one Miss, its LEFT+B notes are hit
    with B alone and play their own sound."""
    start(emu, "TestPlayHold")
    run_to(emu, 290)
    base = misses(emu)
    press_at(emu, 330, "B")
    assert misses(emu) == base + 1          # the hold head (300)
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 5)
    press_at(emu, 360, "B")
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 6)
    run_to(emu, 401)
    assert completed(emu) == 0 and misses(emu) == base + 1


def test_button_note_during_a_momentary_release(emu):
    base = play_left_head(emu)
    run_to(emu, 358)
    emu.release("LEFT")                     # released at 359-361
    press_at(emu, 360, "B")                 # the note is LEFT+B
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 6)
    requests = s["requests"]
    emu.hold("LEFT")
    run_to(emu, 370)
    assert state(emu)["requests"] == requests, "resuming the hold plays nothing"
    run_to(emu, 401)
    emu.release("LEFT")
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == base


def test_pressing_again_near_the_end_hits_the_next_tap(emu):
    start(emu, "TestPlayHold")
    hold_at(emu, 600, "UP")                 # Up hold 600-660, Up tap at 664
    emu.run(2)
    base = misses(emu)
    run_to(emu, 654)
    emu.release("UP")                       # 5 early: fine
    hold_at(emu, 659, "UP")                 # the hold is still going, but this
    emu.run(1)                              # is the tap at 664 (5 early)
    s = state(emu)
    assert (s["judgment"], s["offset"], s["sound"]) == (GOOD, -5, 8)
    run_to(emu, 670)
    emu.release("UP")
    assert completed(emu) == 1 and misses(emu) == base


# --- at the head: the button a moment before the direction ---------------------------

@pytest.mark.parametrize("gap", [1, 3, 6])
def test_button_just_before_the_direction_at_a_hold_head(emu, gap):
    """Right hold 720-780 with a RIGHT+A note on its head: A on time, Right
    `gap` frames later (players press both "together"; one comes first)."""
    start(emu, "TestPlayHold")
    run_to(emu, 700)
    before = state(emu)
    hold_at(emu, 720, "A")                  # no Right held yet: A alone
    hold_at(emu, 720 + gap, "RIGHT")        # the head, `gap` frames late
    emu.run(2)
    emu.release("A")
    s = state(emu)
    head = {1: GREAT, 3: GOOD, 6: BAD}[gap]  # windows +-2, +-5, +-8
    assert (s["judgment"], s["offset"], s["sound"]) == (head, gap, 9)
    assert s["counts"][3] == before["counts"][3], "the RIGHT+A note was hit"
    assert sum(s["counts"][:3]) - sum(before["counts"][:3]) == 2
    assert s["requests"] - before["requests"] == 2      # sounds 10 (A), 9 (head)
    run_to(emu, 785)
    emu.release("RIGHT")
    emu.run(2)
    assert completed(emu) == 1 and misses(emu) == before["counts"][3]


def test_the_head_must_still_be_played(emu):
    """A alone hits the RIGHT+A note, but the hold head is missed without Right."""
    start(emu, "TestPlayHold")
    run_to(emu, 700)
    base = misses(emu)
    press_at(emu, 720, "A")
    assert state(emu)["sound"] == 10
    run_to(emu, 740)
    assert misses(emu) == base + 1 and completed(emu) == 0


def test_a_button_long_before_the_head_does_not_count_the_direction(emu):
    start(emu, "TestPlayHold")
    run_to(emu, 700)
    before = state(emu)["counts"]
    press_at(emu, 710, "A")                 # 10 frames early: outside the window
    s = state(emu)
    assert s["counts"] == before and s["sound"] != 10


def test_one_hold_ending_as_the_next_starts(emu):
    """Down hold 840-900, then a Right hold 900-960 with RIGHT+B on its head.
    B comes while Down is still held and before Right: Down (just ended) and
    Right (head waiting) are both free, at once."""
    start(emu, "TestPlayHold")
    hold_at(emu, 840, "DOWN")
    run_to(emu, 880)
    before = state(emu)
    hold_at(emu, 899, "B")                  # Down still held, no Right: DOWN+B
    hold_at(emu, 902, "RIGHT")
    emu.release("DOWN")
    emu.run(2)
    emu.release("B")
    s = state(emu)
    assert s["counts"][3] == before["counts"][3], "the RIGHT+B note was hit"
    assert sum(s["counts"][:3]) - sum(before["counts"][:3]) == 2   # note + Right head
    run_to(emu, 965)
    emu.release("RIGHT")
    emu.run(2)
    assert completed(emu) == 2 and misses(emu) == before["counts"][3]
