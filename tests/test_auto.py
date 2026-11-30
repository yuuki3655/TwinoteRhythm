"""Auto notes (song.inc): the notes of a player part that a chart
leaves out are in the chart's auto note list, and the audio driver plays
them at their song frames, in play and in the song select preview. The
playfield never sees them: not drawn, not judged, no score, combo or
auto-pause.

Test song: songs/test_auto.asm (lead-in 100 frames; NORMAL notes A 200,
B 400 with sound 0; NORMAL auto notes 50, 150, 250 x2, 300, 350; EASY: the
A note, auto notes 150 and 400).
"""
import pytest

from test_difficulty import EASY, NORMAL, all_songs_menu, set_difficulty
from test_menu import CH_SFX, CH_SIZEOF, song_sound
from test_play import (GREAT, PAUSE_COUNT, PAUSE_MENU, PAUSE_NONE, frame, press_at, run_to,
                       start, state, wait_for)

SONG = "TestAuto"
NOTES = [(200, 0), (400, 0)]                          # (frame, sound) of the notes
AUTOS = [(50, 1), (150, 1), (250, 2), (250, 3), (300, 1), (350, 1)]
AUTOS_EASY = [(150, 1), (400, 0)]
LEAD = 100


class SoundLog:
    """(song frame, sound ID) of every sound the driver starts
    (AudioPlaySoundInner: auto notes, preview notes and the player's hits)."""

    def __init__(self, emu):
        self.emu = emu
        self.calls = []
        emu.pb.hook_register(0, emu.addr("AudioPlaySoundInner"), self._hook, None)

    def _hook(self, _):
        self.calls.append((frame(self.emu), self.emu.pb.register_file.A))

    def clear(self):
        self.calls.clear()


def sfx(emu, ch):
    return emu.read("wChannels", offset=ch * CH_SIZEOF + CH_SFX)


# --- play ----------------------------------------------------------------------
def test_auto_notes_sound_at_their_frames(emu):
    log = SoundLog(emu)
    start(emu, SONG)
    assert emu.read16("wAutoChart") == 0, "in play the player plays the chart's notes"
    run_to(emu, 399, auto_pause=True)
    assert log.calls == AUTOS                          # the lead-in's one too
    assert state(emu)["requests"] == 0                 # none of them was the playfield's


def test_an_auto_note_takes_its_channel(emu):
    start(emu, SONG)
    index = emu.song_index(SONG)
    ch, length = song_sound(emu, index, 1)
    run_to(emu, 152)
    assert 0 < sfx(emu, ch) <= length                  # still sounding
    run_to(emu, 150 + length + 2)
    assert sfx(emu, ch) == 0                           # and over


def test_auto_notes_are_not_judged(emu):
    """Nobody plays: only the two notes are missed; the auto notes between
    them count for nothing and don't start the auto-pause (2 misses)."""
    start(emu, SONG)
    run_to(emu, 399, auto_pause=True)
    s = state(emu)
    assert s["counts"] == [0, 0, 0, 1] and s["combo"] == 0 and s["score"] == 0
    assert emu.read("wPauseState") == PAUSE_NONE and emu.read("wPauses") == 0
    assert emu.read16("wHoldsCompleted") == 0


def test_perfect_play_with_auto_notes(emu):
    log = SoundLog(emu)
    start(emu, SONG)
    for f, _ in NOTES:
        press_at(emu, f, "A" if f == 200 else "B")
    run_to(emu, 420)
    s = state(emu)
    assert s["counts"] == [2, 0, 0, 0] and s["combo"] == 2 and s["requests"] == 2
    assert emu.read16("wMaxCombo") == 2
    assert sorted(log.calls) == sorted(AUTOS + NOTES)  # hits and auto notes


def test_the_playfield_reads_only_the_chart(emu):
    start(emu, SONG)
    first, end = emu.addr("TestAuto_Chart"), emu.addr("TestAuto_ChartEnd")
    for f in (60, 160, 260, 360, 450):
        run_to(emu, f)
        assert first <= emu.read16("wLoadPtr") < end
        assert first <= emu.read16("wKsPtr") < end


@pytest.mark.parametrize("offset", [10, -10])
def test_auto_notes_ignore_the_timing_offset(emu, offset):
    """The offset moves what the player sees and plays, not the music: auto
    notes stay on the song clock."""
    emu.pb.memory[emu.addr("wSettingOffset")] = offset & 0xFF
    log = SoundLog(emu)
    start(emu, SONG)
    run_to(emu, 399)
    assert log.calls == AUTOS


def test_auto_notes_wait_while_paused(emu):
    log = SoundLog(emu)
    start(emu, SONG)
    run_to(emu, 140)
    emu.pb.memory[emu.addr("wPlayDebugPause")] = 1
    emu.run(2)
    assert emu.read("wPauseState") == PAUSE_MENU
    paused_at = frame(emu)
    emu.run(60)
    assert frame(emu) == paused_at and log.calls == AUTOS[:1]
    emu.press("A")                                     # Continue: count-in, then resume
    emu.run(4)
    assert emu.read("wPauseState") == PAUSE_COUNT
    assert wait_for(emu, lambda: emu.read("wPauseState") == PAUSE_NONE, 60)
    run_to(emu, 260)
    assert log.calls == AUTOS[:4]                      # 150 on time (song frame)


def test_retry_plays_the_auto_notes_again(emu):
    log = SoundLog(emu)
    start(emu, SONG)
    run_to(emu, 260)
    assert log.calls == AUTOS[:4]
    log.clear()
    start(emu, SONG)                                   # what Retry does (GoToPlay)
    run_to(emu, 260)
    assert log.calls == AUTOS[:4]


def test_each_chart_has_its_own_auto_notes(emu):
    set_difficulty(emu, EASY)
    log = SoundLog(emu)
    start(emu, SONG)
    assert emu.read("wPlayDiff") == EASY
    assert emu.read16("wAutoNotes") == emu.addr("TestAuto_AutosEasy")
    run_to(emu, 450)
    assert log.calls == AUTOS_EASY                     # EASY's B note plays itself
    assert state(emu)["counts"] == [0, 0, 0, 1]        # EASY has one note


# --- song select preview ----------------------------------------------------------
def preview(emu, diff):
    set_difficulty(emu, diff)
    log = SoundLog(emu)
    all_songs_menu(emu, SONG)
    assert wait_for(emu, lambda: emu.read("wPreviewOn"), 60)
    return log


def test_preview_plays_auto_notes_with_the_notes(emu):
    """The preview autoplays the notes and plays the auto notes, all at
    their song frames, each starting its sound at its frame like the notes.
    It starts after the lead-in, so the auto note at 50 is skipped."""
    log = preview(emu, NORMAL)
    index = emu.song_index(SONG)
    start_frame = frame(emu)
    assert LEAD <= start_frame < 150
    for f in range(start_frame + 1, 401):
        emu.run(1)
        assert frame(emu) == f
        due = {song_sound(emu, index, s)[0]: song_sound(emu, index, s)[1]
               for g, s in sorted(AUTOS + NOTES) if g == f}
        for ch, length in due.items():
            assert sfx(emu, ch) == length, f"frame {f}: channel {ch}"
    assert log.calls == sorted(AUTOS + NOTES)[1:]      # (lead-in auto skipped)


def test_preview_plays_the_auto_notes_of_its_chart(emu):
    log = preview(emu, EASY)
    assert emu.read16("wAutoChart") == emu.addr("TestAuto_ChartEasy")
    assert wait_for(emu, lambda: frame(emu) > 400, 400)
    assert log.calls == sorted(AUTOS_EASY + [(200, 0)])
