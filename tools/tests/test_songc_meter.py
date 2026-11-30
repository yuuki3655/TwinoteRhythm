"""Meters: Song(meter=..., pickup=...), song.meter, song.bar, the meter map."""
from fractions import Fraction

import pytest

from conftest import Bank, assemble
from songc import Pulse, Song, SongError
from songc.meter import MAX_METER_BARS, parse_meter


def song_with(**kw):
    song = Song(name="M", title="M", bpm=120, **kw)
    song.chart.note("A", beat=0, sound=Pulse()("C5"))
    return song


def meters(song, tmp_path):
    """(pickup, [(bars, lines), ...]) read from the assembled song; None = 4/4."""
    asm = tmp_path / "m.asm"
    song.emit(asm)
    rom, labels = assemble(asm, tmp_path)
    bank = Bank(rom, labels["Song_M"])
    at = bank.header()["meters"]
    if at == 0:
        return None
    pickup, at, out = bank.byte(at), at + 8, []      # (+ 7: the tempo)
    while not out or out[-1][0]:
        bars, at, lines = bank.byte(at), at + 1, []
        while bank.byte(at):
            lines.append(bank.byte(at))
            at += 1
        at += 1
        out.append((bars, lines))
    return pickup, out


@pytest.mark.parametrize("text, lines", [
    ("4/4", (2, 2, 2, 2)), ("3/4", (2, 2, 2)), ("5/4", (2,) * 5), ("3/2", (2,) * 6),
    ("6/8", (3, 3)), ("12/8", (3,) * 4), ("5/8", (2, 3)), ("7/8", (2, 2, 3)), ("8/8", (2,) * 4),
    ("1/8", (1,)), ("1/1", (2,) * 4),
])
def test_lines_of_a_meter(text, lines):
    assert parse_meter(text).lines == lines


def test_groups_are_in_the_meters_unit():
    assert parse_meter("7/8", (3, 2, 2)).lines == (3, 2, 2)
    assert parse_meter("3/2", (1, 1, 1)).lines == (4, 4, 4)
    assert parse_meter("5/4", [3, 2]).lines == (6, 4)


@pytest.mark.parametrize("value", ["4/3", "4/16", "0/4", "33/4", "4", "", None, 4])
def test_bad_meters(value):
    with pytest.raises(SongError, match="meter must be"):
        parse_meter(value)


@pytest.mark.parametrize("groups", [(2, 2), (), (7, 0), (3.5, 3.5), 7, (8, -1)])
def test_bad_groups(groups):
    with pytest.raises(SongError, match="groups"):
        parse_meter("7/8", groups)


def test_4_4_has_no_meter_map(tmp_path):
    assert meters(song_with(), tmp_path) is None
    assert "song_meters" not in song_with(meter="4/4").build().asm
    same = song_with()
    same.meter("8/8", beat=8)                       # the same lines
    assert same.build().meters == []


def test_the_meter_map(tmp_path):
    song = song_with(meter="5/4")
    song.meter("4/4", beat=40)
    song.meter("2/4", beat=72)
    song.meter("7/8", beat=74, groups=(3, 2, 2))
    song.meter("3/2", beat=81)
    assert meters(song, tmp_path) == (0, [
        (8, [2] * 5), (8, [2] * 4), (1, [2, 2]), (2, [3, 2, 2]), (0, [2] * 6)])


def test_a_groups_tuple_for_the_first_meter(tmp_path):
    assert meters(song_with(meter=("7/8", (3, 2, 2))), tmp_path) == (0, [(0, [3, 2, 2])])


def test_a_pickup(tmp_path):
    song = song_with(pickup=1.5)
    song.meter("3/4", beat=9.5)
    assert meters(song, tmp_path) == (3, [(2, [2] * 4), (0, [2] * 3)])
    assert [song.bar(n) for n in (0, 1, 2, 3, 4)] == [-2.5, 1.5, 5.5, 9.5, 12.5]


def test_the_same_lines_go_on_in_one_entry(tmp_path):
    song = song_with(meter="3/4")
    song.meter("4/4", beat=3)
    song.meter("4/4", beat=11)
    song.meter("3/4", beat=19)
    assert meters(song, tmp_path) == (0, [(1, [2] * 3), (4, [2] * 4), (0, [2] * 3)])


def test_long_sections_are_split(tmp_path):
    song = song_with(meter="2/4")
    song.meter("3/4", beat=2 * 300)
    n = MAX_METER_BARS
    assert meters(song, tmp_path) == (0, [(n, [2, 2]), (n, [2, 2]), (300 - 2 * n, [2, 2]), (0, [2] * 3)])


def test_bar_follows_the_meters():
    song = song_with(meter="5/4")
    assert [song.bar(n) for n in (1, 2, 9, 1.5)] == [0, 5, 40, 2.5]
    song.meter("4/4", beat=40)
    song.meter("7/8", beat=48)
    assert [song.bar(n) for n in (1, 8, 9, 10, 11, 12, 13)] == [0, 35, 40, 44, 48, 51.5, 55]


def test_beats_per_bar(tmp_path):
    assert song_with(beats_per_bar=3).bar(5) == 12
    assert meters(song_with(beats_per_bar=3), tmp_path) == (0, [(0, [2] * 3)])
    assert song_with(beats_per_bar=3.5).bar(3) == 7
    with pytest.raises(SongError, match="not both"):
        song_with(meter="3/4", beats_per_bar=3)
    for bad in (0, -1, 3.3, "x", True):
        with pytest.raises(SongError):
            song_with(beats_per_bar=bad)


@pytest.mark.parametrize("pickup", [-1, 4, 0.25, "x", None, True])
def test_bad_pickups(pickup):
    with pytest.raises(SongError, match="pickup"):
        song_with(pickup=pickup)


def test_changes_are_at_bar_lines_and_in_order():
    song = song_with()
    with pytest.raises(SongError, match="Song\\(meter=...\\)"):
        song.meter("3/4", beat=0)
    with pytest.raises(SongError, match="in the middle of a 4/4 bar"):
        song.meter("3/4", beat=6)
    song.meter("3/4", beat=8)
    with pytest.raises(SongError, match="in order"):
        song.meter("4/4", beat=8)
    with pytest.raises(SongError, match="in order"):
        song.meter("4/4", beat=4)


def test_the_size_counts_the_map():
    plain, song = song_with(), song_with(meter="5/4")
    assert song.build().size == plain.build().size + 8 + 2 + 5


def tempo(song, tmp_path):
    asm = tmp_path / "m.asm"
    song.emit(asm)
    rom, labels = assemble(asm, tmp_path)
    bank = Bank(rom, labels["Song_M"])
    at = bank.header()["meters"]
    return at and (bank.word(at + 1) | bank.word(at + 3) << 16,
                   bank.word(at + 5) | bank.byte(at + 7) << 16)


def test_a_fractional_bpm_has_its_exact_tempo(tmp_path):
    frames = Fraction("27.5")                      # per beat
    song = Song(name="M", title="M", bpm=60 * Fraction("59.7275") / frames)
    song.chart.note("A", beat=0, sound=Pulse()("C5"))
    assert tempo(song, tmp_path) == (frames / 2 * 65536, round(2 ** 24 / frames))
    assert meters(song, tmp_path) == (0, [(0, [2] * 4)])
    b = song.build()
    assert 'song_begin M, "M", 130,' in b.asm       # (the save's song ID has it)


def test_a_whole_bpm_goes_by_the_header(tmp_path):
    assert tempo(song_with(meter="3/4"), tmp_path) == (0, 0)
    assert tempo(song_with(), tmp_path) == 0        # no map at all


def test_scene_wait_beat_is_exact(tmp_path):
    """The waits of a fractional BPM are songc's frames, late in a song too."""
    song = Song(name="M", title="M", bpm=60 * Fraction("59.7275") / Fraction("27.4"), scene="m_scene.asm")
    song.score = tmp_path / "m.py"
    beats = (0, 1, 7, 150, 1000, 2300)
    (tmp_path / "m_scene.asm").write_text(
        "M_Scene:\n" + "".join(f"    scene_wait_beat {b}\n" for b in beats) + "    scene_end\n")
    song.chart.note("A", beat=0, sound=Pulse()("C5"))
    asm = tmp_path / "m.asm"
    song.emit(asm)
    rom, labels = assemble(asm, tmp_path)
    bank = Bank(rom, labels["Song_M"])
    at = bank.header()["scene"]
    assert [bank.word(at + 3 * i + 1) for i in range(len(beats))] == [song.frame(b) for b in beats]
