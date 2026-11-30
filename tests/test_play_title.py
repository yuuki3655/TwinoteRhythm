"""Play screen, panel row 1: the song's title in a 4-px font and a badge with
the level of its chart in the difficulty's color (LoadTitle). Drawn once at
song start; it must stay for the whole song."""
import pytest

from test_difficulty import EASY, HARD, NORMAL, set_difficulty
from test_play import start

ROW = 0x9C00 + 32
TITLE_CELLS = 8
PANEL, BANK1 = 3, 0x08
BADGE_PAL = {EASY: 7, NORMAL: 5, HARD: 2}          # PAL_LR green, PAL_UP amber, PAL_A pink


def cell(emu, col):
    """(attributes, 8x8 color indices) of a cell of the title row."""
    mem = emu.pb.memory
    tile, attr = mem[0, ROW + col], mem[1, ROW + col]
    a = 0x8000 + 16 * tile
    data = list(mem[attr >> 3 & 1, a:a + 16])
    rows = [[(data[2 * y] >> x & 1) | (data[2 * y + 1] >> x & 1) << 1 for x in range(7, -1, -1)]
            for y in range(8)]
    return attr, rows


def rom(emu, label, size, index):
    bank, addr = emu.syms[label]
    a = addr + size * index
    return list(emu.pb.memory[bank, a:a + size])


def title_pixels(emu, text):
    """The 64x8 color indices the title should have."""
    px = [[0] * 64 for _ in range(8)]
    for k, ch in enumerate(text):
        for y, bits in enumerate(rom(emu, "GfxTitleFont", 6, ord(ch) - 32)):
            for x in range(3):
                if bits >> (2 - x) & 1:
                    px[1 + y][4 * k + 1 + x] = 2
    return px


def shown_title(emu):
    cells = [cell(emu, c) for c in range(TITLE_CELLS)]
    assert all(attr & 7 == PANEL for attr, _ in cells)
    return [sum((rows[y] for _, rows in cells), []) for y in range(8)]


def assert_badge(emu, diff, index):
    attr, rows = cell(emu, TITLE_CELLS)
    assert attr == BADGE_PAL[diff] | BANK1
    plane1 = rom(emu, "GfxTitleBadges", 8, index)
    assert rows == [[(b >> x & 1) * 2 for x in range(7, -1, -1)] for b in plane1]


@pytest.mark.parametrize("song, title", [
    ("TestDiff", "TEST DIFF"),
    ("StarlitLullaby", "STARLIT LULLABY"),
    ("TestPlayNotes", "TEST PLAY NOTES"),
])
def test_title(emu, song, title):
    emu.start_song(song)
    assert shown_title(emu) == title_pixels(emu, title)


def test_longest_title_fits(emu):
    """16 characters (the limit of song_begin and songc) fill the 8 cells and
    keep the 1-px left margin. The header is in ROM: patch it."""
    bank, addr = emu.syms["Song_TestDiff"]
    title = "@[WWMMNN .'!?-9Z"
    assert len(title) == 16
    for i, ch in enumerate(title):
        emu.pb.memory[bank, addr + 5 + i] = ord(ch)
    emu.start_song("TestDiff")
    px = shown_title(emu)
    assert px == title_pixels(emu, title)
    assert not any(row[0] for row in px)


def test_characters_outside_the_font_are_blank(emu):
    bank, addr = emu.syms["Song_TestDiff"]
    for i, ch in enumerate(b"A~a\x7f\x80\xff\x1fB" + bytes(8)):
        emu.pb.memory[bank, addr + 5 + i] = ch
    emu.start_song("TestDiff")
    assert shown_title(emu) == title_pixels(emu, "A      B")


@pytest.mark.parametrize("song, wanted, diff, level", [
    ("TestDiff", EASY, EASY, 2),
    ("TestDiff", NORMAL, NORMAL, 5),
    ("TestDiff", HARD, HARD, 10),
    ("TestDiffEH", NORMAL, EASY, 3),        # no NORMAL chart: the one that plays
])
def test_badge_shows_the_level(emu, song, wanted, diff, level):
    set_difficulty(emu, wanted)
    emu.start_song(song)
    assert_badge(emu, diff, level - 1)


def test_badge_without_a_level_shows_the_difficulty(emu):
    emu.start_song("TestPlayNotes")          # NORMAL, level 0
    assert_badge(emu, NORMAL, 10 + NORMAL)


def test_row_stays_during_play(emu):
    start(emu)
    before = [cell(emu, c) for c in range(9)]
    for _ in range(6):
        emu.run(60)
        assert [cell(emu, c) for c in range(9)] == before


def test_row_survives_the_pause_menu(emu):
    start(emu)
    before = [cell(emu, c) for c in range(9)]
    emu.pb.memory[emu.addr("wPlayDebugPause")] = 1
    emu.run(30)
    assert emu.read("wPauseState")
    assert [cell(emu, c) for c in range(9)] == before


def test_next_song_replaces_the_row(emu):
    set_difficulty(emu, HARD)
    emu.start_song("TestDiff")
    set_difficulty(emu, NORMAL)
    emu.start_song("NeonDrive")
    assert shown_title(emu) == title_pixels(emu, "NEON DRIVE")
    assert_badge(emu, NORMAL, 6 - 1)
