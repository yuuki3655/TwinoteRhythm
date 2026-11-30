"""Audio streams: length splitting, instrument commands, compression."""
import random

import pytest

from songc import Noise, Pulse, Song, SongError, Wave, WAVE_SAW, WAVE_SQUARE
from songc.compress import Call, Loop, Tok, compress, expand, stream_size
from songc.emit import channel_tokens, split


def ops(track, song):
    return [t.op for t in channel_tokens(track, song.clock)[0]]


def test_split():
    assert split(1) == [1]
    assert split(255) == [255]
    assert split(256) == [255, 1]
    assert split(300) == [255, 45]
    assert split(600) == [255, 255, 90]


def test_long_note_becomes_note_plus_ties():
    song = Song(name="T", title="T", bpm=30)        # 1 beat = 119.455 frames
    t = song.track("pulse1", Pulse())
    t.notes("C4:5")                                 # 597 frames
    assert ops(t, song)[1:] == [("note", 24, 255), ("tie", 255), ("tie", 87)]


def test_long_rest_becomes_rests():
    song = Song(name="T", title="T", bpm=30)
    t = song.track("pulse2", Pulse())
    t.notes("r:3 C4/4")                             # rest 358 frames
    assert ops(t, song) == [("rest", 255), ("rest", 103), ("duty_env", 2, 0xF3), ("note", 24, 120)]


def test_long_noise_hit_is_tied():
    song = Song(name="T", title="T", bpm=30)
    t = song.track("noise", Noise())
    t.notes("crash:4")
    assert ops(t, song) == [("envelope", 0xF5), ("noise_hit", 0x13, 255), ("tie", 223)]


def test_instrument_commands_only_on_change():
    song = Song(name="T", title="T", bpm=120)
    a, b = Pulse(2, 0xF3), Pulse(1, 0xA2, sweep=0x15)
    t = song.track("pulse1", a)
    t.notes("C4 D4")
    t.use(b).notes("E4")
    t.use(a).notes("F4")
    got = [o for o in ops(t, song) if o[0] != "note"]
    assert got == [("duty_env", 2, 0xF3), ("duty_env", 1, 0xA2), ("sweep", 0x15),
                   ("duty_env", 2, 0xF3), ("sweep", 0)]


def test_wave_and_pan_commands():
    song = Song(name="T", title="T", bpm=120)
    t = song.track("wave", Wave(WAVE_SAW, volume=2))
    t.pan("L").notes("C4")
    t.use(Wave(WAVE_SQUARE, volume=1)).notes("D4")
    assert ops(t, song) == [("pan", 2), ("wave_inst", WAVE_SAW, 2), ("note", 24, 30),
                            ("wave_inst", WAVE_SQUARE, 1), ("note", 26, 30)]


def test_overlap_and_too_short_are_errors():
    song = Song(name="T", title="T", bpm=120)
    t = song.track("pulse1", Pulse())
    t.notes("C4/2")
    t.at(1).notes("D4")
    with pytest.raises(SongError, match="beat 1: starts before"):
        channel_tokens(t, song.clock)
    t2 = Song(name="T", title="T", bpm=300).track("pulse1", Pulse())
    t2.notes("C4:1/64")
    with pytest.raises(SongError, match="too short"):
        channel_tokens(t2, Song(name="T", title="T", bpm=300).clock)


def test_identical_runs_become_loops():
    toks = [Tok(("duty_env", 2, 0xF3))] + [Tok(("note", 24, 15)), Tok(("note", 36, 15))] * 8
    c = compress(toks)
    assert expand(c) == [t.op for t in toks]
    assert isinstance(c.items[1], Loop) and c.items[1].count == 8
    assert stream_size(c) == 3 + 3 + 4


def test_repeated_phrase_becomes_subroutine():
    phrase = [Tok(("note", p, 15)) for p in (24, 28, 31, 36, 31, 28)]
    toks = phrase + [Tok(("note", 40, 30))] + phrase + [Tok(("rest", 30))] + phrase
    c = compress(toks)
    assert expand(c) == [t.op for t in toks]
    assert len(c.subs) == 1 and len(c.subs[0]) == 6
    assert sum(isinstance(t, Call) for t in c.items) == 3


def _check_structure(c):
    for t in c.items:
        if isinstance(t, Loop):
            assert 1 <= t.count <= 255
            assert not any(isinstance(x, Loop) for x in t.body)
    for sub in c.subs:
        assert all(isinstance(x, Tok) for x in sub)


@pytest.mark.parametrize("seed", range(40))
def test_compression_round_trip_random(seed):
    rnd = random.Random(seed)
    alphabet = [("note", p, n) for p in (24, 26, 28) for n in (14, 15)] + [("rest", 15), ("envelope", 0xF1)]
    motifs = [[rnd.choice(alphabet) for _ in range(rnd.randint(1, 6))] for _ in range(4)]
    toks = []
    while len(toks) < 300:
        m = rnd.choice(motifs)
        toks += [Tok(op) for op in m * rnd.randint(1, 5)]
        if rnd.random() < 0.3:
            toks.append(Tok(rnd.choice(alphabet)))
    c = compress(toks)
    assert expand(c) == [t.op for t in toks]
    assert stream_size(c) <= sum(t.size for t in toks)
    _check_structure(c)


def test_loop_count_is_capped():
    toks = [Tok(("note", 24, 1))] * 600
    c = compress(toks)
    assert expand(c) == [t.op for t in toks]
    _check_structure(c)


# --- Driver limits ---------------------------------------------------------
from songc import SongWarning
from songc.compress import longest_untimed_run, trace
from songc.emit import MAX_UNTIMED


def test_untimed_run_counter():
    seq = [("duty_env", 1, 2), ("pan", 3), ("note", 1, 2), ("pan", 1), ("pan", 2), ("pan", 3),
           ("rest", 4), ("pan", 1)]
    assert longest_untimed_run(seq) == (3, 3)   # the trailing run delays nothing


def test_control_commands_count_in_the_trace():
    toks = [Tok(("note", 24, 15)), Tok(("note", 36, 15))] * 4
    c = compress(toks)
    t = trace(c)
    assert ("loop_begin", 4) in t and t.count(("loop_end",)) == 4
    assert longest_untimed_run(t)[0] <= 2


def test_too_many_commands_before_a_note_is_an_error():
    song = Song(name="T", title="T", bpm=120)
    t = song.track("pulse1", Pulse())
    t.notes("C4")
    for i in range(MAX_UNTIMED + 1):
        t.pan("L" if i % 2 else "R")
    t.notes("D4")
    with pytest.raises(SongError, match="beat 1: 16 commands without a note"):
        song.build()


def test_max_commands_before_a_note_is_fine():
    song = Song(name="T", title="T", bpm=120)
    t = song.track("pulse1", Pulse(sweep=1))
    t.notes("C4")
    for i in range(MAX_UNTIMED - 2):           # + duty_env + sweep for D4's new voice
        t.pan("L" if i % 2 else "R")
    t.use(Pulse(1, 0x81)).notes("D4")
    song.build()


def test_compressed_streams_respect_the_limit():
    song = Song(name="T", title="T", bpm=133)
    t = song.track("pulse1", Pulse())
    voices = [Pulse(d, e, sweep=s) for d in range(4) for e, s in ((0xF3, 0), (0x81, 0x22))]
    for k in range(64):
        t.use(voices[k % 3 + (k // 16) % 5])
        t.pan(["L", "R", "LR"][k % 3]).notes("C4/8 E4/16 G4/16")
    b = song.build()
    assert longest_untimed_run(trace(b.streams[0].code))[0] <= MAX_UNTIMED


def test_pan_zero_on_a_sound_channel_warns():
    song = Song(name="T", title="T", bpm=120)
    song.track("pulse1", Pulse()).pan(0).notes("C4")
    song.chart.note("A", beat=0, sound=Pulse()("C5"))
    with pytest.warns(SongWarning, match="pan 0 also silences"):
        song.build()


def test_pan_zero_on_a_music_only_channel_is_fine(recwarn):
    song = Song(name="T", title="T", bpm=120)
    song.track("pulse2", Pulse()).pan(0).notes("C4")
    song.chart.note("A", beat=0, sound=Pulse()("C5"))
    song.build()
    assert not [w for w in recwarn if issubclass(w.category, SongWarning)]


def test_repeated_pan_is_emitted_once():
    song = Song(name="T", title="T", bpm=120)
    t = song.track("pulse2", Pulse())
    t.pan("L").notes("C4")
    t.pan("L").notes("D4")
    assert [o for o in ops(t, song) if o[0] == "pan"] == [("pan", 2)]
