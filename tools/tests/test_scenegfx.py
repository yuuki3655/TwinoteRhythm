"""tools/scenegfx.py: indexed PNGs -> scene tiles, box map, palettes."""
import subprocess
import sys

import pytest
from PIL import Image

from conftest import ROOT

TOOL = ROOT / "tools" / "scenegfx.py"


def png(path, w, h, pixels, palette):
    img = Image.new("P", (w, h), 0)
    flat = [c for rgb in palette for c in rgb]
    img.putpalette(flat + [0] * (768 - len(flat)))
    for (x, y), c in pixels.items():
        img.putpixel((x, y), c)
    img.save(path)


def run(src, out):
    return subprocess.run([sys.executable, str(TOOL), str(src), str(out)],
                          capture_output=True, text=True)


def consts(out):
    return {l.split()[1]: int(l.split()[3]) for l in (out / "gfx.inc").read_text().splitlines()
            if l.startswith("DEF SCENEGFX_") and not l.startswith("DEF SCENEGFX_INC")}


PAL = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (248, 248, 248)]


def test_box_dedupes_flipped_tiles(tmp_path):
    src, out = tmp_path / "art", tmp_path / "out"
    src.mkdir()
    # one corner pixel in the top-left tile, its mirror in the tile to the right
    png(src / "box.png", 72, 56, {(0, 0): 1, (15, 0): 1, (0, 15): 2}, PAL)
    assert run(src, out).returncode == 0
    tmap, attr = (out / "box.map").read_bytes(), (out / "box.attr").read_bytes()
    assert len(tmap) == len(attr) == 63
    assert tmap[0] == tmap[1] and attr[0] == 0 and attr[1] == 0x20, "X-flipped copy"
    assert consts(out) == {"SCENEGFX_BOX_TILES": 3}           # pixel, empty, the other pixel
    tiles = (out / "box.2bpp").read_bytes()
    assert tiles[:2] == bytes([0x80, 0x00]), "color 1 = low plane"
    assert (out / "box.pal").read_bytes() == bytes.fromhex("00001f00e003ff7f")


def test_sprite_sheet_palettes_and_transparency(tmp_path):
    src, out = tmp_path / "art", tmp_path / "out"
    src.mkdir()
    pal = PAL + [(0, 0, 0), (0, 0, 255), (8, 8, 8), (16, 16, 16)]
    png(src / "walk.png", 16, 8, {(0, 0): 3, (8, 0): 5, (9, 0): 4}, pal)
    assert run(src, out).returncode == 0
    assert consts(out) == {"SCENEGFX_WALK_TILES": 2, "SCENEGFX_WALK_PALS": 2}
    tiles = (out / "walk.2bpp").read_bytes()
    assert tiles[:2] == bytes([0x80, 0x80]), "color 3"
    assert tiles[16:18] == bytes([0x80, 0x00]), "index 5 = palette 1 color 1; 4 is transparent"
    assert len((out / "walk.pal").read_bytes()) == 16


@pytest.mark.parametrize("name,size,pixels,message", [
    ("box.png", (64, 56), {}, "72x56"),
    ("box.png", (72, 56), {(0, 0): 4}, "indices 0-3"),
    ("s.png", (12, 8), {}, "multiples of 8"),
    ("s.png", (8, 8), {(0, 0): 1, (1, 0): 5}, "mixes OBJ palettes"),
])
def test_errors(tmp_path, name, size, pixels, message):
    src, out = tmp_path / "art", tmp_path / "out"
    src.mkdir()
    png(src / name, *size, pixels, PAL * 2)
    r = run(src, out)
    assert r.returncode == 1 and message in r.stderr


def test_rgb_png_is_refused(tmp_path):
    src, out = tmp_path / "art", tmp_path / "out"
    src.mkdir()
    Image.new("RGB", (72, 56)).save(src / "box.png")
    r = run(src, out)
    assert r.returncode == 1 and "indexed" in r.stderr
