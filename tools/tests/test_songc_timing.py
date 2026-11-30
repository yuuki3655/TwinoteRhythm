"""Beats -> frames: absolute rounding, no drift."""
from fractions import Fraction

import pytest

from songc import Noise, Pulse, Song, SongError
from songc.emit import channel_tokens
from songc.timing import FPS, Clock, fmt_beat


def note_starts(tokens):
    """(frame, op) for every sounding command, from the lengths alone."""
    frame, out = 0, []
    for t in tokens:
        if t.op[0] in ("note", "noise_hit"):
            out.append(frame)
        if t.op[0] in ("note", "noise_hit", "rest", "tie"):
            frame += t.op[-1]
    return out, frame


@pytest.mark.parametrize("bpm", [60, 120, 128, 137.5, 174, 200])
def test_frame_is_rounded_absolute_time(bpm):
    clock = Clock(bpm)
    for k in range(0, 2000, 7):
        beat = Fraction(k, 4)
        seconds = beat * 60 / Fraction(str(bpm))
        assert clock.frame(beat) == round(seconds * Fraction("59.7275"))


def test_frame_rate_constant():
    assert FPS == Fraction(597275, 10000)
    assert Clock(120).frame(2) == 60          # 1 s = 59.7275 -> 60
    assert Clock(120).frame(16) == 478        # 477.82


def test_no_drift_over_a_long_track():
    song = Song(name="T", title="T", bpm=120)
    t = song.track("pulse1", Pulse())
    with t.repeat(500):
        t.notes("C4/8 E4")                     # 1000 eighth notes, 500 beats
    toks, end = channel_tokens(t, song.clock)
    starts, total = note_starts(toks)
    assert total == end == song.clock.frame(500) == round(500 * 0.5 * 59.7275)
    for n, f in zip(t.note_list, starts):
        assert f == song.clock.frame(n.beat)
    lengths = {t.op[2] for t in toks if t.op[0] == "note"}
    assert lengths == {14, 15}                 # 14.93 frames: lengths vary, times don't drift
    # Adding up a fixed per-note length would be 35 frames off by the end.
    assert abs(15 * 1000 - total) > 30


def test_no_drift_with_triplets_and_odd_tempo():
    song = Song(name="T", title="T", bpm=137.5)
    t = song.track("noise", Noise())
    with t.repeat(200):
        t.notes("k/8t h h s/16 h r/8")
    toks, end = channel_tokens(t, song.clock)
    starts, total = note_starts(toks)
    assert [song.clock.frame(n.beat) for n in t.note_list] == starts
    assert total == song.clock.frame(t.cursor - Fraction(1, 2))  # ends with a rest


def test_fmt_beat():
    assert fmt_beat(4) == "4"
    assert fmt_beat(Fraction(9, 2)) == "4.5"
    assert fmt_beat(Fraction(13, 3)) == "4+1/3"
    assert fmt_beat(Fraction(1, 3)) == "1/3"
    assert fmt_beat(Fraction(1, 16)) == "0.0625"


# --- Lead-in and tail: 2 s of silence before the music and after the end ---

def lead_song(**kw):
    song = Song(name="T", title="T", bpm=120, **kw)
    song.track("pulse2", Pulse()).notes("C4/4 E4 G4 C5")        # beats 0-4
    song.chart.note("A", beat=0, sound=Pulse()("C5"))
    song.chart.hold("UP", beat=1, beats=2)
    song.keysounds.at(beat=2).set("B", None)
    return song


def test_lead_and_tail_are_two_seconds_by_default():
    from songc.timing import LEAD_FRAMES, TAIL_FRAMES
    assert LEAD_FRAMES == TAIL_FRAMES == round(2 * 59.7275) == 119
    song = lead_song()
    assert song.lead_frames == 119 and song.tail_frames == 119
    b = song.build()
    assert b.lead == 119
    # the chart is in song frames: every event is the lead + its music frame
    assert [(e.kind, e.frame, e.end_frame) for e in b.chart] == [
        ("note", 119, None), ("hold", 119 + 30, 119 + 90), ("keysound", 119 + 60, None)]
    assert min(e.frame for e in b.chart) >= 119
    # the music streams themselves start at once: the driver delays them
    assert note_starts(b.streams[1].tokens) == ([0, 30, 60, 90], 119)
    # length = lead + the music's end (beat 4 = frame 119) + tail
    assert b.length == 119 + 119 + 119
    assert song.song_frame(4) == 119 + song.frame(4)


def test_lead_goes_into_the_header():
    b = lead_song().build()
    begin = next(l for l in b.asm.splitlines() if l.strip().startswith("song_begin"))
    assert begin.rstrip().endswith(f", {b.length}, 119")
    assert "chart_note 119, PAD_A, 0" in b.asm
    assert f"chart_end {b.length}" in b.asm


def test_tail_counts_from_the_last_event():
    song = lead_song(tail_frames=119)
    song.chart.note("B", beat=8)                  # after the music ends
    b = song.build()
    assert b.length == song.song_frame(8) + 119
    # a player sound longer than the note: the tail starts when it ends
    song = lead_song()
    song.chart.note("B", beat=8, sound=Pulse()("C5", frames=200))
    assert song.build().length == song.song_frame(8) + 200 + 119


def test_lead_can_be_changed_or_turned_off():
    b = lead_song(lead_frames=0, tail_frames=60).build()
    assert b.lead == 0 and b.chart[0].frame == 0 and b.length == 119 + 60
    b = lead_song(lead_frames=254).build()
    assert b.chart[0].frame == 254
    for bad in (-1, 255, 1.5, True, "119"):
        with pytest.raises(SongError, match="lead_frames"):
            Song(name="T", title="T", bpm=120, lead_frames=bad)
