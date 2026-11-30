"""Difficulties: up to three charts (EASY, NORMAL, HARD) sharing one song."""
import subprocess
import warnings

import pytest

from conftest import ROOT, Bank, assemble
from songc import ChartError, Pulse, Song, SongError, SongWarning
from songc.emit import SOUND_NONE

LEAD = 119


def song_with(*charts, normal=True):
    """A song with a NORMAL chart (unless normal=False) and the given extra
    difficulties; each chart plays its own notes on A."""
    song = Song(name="D", title="D", bpm=120, level=4 if normal else None)
    lead = Pulse()
    if normal:
        song.chart.note("A", beat=0, sound=lead("C5"))
        song.chart.note("A", beat=1, sound=lead("E5"))
    if "easy" in charts:
        song.chart_for("easy", level=1).note("A", beat=0, sound=lead("C5"))
    if "hard" in charts:
        hard = song.chart_for("hard", level=9)
        for beat, p in enumerate(["C5", "D5", "E5", "F5", "G5"]):
            hard.note("A", beat=beat, sound=lead(p))
    return song


def begin_line(asm):
    return next(l.strip() for l in asm.splitlines() if l.strip().startswith("song_begin"))


def test_one_chart_is_unchanged():
    b = song_with().build()
    assert [c.difficulty for c in b.charts] == ["normal"]
    assert "song_chart" not in b.asm
    assert begin_line(b.asm).split(", ")[4] == "D_Chart"


def test_every_chart_is_written_with_its_level():
    b = song_with("easy", "hard").build()
    assert [c.difficulty for c in b.charts] == ["normal", "easy", "hard"]
    lines = [l.strip() for l in b.asm.splitlines()]
    begin = lines.index(begin_line(b.asm))
    assert lines[begin - 2:begin] == ["song_chart EASY, 1, D_ChartEasy", "song_chart HARD, 9, D_ChartHard"]
    assert begin_line(b.asm).split(", ")[4] == "D_Chart" and begin_line(b.asm).endswith(", 0, 4")
    for label in ("D_Chart:", "D_ChartEasy:", "D_ChartHard:"):
        assert label in lines
    assert sum(l.startswith(f"chart_end {b.length} ") for l in lines) == 3


def test_header_table(tmp_path):
    asm = tmp_path / "d.asm"
    song_with("easy", "hard").emit(asm)
    rom, labels = assemble(asm, tmp_path)
    bank = Bank(rom, labels["Song_D"])
    h = bank.header()
    assert h["version"] == 7
    addr = {d: labels[f"D_Chart{s}"] % 0x4000 + 0x4000 for d, s in
            (("easy", "Easy"), ("normal", ""), ("hard", "Hard"))}
    assert h["charts"] == {"easy": (1, addr["easy"]), "normal": (4, addr["normal"]),
                           "hard": (9, addr["hard"])}
    assert [e[0] for e in bank.chart(addr["hard"]) if e[0] == "note"] == ["note"] * 5


def test_a_song_without_normal(tmp_path):
    asm = tmp_path / "d.asm"
    b = song_with("easy", "hard", normal=False).build()
    assert [c.difficulty for c in b.charts] == ["easy", "hard"]
    assert b.chart is b.charts[0].events             # the main chart: the first one
    assert begin_line(b.asm).split(", ")[4] == "0"
    asm.write_text(b.asm)
    rom, labels = assemble(asm, tmp_path)
    h = Bank(rom, labels["Song_D"]).header()
    assert h["charts"]["normal"] == (0, 0)
    assert h["charts"]["easy"][1] and h["charts"]["hard"][1]


def test_sounds_are_shared():
    b = song_with("easy", "hard").build()
    # C5 and E5 are in NORMAL; EASY's C5 is the same sound; HARD adds D5, F5, G5
    assert len(b.sounds) == 5
    normal, easy, hard = (b.chart_of(d) for d in ("normal", "easy", "hard"))
    assert normal.sound_ids == [0, 1]                 # NORMAL keeps its IDs
    assert easy.sound_ids == [0]
    assert hard.sound_ids == [0, 2, 1, 3, 4]


def test_length_covers_the_longest_chart():
    # the last notes (1 beat sounds) end at beat 2 in NORMAL, at beat 5 in HARD
    song = song_with("hard")
    assert song.build().length - song_with().build().length == song.frame(5) - song.frame(2)


def test_keysounds_go_into_every_chart():
    song = song_with("easy")
    song.keysounds.at(beat=2).set("B", None)
    b = song.build()
    for c in b.charts:
        ks = [(e.kind, sid) for e, sid in zip(c.events, c.sound_ids) if e.kind == "keysound"]
        assert ks == [("keysound", SOUND_NONE)]


def test_problems_name_the_chart():
    song = song_with()
    song.chart_for("hard").note("UP+DOWN+A", beat=0)
    with pytest.raises(ChartError) as e:
        song.build()
    assert e.value.problems and all(p.startswith("HARD chart, beat 0:") for p in e.value.problems)


def test_an_empty_chart_is_left_out_with_a_warning():
    song = song_with()
    song.chart_for("easy", level=2)
    with pytest.warns(SongWarning, match="EASY chart has no notes"):
        b = song.build()
    assert [c.difficulty for c in b.charts] == ["normal"]


def test_no_chart_with_notes_keeps_normal():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        b = Song(name="E", title="E", bpm=120).build()
    assert [c.difficulty for c in b.charts] == ["normal"] and b.chart == []
    assert begin_line(b.asm).split(", ")[4] == "E_Chart"


def test_chart_for_checks_its_arguments():
    song = Song(name="A", title="A", bpm=120)
    assert song.chart_for("NORMAL") is song.chart
    assert song.chart_for("Hard", level=7) is song.chart_for("hard")
    assert song.levels == {"easy": None, "normal": None, "hard": 7}
    for bad in ("expert", "", None):
        with pytest.raises(SongError, match="difficulty must be"):
            song.chart_for(bad)
    for bad in (0, 11, True, "5"):
        with pytest.raises(SongError, match="level must be"):
            song.chart_for("easy", level=bad)
    song.chart_for("normal", level=3)
    assert song.level == 3


@pytest.mark.parametrize("text, error", [
    ("    song_chart EXPERT, 3, X\n", "song_chart: EASY or HARD"),
    ("    song_chart NORMAL, 3, X\n", "song_chart: EASY or HARD"),
    ("    song_chart EASY, 11, X\n", "level must be 0-10"),
])
def test_song_chart_macro_checks(tmp_path, text, error):
    asm = tmp_path / "bad.asm"
    asm.write_text('INCLUDE "song.inc"\n' + text)
    r = subprocess.run(["rgbasm", "-I", str(ROOT / "src/include"), "-o", str(tmp_path / "x.o"), str(asm)],
                       capture_output=True, text=True)
    assert r.returncode != 0 and error in r.stderr
