"""Scene scripts: songs/scenes/<score stem>.asm is INCLUDEd and named in the header."""
import shutil
import subprocess
import sys

import pytest

from conftest import ROOT, TOOLS, Bank, assemble
from songc import Song, SongError
from songc.__main__ import load_song

SCORE = ROOT / "songs" / "first_steps.py"
SCN_END, SCN_WAIT, SCN_DEFAULT = 0x00, 0x01, 0x02


def run_songc(*args, cwd=ROOT):
    return subprocess.run([sys.executable, "-m", "songc", *map(str, args)], cwd=cwd,
                          env={"PYTHONPATH": str(TOOLS), "PATH": "/usr/bin:/bin:/usr/local/bin"},
                          capture_output=True, text=True)


def scene_text(name):
    return f"{name}_Scene:\n    scene_default\n    scene_wait_beat 4\n    scene_end\n"


def write_score(path, name="T", extra=""):
    path.write_text("from songc import *\n"
                    f"song = Song(name={name!r}, title={name!r}, bpm=120{extra})\n"
                    "song.chart.note('A', beat=1, sound=Pulse()('C5'))\n")
    return path


def includes(asm):
    return [l.strip() for l in asm.splitlines() if l.strip().startswith("INCLUDE")]


def song_begin(asm):
    return next(l for l in asm.splitlines() if l.strip().startswith("song_begin")).split(",")


def test_no_scene_file_no_scene(tmp_path):
    score = write_score(tmp_path / "plain.py")
    r = run_songc(score)
    assert r.returncode == 0, r.stderr
    assert includes(r.stdout) == ['INCLUDE "song.inc"']
    assert song_begin(r.stdout)[6].strip() == "0"


def test_scene_file_next_to_the_score_is_included(tmp_path):
    score = write_score(tmp_path / "with_scene.py")
    (tmp_path / "scenes").mkdir()
    scene = tmp_path / "scenes" / "with_scene.asm"
    scene.write_text(scene_text("T"))
    r = run_songc(score)
    assert r.returncode == 0, r.stderr
    assert includes(r.stdout) == ['INCLUDE "song.inc"', f'INCLUDE "{scene.resolve().as_posix()}"']
    assert song_begin(r.stdout)[6].strip() == "T_Scene"
    # The include comes after the chart, inside the song's section.
    lines = r.stdout.splitlines()
    assert lines.index(f'INCLUDE "{scene.resolve().as_posix()}"') > \
        next(i for i, l in enumerate(lines) if "chart_end" in l)
    assert "SECTION" not in r.stdout


def test_include_path_is_relative_inside_the_current_directory(tmp_path):
    (tmp_path / "songs" / "scenes").mkdir(parents=True)
    write_score(tmp_path / "songs" / "rel.py", "Rel")
    (tmp_path / "songs" / "scenes" / "rel.asm").write_text(scene_text("Rel"))
    r = run_songc("songs/rel.py", cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert 'INCLUDE "songs/scenes/rel.asm"' in r.stdout


def test_scene_override(tmp_path):
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "other.asm").write_text(scene_text("T"))
    (tmp_path / "scenes" / "own.asm").write_text("; wrong label\n")
    # A relative path is relative to the score's directory.
    score = write_score(tmp_path / "own.py", extra=", scene='scenes/other.asm'")
    r = run_songc(score)
    assert r.returncode == 0, r.stderr
    assert includes(r.stdout)[-1].endswith('/scenes/other.asm"')
    # An absolute path.
    song = Song(name="T", title="T", bpm=120, scene=tmp_path / "scenes" / "other.asm")
    b = song.build()
    assert b.scene == tmp_path / "scenes" / "other.asm"
    assert song_begin(b.asm)[6].strip() == "T_Scene"


def test_scene_false_turns_the_scene_off(tmp_path):
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "off.asm").write_text(scene_text("T"))
    for value in ("False", "0"):
        score = write_score(tmp_path / "off.py", extra=f", scene={value}")
        r = run_songc(score)
        assert r.returncode == 0, r.stderr
        assert includes(r.stdout) == ['INCLUDE "song.inc"']
        assert song_begin(r.stdout)[6].strip() == "0"


def test_song_without_a_score_has_no_scene():
    b = Song(name="T", title="T", bpm=120).build()
    assert b.scene is None and len(includes(b.asm)) == 1


def test_scene_errors(tmp_path):
    with pytest.raises(SongError, match="not found"):
        Song(name="T", title="T", bpm=120, scene=tmp_path / "missing.asm").build()
    (tmp_path / "bad.asm").write_text("Other_Scene:\n    scene_end\nT_SceneX:\n")
    with pytest.raises(SongError, match="must define the label T_Scene:"):
        Song(name="T", title="T", bpm=120, scene=tmp_path / "bad.asm").build()
    for bad in (123, True, ""):
        with pytest.raises(SongError, match="scene"):
            Song(name="T", title="T", bpm=120, scene=bad)
    # The CLI reports a missing label as an error.
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "nolabel.asm").write_text("; empty\n")
    r = run_songc(write_score(tmp_path / "nolabel.py"))
    assert r.returncode == 1 and "must define the label T_Scene:" in r.stderr


def test_exported_label_is_accepted(tmp_path):
    (tmp_path / "x.asm").write_text("  T_Scene::\n    scene_end\n")
    assert Song(name="T", title="T", bpm=120, scene=tmp_path / "x.asm").build().scene


def test_end_to_end_with_a_scene(tmp_path):
    """first_steps.py with a scene next to it: assemble, link, read it back."""
    shutil.copy(SCORE, tmp_path / "first_steps.py")
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "first_steps.asm").write_text(
        "FirstSteps_Scene:\n"
        "    scene_default\n"
        "    scene_wait_beat 4\n"
        "    scene_emote EMOTE_NOTE, 30\n"
        "    scene_asm\n"
        "    nop\n"
        "    scene_resume\n"
        "    scene_end\n")
    asm = tmp_path / "first_steps.asm"
    r = run_songc(tmp_path / "first_steps.py", "-o", asm)
    assert r.returncode == 0, r.stderr
    assert r.stderr == ""
    rom, labels = assemble(asm, tmp_path)
    bank = Bank(rom, labels["Song_FirstSteps"])
    h = bank.header()
    scene = labels["FirstSteps_Scene"]
    assert scene // 0x4000 == labels["Song_FirstSteps"] // 0x4000      # same bank
    assert h["scene"] == scene % 0x4000 + 0x4000
    song = load_song(str(tmp_path / "first_steps.py"))
    b = song.build()
    # scene_wait_beat uses SONG_BPM from song_begin and rounds like songc.
    assert [bank.byte(h["scene"] + i) for i in range(4)] == [SCN_DEFAULT, SCN_WAIT,
                                                             song.frame(4) & 0xFF, song.frame(4) >> 8]
    # The scene comes after the chart, which still decodes to the same events.
    chart = bank.chart(h["chart"])
    assert chart[-1] == ("end", b.length)
    assert h["scene"] > h["chart"]
    assert len(chart) == len(b.chart) + 1


def test_scene_definition_goes_into_the_header(tmp_path):
    score = write_score(tmp_path / "custom.py")
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "custom.asm").write_text(
        scene_text("T") + "T_SceneDef:\n    scene_def_show 0\n    scene_def_end\n")
    r = run_songc(score)
    assert r.returncode == 0, r.stderr
    begin = song_begin(r.stdout)
    assert begin[6].strip() == "T_Scene" and begin[-1].strip() == "T_SceneDef"
    assert len(begin) == 10, "lead (9th) comes before the definition (10th)"


def test_level_goes_into_the_header(tmp_path):
    # no level: the header ends at the lead (or the definition), as before
    r = run_songc(write_score(tmp_path / "nolevel.py", name="N"))
    assert r.returncode == 0, r.stderr
    assert len(song_begin(r.stdout)) == 9
    # a level without a scene definition: 0 holds the definition's place
    asm = tmp_path / "level.asm"
    r = run_songc(write_score(tmp_path / "level.py", extra=", level=7"), "-o", asm)
    assert r.returncode == 0, r.stderr
    begin = song_begin(asm.read_text())
    assert [x.strip() for x in begin[9:]] == ["0", "7"]
    rom, labels = assemble(asm, tmp_path)
    h = Bank(rom, labels["Song_T"]).header()
    assert h["version"] == 7 and h["level"] == 7 and h["scene_def"] == 0


def test_level_after_the_scene_definition(tmp_path):
    score = write_score(tmp_path / "custom.py", extra=", level=10")
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "custom.asm").write_text(
        scene_text("T") + "T_SceneDef:\n    scene_def_show 0\n    scene_def_end\n")
    r = run_songc(score)
    assert r.returncode == 0, r.stderr
    assert [x.strip() for x in song_begin(r.stdout)[9:]] == ["T_SceneDef", "10"]


def test_no_scene_definition_without_the_label(tmp_path):
    score = write_score(tmp_path / "plain_scene.py")
    (tmp_path / "scenes").mkdir()
    # a longer label that starts with T_SceneDef is not the definition
    (tmp_path / "scenes" / "plain_scene.asm").write_text(scene_text("T") + "T_SceneDefaults:\n    db 0\n")
    r = run_songc(score)
    assert r.returncode == 0, r.stderr
    assert len(song_begin(r.stdout)) == 9
