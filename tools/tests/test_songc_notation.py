"""The note notation and pitch names."""
from fractions import Fraction

import pytest

from songc import Noise, Pulse, Song, SongError
from songc.pitch import asm_name, parse_pitch


def track():
    return Song(name="T", title="T", bpm=120).track("pulse1", Pulse())


def test_pitches():
    assert parse_pitch("C2") == 0
    assert parse_pitch("B7") == 71
    assert parse_pitch("C4") == 24
    assert parse_pitch("F#4") == parse_pitch("Fs4") == parse_pitch("Gb4") == 30
    assert parse_pitch("C_4") == 24
    assert asm_name(37) == "Cs5" and asm_name(24) == "C_4"
    for bad in ("H4", "C8", "Cb2", "C", "C44"):
        with pytest.raises(ValueError):
            parse_pitch(bad)


def test_durations():
    t = track()
    notes = t.notes("C5/8 E5 G5/4 r/4 C5/2. D5/8t E5 F5 G5:3 A5:1/3 B5:0.5 C6/1")
    got = [(n.name, n.beats) for n in notes]
    F = Fraction
    assert got == [("C5", F(1, 2)), ("E5", F(1, 2)), ("G5", F(1)), ("C5", F(3)),
                   ("D5", F(1, 3)), ("E5", F(1, 3)), ("F5", F(1, 3)), ("G5", F(3)),
                   ("A5", F(1, 3)), ("B5", F(1, 2)), ("C6", F(4))]
    assert notes[3].beat == 3                  # after the quarter rest


def test_default_duration_carries_over_calls():
    t = track()
    t.notes("C5/8")
    n = t.notes("D5")[0]
    assert n.beats == Fraction(1, 2) and n.beat == Fraction(1, 2)


def test_tie_bars_and_counts():
    t = track()
    notes = t.notes("C5/2 | ~/4 E5/8*3")
    assert notes[0].beats == 3                 # half + quarter
    assert [n.beat for n in notes[1:]] == [3, Fraction(7, 2), 4]
    assert t.cursor == Fraction(9, 2)


def test_repeat_block():
    t = track()
    with t.repeat(3):
        t.notes("C5/4 r/4")
    assert [n.beat for n in t.note_list] == [0, 2, 4]
    assert t.cursor == 6


def test_drum_names():
    t = Song(name="T", title="T", bpm=120).track("noise", Noise())
    notes = t.notes("k/8 h s hat kick crash")
    assert [n.name for n in notes] == ["kick", "hat", "snare", "hat", "kick", "crash"]
    with pytest.raises(SongError, match="unknown drum"):
        t.notes("cowbell")


@pytest.mark.parametrize("text", ["C5/0", "X9", "C5/4/4", "~/4"])
def test_notation_errors(text):
    with pytest.raises(SongError):
        track().notes(text)


def test_instrument_must_fit_channel():
    song = Song(name="T", title="T", bpm=120)
    with pytest.raises(SongError):
        song.track("noise", Pulse())
    with pytest.raises(SongError, match="instrument"):
        song.track("pulse2").notes("C4")
