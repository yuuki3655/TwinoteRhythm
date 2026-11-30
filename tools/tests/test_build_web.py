"""tools/build_web.py: which page is built, and what is in it."""
import pytest

import build_web

PAGE = """
title = "Mine & yours"
heading = "Mine"
description = "Songs"
banner = 'A <b>fan</b> work'
notice = 'My terms: <a href="my-LICENSE.txt">here</a>.'
files = { "my-LICENSE.txt" = "LICENSE.md" }
"""


@pytest.fixture
def rom(tmp_path):
    path = tmp_path / "twinote_rhythm_mine.gbc"
    path.write_bytes(bytes(2 * 2**20))
    return path


@pytest.fixture
def folder(tmp_path):
    f = tmp_path / "twinoterhythm_mine_songs"
    (f / "web").mkdir(parents=True)
    (f / "web" / "page.toml").write_text(PAGE)
    (f / "LICENSE.md").write_text("mine")
    return f


def edit(folder, old, new):
    path = folder / "web" / "page.toml"
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


def test_an_expansion_without_a_page_gets_none(rom, tmp_path, capsys):
    folder = tmp_path / "twinoterhythm_other_songs"
    folder.mkdir()
    out = tmp_path / "out"
    assert build_web.main([str(rom), str(out), str(folder)]) == 1
    assert "has no web page" in capsys.readouterr().err
    assert not out.exists()


def test_an_expansions_page(rom, folder, tmp_path):
    out = tmp_path / "out"
    assert build_web.main([str(rom), str(out), str(folder)]) == 0
    assert sorted(p.name for p in out.iterdir()) == sorted([
        "LICENSE.txt", "binjgb-LICENSE.txt", "binjgb.wasm", "emulator-worklet.js", "index.html",
        "my-LICENSE.txt", "player.js", "style.css", rom.name])
    page = (out / "index.html").read_text()
    assert 'data-rom="twinote_rhythm_mine.gbc"' in page
    assert "<title>Mine &amp; yours</title>" in page
    assert '<p id="banner">A <b>fan</b> work</p>' in page
    assert 'My terms: <a href="my-LICENSE.txt">here</a>.' in page
    assert "Apache" not in page          # what the page says of the terms is its own
    assert "{{" not in page
    assert (out / "my-LICENSE.txt").read_text() == "mine"


def test_the_download_is_optional(rom, folder, tmp_path):
    out = tmp_path / "out"
    build_web.build(rom, out, folder)
    assert "download" not in (out / "index.html").read_text()
    edit(folder, 'heading =', 'download = true\nheading =')
    build_web.build(rom, out, folder)
    page = (out / "index.html").read_text()
    assert '<a id="download" href="twinote_rhythm_mine.gbc" download>' in page
    assert "(2 MB)" in page


def test_an_old_page_is_replaced(rom, folder, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "old.gbc").write_text("")
    build_web.build(rom, out, folder)
    assert not (out / "old.gbc").exists()


@pytest.mark.parametrize("old, new, message", [
    ('notice =', 'notes =', "notice must be"),
    ('heading =', 'downlaod = true\nheading =', "unknown key"),
    ('heading =', 'download = "no"\nheading =', "must be a bool"),
    ('"LICENSE.md"', '"../twinote_rhythm_mine.gbc"', "no file"),
    ('"my-LICENSE.txt" =', '"a/b" =', "bad name"),
    ('"my-LICENSE.txt" =', '"index.html" =', "already part"),
    ('"my-LICENSE.txt" =', '"LICENSE.txt" =', "already part"),
])
def test_mistakes(rom, folder, tmp_path, old, new, message):
    edit(folder, old, new)
    out = tmp_path / "out"
    with pytest.raises(build_web.PageError, match=message):
        build_web.build(rom, out, folder)
    assert not out.exists()


def test_the_core_page(tmp_path):
    rom = tmp_path / "twinote_rhythm.gbc"
    rom.write_bytes(bytes(2**20))
    out = tmp_path / "out"
    assert build_web.main([str(rom), str(out)]) == 0
    page = (out / "index.html").read_text()
    assert "ツイノートリズム" in page and "Apache License 2.0" in page and 'id="banner"' not in page
