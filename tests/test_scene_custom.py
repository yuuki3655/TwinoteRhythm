"""Per-song scenes: scene definitions, hooks, the VBlank queues, the helpers
and the new script commands (docs/custom-scenes.md).

Songs: songs/test_scene_custom.asm (a custom scene, songs/scenes/
test_scene_custom.asm, art in songs/scenes/test_scene_custom/*.png),
songs/test_scene_skin.asm (a reskin), songs/test_scene_baddef.asm (an
unknown definition entry).
"""
import re

import pytest

from conftest import ROOT
from test_scene import C, SLOT_EQ_LOW, SLOT_MASCOT, SLOT_STARS, Scene, beat_frame
from test_songs import CASES, Chart, case_id, song_emu  # noqa: F401 (fixture)

GFX = ROOT / "build" / "scenes" / "test_scene_custom"
FIRST = C["SCENE_FIRST_TILE"]
ATTR_BG = C["SCENE_ATTR_BG"]
BPM = 120

# wSceneUser layout of songs/scenes/test_scene_custom.asm
TSC_INIT, TSC_UPDATES, TSC_FRAMES, TSC_SET, TSC_CALLS = 0, 1, 3, 5, 6
TSC_FULL, TSC_NEXT, TSC_CELLFULL = 8, 9, 10
TSC_SPR, TSC_ANIM, TSC_BURST, TSC_SLOT = 8, 14, 16, 22
SHOW_MASCOT, SHOW_EQ, SHOW_STARS, SHOW_WINDOWS = 1, 2, 4, 8


def tile(emu, n):
    """16 bytes of scene tile n (VRAM bank 1)."""
    a = 0x8000 + (FIRST + n) * 16
    return bytes(emu.pb.memory[1, a + i] for i in range(16))


def cell(emu, col, row):
    """(tile, attributes) of a box cell."""
    a = 0x9C00 + (2 + row) * 32 + col
    return emu.pb.memory[0, a], emu.pb.memory[1, a]


def palette(emu, obj, p):
    """8 bytes of BG or OBJ palette p, read through BCPS/BCPD (OCPS/OCPD)."""
    m = emu.pb.memory
    index, data = (0xFF6A, 0xFF6B) if obj else (0xFF68, 0xFF69)
    old = m[index]
    out = []
    for i in range(8):
        m[index] = p * 8 + i
        out.append(m[data])
    m[index] = old
    return bytes(out)


def user(emu, offset, n=1):
    return emu.read("wSceneUser", n, offset)


def user16(emu, offset):
    return emu.read16("wSceneUser", offset)


def builtin_obj_palette(emu, p):
    bank, addr = emu.syms["SceneOBJPalettes"]
    return bytes(emu.pb.memory[bank, addr + p * 8 + i] for i in range(8))


def visible(oam):
    return oam[0] != 0


class VBlanks:
    """Records, after every SceneVBlank, the song frame, LY and some VRAM."""

    def __init__(self, emu, tiles=range(TSC_BURST, TSC_BURST + 12), cells=()):
        self.emu, self.tiles, self.cells, self.log = emu, list(tiles), list(cells), []
        target = emu.addr("SceneVBlank")
        call = bytes([0xCD, target & 0xFF, target >> 8])
        start = emu.addr("VBlankHandler")
        code = bytes(emu.pb.memory[start + i] for i in range(64))
        emu.pb.hook_register(0, start + code.index(call) + 3, self._hook, None)

    def _hook(self, _):
        e = self.emu
        self.log.append({
            "frame": e.read16("wSongFrame"),
            "ly": e.pb.memory[0xFF44],
            "tiles": [tile(e, n)[0] for n in self.tiles],
            "cells": [cell(e, c, r)[0] for c, r in self.cells],
        })


class CustomScene(Scene):
    VARS = dict(Scene.VARS, wSceneDelta=1, wSceneShow=1)


@pytest.fixture
def custom(emu):
    return CustomScene(emu, "TestSceneCustom")


# --- scene definition ----------------------------------------------------------

def test_definition_loads_tiles_box_and_palettes(emu, custom):
    custom.at(1)
    box_tiles = (GFX / "box.2bpp").read_bytes()
    for n in range(len(box_tiles) // 16):
        assert tile(emu, n) == box_tiles[n * 16:n * 16 + 16], f"box tile {n}"
    sprites = (GFX / "sprites.2bpp").read_bytes()
    for n in range(4):                    # the figure (4, 5 are streamed over 14)
        assert tile(emu, TSC_SPR + n) == sprites[n * 16:n * 16 + 16], f"sprite tile {n}"
    tmap, attr = (GFX / "box.map").read_bytes(), (GFX / "box.attr").read_bytes()
    for row in range(6):                  # row 6 gets the hook's cells
        for col in range(9):
            i = row * 9 + col
            assert cell(emu, col, row) == (tmap[i] + FIRST, attr[i] | ATTR_BG), (col, row)
    assert palette(emu, False, 4) == (GFX / "box.pal").read_bytes()
    pal = (GFX / "sprites.pal").read_bytes()
    assert palette(emu, True, 0) + palette(emu, True, 1) == pal
    for p in range(2, 6):                 # not in the definition: built-in
        assert palette(emu, True, p) == builtin_obj_palette(emu, p)
    assert emu.read("wSceneDefError") == 0


def test_init_hook_runs_after_wsceneuser_is_cleared(emu, custom):
    custom.at(1)
    assert user(emu, TSC_INIT) == 0xC5
    assert tile(emu, 39)[0] == 0xA5, "the init hook wrote VRAM directly (LCD off)"


def test_retry_clears_wsceneuser(emu, custom):
    custom.at(100)
    assert user16(emu, TSC_UPDATES) > 90
    emu.pb.hook_deregister(0, Scene.after_scene_update(emu))
    sc = CustomScene(emu, "TestSceneCustom")    # start it again (like Retry)
    sc.at(1)
    assert user16(emu, TSC_UPDATES) < 10
    assert user(emu, TSC_INIT) == 0xC5 and user(emu, TSC_CALLS) == 2


# --- hooks, script commands ------------------------------------------------------

def test_script_call_and_set(emu, custom):
    custom.at(1)
    assert user(emu, TSC_CALLS) == 2
    assert user(emu, TSC_SET) == 0x42


def test_update_hook_runs_every_update_and_sees_the_clock(emu, custom):
    for f in (1, 50, 300):
        custom.at(f)
        # the first update (song frame 0) is 1 frame after "before the clock"
        assert user16(emu, TSC_FRAMES) == f + 1, f
        assert user16(emu, TSC_UPDATES) >= f + 1


def test_frame_delta_counts_skipped_updates(emu, custom):
    """An update that comes 2 frames late reports wSceneDelta = 2."""
    custom.at(40)
    m, a = emu.pb.memory, emu.addr("wSceneFrame")
    f = m[a] | m[a + 1] << 8
    m[a], m[a + 1] = (f - 1) & 0xFF, (f - 1) >> 8     # pretend the last update was a frame earlier
    custom.snaps.clear()
    assert custom.at(f + 1)["wSceneDelta"] == 2
    assert user16(emu, TSC_FRAMES) == f + 2 + 1, "one extra frame counted"
    assert custom.at(f + 2)["wSceneDelta"] == 1


def test_components_own_their_slots_only_while_shown(emu, custom):
    s = custom.at(30)
    assert all(not visible(s.oam(n)) for n in range(SLOT_MASCOT - 2, SLOT_MASCOT + 4)), "mascot off"
    assert any(visible(s.oam(SLOT_EQ_LOW + n)) for n in range(8)), "the equalizer stays"
    fig = [s.oam(TSC_SLOT + n) for n in range(4)]
    assert all(visible(o) for o in fig), "the hook's figure"
    assert [o[2] for o in fig] == [FIRST + TSC_SPR + n for n in range(4)]
    assert all(o[3] & 0x08 for o in fig), "OBJ VRAM bank 1"
    assert user(emu, TSC_NEXT) == TSC_SLOT + 4
    assert all(not visible(s.oam(n)) for n in range(TSC_SLOT + 4, SLOT_STARS + 8)), "stars off"
    s = custom.at(61)
    assert emu.read("wSceneShow") == SHOW_EQ | SHOW_MASCOT
    assert visible(s.oam(SLOT_MASCOT)) and s.oam(SLOT_MASCOT)[2] in range(C["T_MASCOT_TOP"], C["T_MASCOT_TOP"] + 4)
    assert all(visible(s.oam(TSC_SLOT + n)) for n in range(4))
    s = custom.at(121)
    assert all(not visible(s.oam(n)) for n in range(SLOT_MASCOT - 2, SLOT_MASCOT + 4)), "hidden once"
    assert all(visible(s.oam(TSC_SLOT + n)) for n in range(4))


def test_scene_default_restores_the_definitions_colors(emu, custom):
    pal1 = (GFX / "sprites.pal").read_bytes()[8:16]
    box = (GFX / "box.pal").read_bytes()
    custom.at(beat_frame(4, BPM) + 8)     # beat 4: the hook changed two colors
    assert palette(emu, True, 1)[2:4] == bytes([0xE0, 0x03])
    assert palette(emu, False, 4)[4:6] == bytes([0x1F, 0x7C])
    custom.at(405)                        # scene_default at 400
    assert palette(emu, True, 1) == pal1
    assert palette(emu, False, 4) == box
    assert emu.read("wSceneShow") == SHOW_EQ


# --- VBlank queues ----------------------------------------------------------------

def test_streamed_tiles_and_cells_follow_the_beat(emu, custom):
    sprites = (GFX / "sprites.2bpp").read_bytes()
    frame_a, frame_b = sprites[4 * 16:5 * 16], sprites[5 * 16:6 * 16]
    for beat in (2, 3, 5):
        custom.at(beat_frame(beat, BPM) + 2)
        assert tile(emu, TSC_ANIM) == (frame_a if beat % 2 == 0 else frame_b), beat
        assert cell(emu, beat % 8, 6) == (FIRST + TSC_SPR + 4, 0x20 | ATTR_BG), beat


def test_scene_tiles_command(emu, custom):
    sprites = (GFX / "sprites.2bpp").read_bytes()
    custom.at(122)                        # frame 120: sheet tiles 4-5 -> 14-15
    assert tile(emu, TSC_ANIM + 1) == sprites[5 * 16:6 * 16]


def scene_inc_const(name):
    text = (ROOT / "src" / "scene" / "scene.inc").read_text()
    return int(re.search(rf"DEF {name} EQU (\d+)", text)[1])


# songs/scenes/test_scene_custom.asm TSC_BurstJobs: (source burst tile, first, count);
# burst tile n is filled with n + 1. The 9th job finds the queue full.
BURST_JOBS = [(0, 0, 3), (3, 3, 3), (6, 6, 3), (9, 9, 3), (12, 0, 1), (13, 1, 1), (14, 2, 1), (15, 3, 1)]


def expected_burst(before, per_vblank):
    """Tile first bytes (burst tiles 0-11) after each VBlank, jobs split at the limit."""
    tiles, jobs, out = list(before), [list(j) for j in BURST_JOBS], []
    while jobs:
        left = per_vblank
        while jobs and left:
            src, dst, n = jobs[0]
            k = min(n, left)
            for i in range(k):
                tiles[dst + i] = src + i + 1
            left -= k
            if k == n:
                jobs.pop(0)
            else:
                jobs[0] = [src + k, dst + k, n - k]
        out.append(list(tiles))
    return out


def test_queues_limit_each_vblank_and_report_full(emu, custom):
    per_tiles = scene_inc_const("SCENE_VBL_TILES")
    per_cells = scene_inc_const("SCENE_VBL_CELLS")
    cells = [(c, 0) for c in range(9)] + [(c, 1) for c in range(8)]
    vb = VBlanks(emu, cells=cells)
    custom.at(199)
    before = [tile(emu, n)[0] for n in range(TSC_BURST, TSC_BURST + 12)]
    custom.at(215)
    log = [v for v in vb.log if v["frame"] >= 200]
    expect = expected_burst(before, per_tiles)
    assert [v["tiles"] for v in log[:len(expect)]] == expect
    assert log[len(expect)]["tiles"] == expect[-1], "nothing more: the 9th job was refused"
    burst = FIRST + TSC_BURST
    for i, v in enumerate(log[:3]):
        done = min(16, per_cells * (i + 1))
        assert v["cells"][:done] == [burst] * done
        assert all(c != burst for c in v["cells"][done:]), f"VBlank {i}: at most {per_cells} cells"
    assert user(emu, TSC_FULL) == 1 and user(emu, TSC_CELLFULL) == 1
    assert all(144 <= v["ly"] <= 153 for v in vb.log), "SceneVBlank ends inside VBlank"


# --- reskin, bad definition ---------------------------------------------------------

def test_reskin_replaces_tiles_and_colors_and_keeps_the_animation(emu):
    sc = Scene(emu, "TestSceneSkin")
    s = sc.at(beat_frame(2, BPM) + 1)
    top = C["T_MASCOT_TOP"] - FIRST
    for n in range(C["T_MASCOT_BOTTOM"] - C["T_MASCOT_TOP"] + 1):
        assert tile(emu, top + n) == bytes([0xE0 + n] * 16)
    assert palette(emu, False, 4) == bytes.fromhex("2110a430e003ff7f")
    assert palette(emu, True, 0) == bytes.fromhex("000000001f00007c")
    assert palette(emu, True, 1) == builtin_obj_palette(emu, 1)
    assert visible(s.oam(SLOT_MASCOT)), "the default mascot code draws the new tiles"
    assert all(not visible(s.oam(SLOT_STARS + n)) for n in range(C["NUM_STARS"])), "no stars"
    wins = [cell(emu, *divmod_cell(a)) for a in body_cells()]
    sc.at(beat_frame(9, BPM) + 1)         # two bars later: windows would have changed
    assert [cell(emu, *divmod_cell(a)) for a in body_cells()] == wins, "no windows"


def body_cells():
    return [C[f"BODY_CELL_{i}"] for i in range(C["NUM_BODY_CELLS"])]


def divmod_cell(addr):
    row, col = divmod(addr - 0x9C00, 32)
    return col, row - 2


def test_unknown_definition_entry_stops_reading(emu):
    sc = Scene(emu, "TestSceneBadDef")
    sc.at(5)
    assert emu.read("wSceneDefError") == 1
    assert emu.read("wSceneShow") == SHOW_EQ, "entries before it are used, after it not"


def test_songs_without_a_definition_keep_every_component(emu):
    sc = Scene(emu, "TestSceneDefault")
    sc.at(5)
    assert emu.read("wSceneShow") == SHOW_MASCOT | SHOW_EQ | SHOW_STARS | SHOW_WINDOWS
    assert emu.read("wSceneDefError") == 0


@pytest.mark.parametrize("case", CASES, ids=case_id)
def test_every_songs_scene_definition_loads(song_emu, case):
    """Every songc song, the expansions' too: a scene definition (if any)
    has no unknown entries, and the song plays its first second with it."""
    emu = song_emu
    chart = Chart(case[1], case[0], case[2])
    sc = Scene(emu, chart.name)
    sc.at(60)
    assert emu.read("wSceneDefError") == 0
    assert emu.read("wSceneShow") & ~(SHOW_MASCOT | SHOW_EQ | SHOW_STARS | SHOW_WINDOWS) == 0
