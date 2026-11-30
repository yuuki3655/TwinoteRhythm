"""tools/gen_song_list.py: song lists and albums."""
import subprocess
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import gen_song_list  # noqa: E402

SCRIPT = ROOT / "tools" / "gen_song_list.py"


def song(tmp_path, file, name, album=None, title=None):
    p = tmp_path / file
    p.write_text((f'    song_album {album}  ; the album\n' if album else "")
                 + f'    song_begin {name}, "{title or name.upper()}", 120, a, b, c, 0, 1\n')
    return p


def generate(tmp_path, *songs):
    out = tmp_path / "song_list.asm"
    r = subprocess.run([sys.executable, str(SCRIPT), str(out), *map(str, songs)],
                       capture_output=True, text=True)
    return r, out.read_text() if out.exists() else ""


def block(text, label):
    """The db/dw lines after `label:` (or `label::`) up to the next label."""
    lines = text.splitlines()
    i = next(k for k, l in enumerate(lines) if l.split(":")[0] == label)
    out = []
    for l in lines[i + 1:]:
        if not l.startswith(" "):
            break
        out.append(l.split(";")[0].strip())
    return out


def test_album_label_is_centered_left_of_the_arrow():
    for name in ("A", "ALL SONGS", "X" * 12, "X" * 13, "X" * 14, "X" * 15, "X" * 16):
        col, text = gen_song_list.album_label(name)
        assert name in text and text.count("<") == 1 and text.count(">") == 1
        assert col >= 0 and col + len(text) <= gen_song_list.ARROW_COL
    assert gen_song_list.album_label("ALL SONGS") == (2, " < ALL SONGS > ")
    assert gen_song_list.album_label("X" * 16) == (0, "<" + "X" * 16 + ">")


def test_no_albums(tmp_path):
    r, text = generate(tmp_path, song(tmp_path, "a.asm", "Alpha"), song(tmp_path, "t.asm", "TestX"))
    assert r.returncode == 0, r.stderr
    assert block(text, "SongMenu") == ["db 1", "db 0"]
    assert block(text, "SongAll") == ["db 2", "db 0", "db 1"]
    assert block(text, "SongAlbums") == ["db 1", "dw AlbumLabel_0, SongMenu"]
    assert block(text, "SongAlbumsAll") == ["db 1", "dw AlbumLabel_0, SongAll"]


def test_songs_are_sorted_by_title(tmp_path):
    (tmp_path / "x").mkdir()
    songs = [song(tmp_path, "a.asm", "Alpha", title="ZULU"),
             song(tmp_path, "b.asm", "TestB", title="A TEST"),
             song(tmp_path, "x/c.asm", "Charlie", title="MIKE"),
             song(tmp_path, "d.asm", "Delta", title="mike 2"),
             song(tmp_path, "e.asm", "Echo", title="100, OK"),
             song(tmp_path, "f.asm", "Foxtrot", title="MIKE")]
    r, text = generate(tmp_path, *songs)
    assert r.returncode == 0, r.stderr
    # not by path or name; the same title: by name; test songs last
    names = ["Echo", "Charlie", "Foxtrot", "Delta", "Alpha", "TestB"]
    assert block(text, "SongList") == ["db 6"] + [
        line for n in names for line in (f"db BANK(Song_{n})", f"dw Song_{n}")]
    assert block(text, "SongMenu") == ["db 5"] + [f"db {i}" for i in range(5)]
    assert generate(tmp_path, *reversed(songs))[1] == text


def test_title_must_be_a_string(tmp_path):
    p = tmp_path / "a.asm"
    p.write_text("    song_begin Alpha, TITLE, 120, a, b, c, 0, 1\n")
    r, _ = generate(tmp_path, p)
    assert r.returncode != 0 and "title" in r.stderr


def test_albums_are_sorted_by_name(tmp_path):
    songs = [song(tmp_path, "a.asm", "Alpha", '"Second"'),   # sorted by title: a, b, c, d, t
             song(tmp_path, "b.asm", "Bravo", '"FIRST"'),
             song(tmp_path, "c.asm", "Charlie"),
             song(tmp_path, "d.asm", "Delta", '"second"'),
             song(tmp_path, "t.asm", "TestY", '"TESTS"')]
    r, text = generate(tmp_path, *reversed(songs))
    assert r.returncode == 0, r.stderr
    assert block(text, "SongAlbums") == ["db 3", "dw AlbumLabel_0, SongMenu",
                                         "dw AlbumLabel_1, AlbumSongs_1",
                                         "dw AlbumLabel_2, AlbumSongs_2"]
    assert block(text, "AlbumSongs_1") == ["db 1", "db 1"]             # FIRST: Bravo
    assert block(text, "AlbumSongs_2") == ["db 2", "db 0", "db 3"]     # SECOND: Alpha, Delta
    # with test songs (wMenuDebugAll)
    assert block(text, "SongAlbumsAll")[0] == "db 4"
    assert block(text, "SongAlbumsAll")[-1] == "dw AlbumLabel_3, AlbumSongsAll_3"
    assert block(text, "AlbumSongsAll_3") == ["db 1", "db 4"]
    assert 'AlbumLabel_2:  db 4, " < SECOND > ", 0' in text
    assert 'AlbumLabel_0:  db 2, " < ALL SONGS > ", 0' in text


@pytest.mark.parametrize("album", ['""', '"' + "X" * 17 + '"', "NAME", '"low{x}"', '"A", "B"'])
def test_bad_albums_are_rejected(tmp_path, album):
    r, _ = generate(tmp_path, song(tmp_path, "a.asm", "Alpha", album))
    assert r.returncode != 0 and "album" in r.stderr


def test_one_album_per_song(tmp_path):
    p = song(tmp_path, "a.asm", "Alpha", '"ONE"')
    p.write_text('    song_album "TWO"\n' + p.read_text())
    r, _ = generate(tmp_path, p)
    assert r.returncode != 0 and "more than one song_album" in r.stderr
