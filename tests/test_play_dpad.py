"""Several D-pad directions newly pressed in the same frame, and each lane
judged on its own: a combination note is a D-pad tap (or hold head) and a
button note, and a button note is hit by its button whatever the D-pad state
(songs/test_play_dpad.asm)."""
import pytest

from test_play import BAD, GREAT, hold_at, press_at, run_to, start, state


def run_until(emu, n):
    """Run until wSongFrame == n (a press made now is judged at n + 1)."""
    for _ in range(600):
        if emu.read16("wSongFrame") == n:
            return
        emu.run(1)
    raise AssertionError(f"never reached frame {n}")


def counts(emu):
    return [emu.read16("wJudgeCounts", 2 * i) for i in range(4)]


def test_hold_and_tap_starting_together_are_both_hit(emu):
    emu.start_song("TestPlayDpad", settle=0)
    run_until(emu, 99)
    emu.hold("LEFT", "UP")
    emu.run(2)
    emu.release("UP")
    great, good, bad, miss = counts(emu)
    assert great == 2 and miss == 0, "hold head and Up tap"
    run_until(emu, 159)
    emu.release("LEFT")
    emu.run(10)
    assert emu.read16("wHoldsCompleted") == 1
    assert counts(emu)[3] == 0


def test_two_direction_tap_is_one_note(emu):
    emu.start_song("TestPlayDpad", settle=0)
    run_until(emu, 99)                      # play the first part cleanly
    emu.hold("LEFT", "UP")
    emu.run(2)
    emu.release("UP")
    run_until(emu, 159)
    emu.release("LEFT")
    run_until(emu, 219)
    emu.hold("UP", "RIGHT")
    emu.run(2)
    emu.release("UP", "RIGHT")
    emu.run(20)
    great, good, bad, miss = counts(emu)
    assert (great, miss) == (3, 0)          # hold head, Up tap, diagonal
    assert emu.read16("wHoldsCompleted") == 1


# --- a combination note: two notes, one per lane ---------------------------------
# Left tap + LEFT+A at 320 (sounds 1, 2); Left hold 380-440 + LEFT+A at 380 (3, 4).
# A alone hits the A note, and only the D-pad note is missed (and the reverse).


def test_a_alone_hits_the_a_note_next_to_a_tap(emu):
    start(emu, "TestPlayDpad")
    run_to(emu, 300)
    before = state(emu)["counts"]
    press_at(emu, 320, "A")
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 2)
    run_to(emu, 340)
    after = state(emu)["counts"]
    assert after[0] == before[0] + 1, "the A note"
    assert after[3] == before[3] + 1, "only the Left tap is missed"


def test_left_alone_hits_the_tap_and_misses_the_a_note(emu):
    start(emu, "TestPlayDpad")
    run_to(emu, 300)
    before = state(emu)["counts"]
    press_at(emu, 320, "LEFT")
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 1)
    run_to(emu, 340)
    after = state(emu)["counts"]
    assert after[0] == before[0] + 1 and after[3] == before[3] + 1


def test_left_and_a_together_hit_both(emu):
    start(emu, "TestPlayDpad")
    run_to(emu, 300)
    before = state(emu)["counts"]
    press_at(emu, 320, "LEFT", "A")
    run_to(emu, 340)
    after = state(emu)["counts"]
    assert after[0] == before[0] + 2 and after[3] == before[3]


@pytest.mark.parametrize("a_at, judgment", [(321, GREAT), (327, BAD)])
def test_left_hit_and_let_go_before_a(emu, a_at, judgment):
    """Left a moment early, released, then A: both are hit."""
    start(emu, "TestPlayDpad")
    run_to(emu, 300)
    before = state(emu)["counts"]
    press_at(emu, 318, "LEFT", frames=1)    # the tap, 2 frames early
    emu.run(1)                              # Left is up again
    press_at(emu, a_at, "A")
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (judgment, 2)
    run_to(emu, 340)
    after = state(emu)["counts"]
    assert sum(after[:3]) == sum(before[:3]) + 2 and after[3] == before[3]


def test_a_after_the_window_hits_nothing(emu):
    start(emu, "TestPlayDpad")
    run_to(emu, 300)
    press_at(emu, 320, "LEFT", frames=1)
    run_to(emu, 329)                        # the A note is missed at 329
    before = state(emu)["counts"]
    press_at(emu, 330, "A")
    s = state(emu)
    assert s["counts"] == before and s["sound"] != 2


def test_a_before_the_window_hits_nothing(emu):
    start(emu, "TestPlayDpad")
    run_to(emu, 300)
    before = state(emu)["counts"]
    press_at(emu, 310, "A")                 # 10 frames early: outside +-8
    s = state(emu)
    assert s["counts"] == before and s["sound"] != 2


def test_a_alone_hits_the_a_note_on_a_left_hold_head(emu):
    start(emu, "TestPlayDpad")
    run_to(emu, 360)
    before = state(emu)["counts"]
    press_at(emu, 380, "A")
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 4)
    run_to(emu, 400)
    after = state(emu)["counts"]
    assert after[0] == before[0] + 1, "the LEFT+A note"
    assert after[3] == before[3] + 1, "only the hold head is missed"
    assert emu.read16("wHoldsCompleted") == 0


def test_a_then_left_on_a_left_hold_head_hits_both(emu):
    start(emu, "TestPlayDpad")
    run_to(emu, 360)
    before = state(emu)["counts"]
    press_at(emu, 380, "A")
    hold_at(emu, 382, "LEFT")               # the head, 2 frames late
    run_to(emu, 445)
    emu.release("LEFT")
    emu.run(2)
    after = state(emu)["counts"]
    assert sum(after[:3]) == sum(before[:3]) + 2 and after[3] == before[3]
    assert emu.read16("wHoldsCompleted") == 1


# --- UP+LEFT+A at 480: a diagonal tap (sound 6) and an A note (sound 5) ---------

@pytest.mark.parametrize("held, tap_hit", [
    (("UP", "LEFT"), True),
    ((), False),                            # A alone: the A note only
    (("UP",), False),                       # a diagonal tap needs both directions
    (("UP", "RIGHT"), False),               # the other diagonal
])
def test_a_of_a_diagonal_combination_note(emu, held, tap_hit):
    start(emu, "TestPlayDpad")
    run_to(emu, 460)
    before = state(emu)["counts"]
    if held:
        hold_at(emu, 478, *held)
    press_at(emu, 480, "A")
    s = state(emu)
    assert (s["judgment"], s["sound"]) == (GREAT, 5), "the A note is hit"
    if held:
        emu.release(*held)
    run_to(emu, 500)
    after = state(emu)["counts"]
    assert sum(after[:3]) == sum(before[:3]) + (2 if tap_hit else 1)
    assert after[3] == before[3] + (0 if tap_hit else 1)


def test_diagonal_alone_hits_the_tap_and_misses_the_a(emu):
    start(emu, "TestPlayDpad")
    run_to(emu, 460)
    before = state(emu)["counts"]
    press_at(emu, 480, "UP", "LEFT")
    assert (state(emu)["judgment"], state(emu)["sound"]) == (GREAT, 6)
    run_to(emu, 500)
    after = state(emu)["counts"]
    assert after[0] == before[0] + 1 and after[3] == before[3] + 1


# --- two long notes at once: Up 520-640, Right 560-620 ---------------------------

def test_up_long_note_keeps_going_when_the_right_one_is_missed(emu):
    start(emu, "TestPlayDpad")
    hold_at(emu, 520, "UP")
    emu.run(2)
    before = state(emu)["counts"]
    run_to(emu, 645)                        # Right never pressed
    emu.release("UP")
    emu.run(2)
    after = state(emu)["counts"]
    assert after[3] == before[3] + 1, "only the Right long note is missed"
    assert emu.read16("wHoldsCompleted") == 1, "the Up long note completes"


def test_up_and_right_long_notes_together(emu):
    start(emu, "TestPlayDpad")
    hold_at(emu, 520, "UP")
    hold_at(emu, 560, "RIGHT")
    emu.run(2)
    before = state(emu)["counts"]
    run_to(emu, 622)
    emu.release("RIGHT")
    run_to(emu, 642)
    emu.release("UP")
    emu.run(2)
    assert state(emu)["counts"][3] == before[3]
    assert emu.read16("wHoldsCompleted") == 2


# --- SELECT and START: LEFT+SELECT at 720 (sound 8), DOWN+RIGHT+START at 780 (9) ---

@pytest.mark.parametrize("f, button, dirs, sound", [
    (720, "SELECT", ("LEFT",), 8),
    (780, "START", ("DOWN", "RIGHT"), 9),
])
def test_select_and_start_combination_notes_are_two_notes(emu, f, button, dirs, sound):
    for presses, hits in (((button,), 1), (dirs, 1), (dirs + (button,), 2)):
        start(emu, "TestPlayDpad")
        run_to(emu, f - 20)
        before = state(emu)["counts"]
        press_at(emu, f, *presses)
        if button in presses:
            assert state(emu)["sound"] == sound, presses
        run_to(emu, f + 20)
        after = state(emu)["counts"]
        assert sum(after[:3]) == sum(before[:3]) + hits, presses
        assert after[3] == before[3] + 2 - hits, presses
