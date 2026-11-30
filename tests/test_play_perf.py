"""Per-frame CPU time of the play screen.

The main loop runs PlayfieldUpdate (then SceneUpdate) once per frame; if
PlayfieldUpdate has not finished preparing the next VBlank's uploads when
that VBlank comes, the uploads wait a frame and the next UpdateTail still
finds wVBReady set (an "overrun"). A perfect autoplay of every songc song
(expansion songs too) must (almost) never overrun.

Also the keysound scans that are spread over several frames
(songs/test_play_ks.asm): the result is the same as scanning at once.
"""
import pytest

from conftest import STATE_RESULTS
from test_play import press_at, run_to, start, state
from test_songs import CASES, DIFF_IDS, Chart, autoplay, case_id, song_emu  # noqa: F401 (fixture)

MAX_OVERRUNS = 2


def count_overruns(emu):
    """Hook UpdateTail: count the frames that find last frame's uploads still waiting."""
    count = {"overruns": 0, "frames": 0}
    ready = emu.addr("wVBReady")

    def hook(_):
        count["frames"] += 1
        if emu.pb.memory[ready]:
            count["overruns"] += 1

    emu.pb.hook_register(0, emu.addr("UpdateTail"), hook, None)
    return count


@pytest.mark.parametrize("case", CASES, ids=case_id)
def test_perfect_play_has_no_overruns(song_emu, case):
    """Every songc song, the expansions' too (a custom scene runs its own
    code every frame: it must fit as well)."""
    emu = song_emu
    chart = Chart(case[1], case[0], case[2])
    count = count_overruns(emu)
    emu.pb.memory[emu.addr("wDifficulty")] = DIFF_IDS[case[2]]
    emu.start_song(chart.name, settle=0)
    autoplay(emu, chart)
    assert emu.read("hGameState") == STATE_RESULTS
    bad, miss = (emu.read16("wJudgeCounts", 2 * i) for i in (2, 3))
    assert (bad, miss) == (0, 0)
    assert count["frames"] >= chart.length
    assert count["overruns"] <= MAX_OVERRUNS, count


def b_entry(emu):
    return emu.read("wKeysounds", offset=1)          # state none, button B


def a_entry(emu):
    return emu.read("wKeysounds", offset=0)          # state none, button A


def test_long_keysound_scan_is_queued(emu):
    start(emu, "TestPlayKs")
    press_at(emu, 120, "B", frames=1)                # hit (sound 0)
    run_to(emu, 121)                                 # (that frame's update has run)
    assert state(emu)["counts"][0] == 1
    assert emu.read("wKsQCount") == 1                # 151 events to the next B: queued
    assert b_entry(emu) == 0
    for _ in range(8):
        emu.run(1)
    assert emu.read("wKsQCount") == 0
    assert b_entry(emu) == 1                         # the B note at 700


def test_free_press_finishes_a_queued_scan(emu):
    start(emu, "TestPlayKs")
    press_at(emu, 120, "B", frames=1)                # hit (sound 0)
    run_to(emu, 121)
    assert emu.read("wKsQCount") == 1
    press_at(emu, 122, "B", frames=1)                # free press while it is queued
    run_to(emu, 123)
    s = state(emu)
    assert s["requests"] == 2 and s["counts"][0] == 1
    assert s["sound"] == 1                           # the next B note's sound
    assert emu.read("wKsQCount") == 0


def test_keysound_entry_too_far_waits_for_the_note(emu):
    start(emu, "TestPlayKs")
    press_at(emu, 130, "A", frames=1)                # hit (sound 2); the next A is
    run_to(emu, 200)                                 # 261 events away
    assert emu.read("wKsQCount") == 0
    assert a_entry(emu) == 2                         # unchanged...
    press_at(emu, 210, "A", frames=1)
    assert state(emu)["sound"] == 2
    run_to(emu, 790)                                 # ...until that note is loaded
    assert a_entry(emu) == 3
