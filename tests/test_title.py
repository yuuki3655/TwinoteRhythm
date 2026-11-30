"""Title screen (src/menu/title.asm): boot screen, PLAY / OPTIONS menu."""
import pathlib
import re

import pytest

from conftest import BOOT_FRAMES, Emu, STATE_MENU, STATE_OPTIONS, STATE_TITLE

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Layout (src/menu/menu_gfx.inc)
PLAY_ROW, OPTIONS_ROW, ITEM_COL, HILITE_COL = 12, 14, 7, 4
PAL_TEXT, PAL_SEL = 0, 2
EQ_ROW = 7
T_EQ_2 = int(re.search(r"^DEF T_EQ_2 EQU \$(\w+)", (ROOT / "src/menu/menu_gfx.inc").read_text(), re.M)[1], 16)


def map_text(emu, row, col, n):
    a = 0x9800 + row * 32 + col
    return "".join(chr(t) if 0x20 <= t < 0x60 else " " for t in emu.pb.memory[0, a:a + n])


def map_attr(emu, row, col):
    return emu.pb.memory[1, 0x9800 + row * 32 + col]


def settle(emu, frames=4):
    """After a screen change the LCD restarts; give the screen a few updates."""
    emu.run(frames)


@pytest.fixture
def boot(rom):
    """A fresh boot, left on the title screen (no skip to song select)."""
    e = Emu(rom)
    e.run(BOOT_FRAMES)
    settle(e)
    yield e
    e.stop()


@pytest.fixture
def title(emu):
    emu.go_to(STATE_TITLE)
    settle(emu)
    return emu


def wait_state(emu, state, frames=60):
    for _ in range(frames):
        emu.run(1)
        if emu.read("hGameState") == state and emu.io(0xFF40) & 0x80:
            settle(emu)
            return
    raise AssertionError(f"state {emu.read('hGameState')}, wanted {state}")


def test_boot_shows_the_title(boot):
    assert boot.read("hGameState") == STATE_TITLE
    assert boot.io(0xFF40) & 0x80, "LCD on"
    boot.run(120)
    assert boot.read("hGameState") == STATE_TITLE, "the title waits for the player"
    assert map_text(boot, PLAY_ROW, ITEM_COL, 4) == "PLAY"
    assert map_text(boot, OPTIONS_ROW, ITEM_COL, 7) == "OPTIONS"
    assert boot.read("wTitleCursor") == 0
    # the logo: rows 1-6 use the title's own tiles (bank 1)
    logo = [boot.pb.memory[1, 0x9800 + r * 32 + c] for r in range(1, 7) for c in range(20)]
    assert sum(a & 0x08 for a in logo) > 20 * 8


def bar_steps(emu):
    """Heights of the 20 equalizer bars on screen, in 2-px steps, from the map."""
    m = emu.pb.memory
    rows = [[m[0, 0x9800 + r * 32 + c] for c in range(20)] for r in range(EQ_ROW + 2, EQ_ROW - 1, -1)]
    out = []
    for cells in zip(*rows):                    # bottom, middle, top
        total, below_full = 0, True
        for t in cells:
            if t == 0:
                below_full = False
                continue
            assert below_full, f"a gap in a bar: {cells}"
            assert T_EQ_2 <= t <= T_EQ_2 + 4, cells
            total += 4 if t == T_EQ_2 + 4 else t - T_EQ_2 + 1
            below_full = t == T_EQ_2 + 4        # only a full tile has one above it
        out.append(total)
    return out


def test_title_animates(boot):
    """The mascot hops on the beat in front of the moving equalizer."""
    oam = boot.addr("wShadowOAM")
    m = boot.pb.memory
    ys = []
    for _ in range(31):
        boot.run(1)
        ys.append(m[oam + 4])
    assert len(set(ys)) > 3 and max(ys) - min(ys) >= 8, "mascot hops"
    assert [m[oam + 4 * s + 1] for s in (1, 2, 3, 4)] == [80, 80, 88, 88], "centered"
    assert all(m[oam + 4 * s] == 0 for s in range(5, 40)), "nothing else is a sprite"


def test_title_equalizer(boot):
    seen = []
    for _ in range(240):                        # one round of the steps
        boot.run(1)
        heights = boot.read("wTitleEq", 20)
        assert all(h >> 4 <= 12 for h in heights)
        seen.append(bar_steps(boot))
    for c, bar in enumerate(zip(*seen)):
        assert len(set(bar)) >= 4, f"bar {c} moves"
    assert max(map(max, seen)) >= 9, "some reach the top row"
    # colors split 4:2:2 (SELECT / START, B, A), on each of the three rows
    for r in range(EQ_ROW, EQ_ROW + 3):
        pals = [map_attr(boot, r, c) for c in range(20)]
        assert pals == [3 | 8] * 10 + [5 | 8] * 5 + [7 | 8] * 5


def test_cursor_move_lifts_bars(title):
    """Up/Down kicks some bars, as button presses do in play."""
    while title.read("wTitleFrame") != 4:       # clear of the beat's own kicks
        title.run(1)
    title.run(6)
    title.pb.memory[title.addr("wTitleEq"):title.addr("wTitleEq") + 20] = [0] * 20
    title.press("DOWN")
    title.run(1)
    assert title.read("wTitleCursor") == 1
    assert max(title.read("wTitleEq", 20)) >= 100


def test_equalizer_palettes_stay_on_the_title(title):
    """The bars borrow BG palettes 3, 5 and 7: the next screen has its own."""
    def palette(n):
        out = []
        for k in range(8):
            title.pb.memory[0xFF68] = n * 8 + k
            out.append(title.pb.memory[0xFF69])
        return out
    title.run(2)
    on_title = [palette(n) for n in (3, 5)]
    title.go_to(STATE_OPTIONS)
    settle(title)
    assert all(a != palette(n) for a, n in zip(on_title, (3, 5)))


def test_title_menu_navigation(title):
    assert map_attr(title, PLAY_ROW, HILITE_COL) & 7 == PAL_SEL
    title.press("DOWN")
    title.run(3)
    assert title.read("wTitleCursor") == 1
    assert map_attr(title, PLAY_ROW, HILITE_COL) & 7 == PAL_TEXT
    assert map_attr(title, OPTIONS_ROW, HILITE_COL) & 7 == PAL_SEL
    y_options = title.read("wShadowOAM")
    title.press("DOWN")             # two items: wraps
    title.run(3)
    assert title.read("wTitleCursor") == 0
    assert title.read("wShadowOAM") == y_options - 16
    title.press("UP")
    title.run(3)
    assert title.read("wTitleCursor") == 1


def test_play_goes_to_song_select(title):
    title.press("A")
    wait_state(title, STATE_MENU)
    assert title.read("wPreviewOn") in (0, 1)


def test_start_always_means_play(title):
    title.press("DOWN")
    title.run(3)
    title.press("START")
    wait_state(title, STATE_MENU)


def test_options_item_opens_options(title):
    title.press("DOWN")
    title.run(3)
    title.press("A")
    wait_state(title, STATE_OPTIONS)


def test_b_on_song_select_goes_back_to_title(emu):
    emu.run(4)
    emu.press("B")
    wait_state(emu, STATE_TITLE)
    assert emu.read("wAudioPlaying") == 0, "the preview stopped"


def test_title_remembers_options_cursor(title):
    title.press("DOWN")
    title.run(3)
    title.press("A")
    wait_state(title, STATE_OPTIONS)
    title.press("B")
    wait_state(title, STATE_TITLE)
    assert title.read("wTitleCursor") == 1


def test_screenshot_title(boot):
    boot.run(17)
    boot.screenshot(ROOT / "build" / "title.png")
    assert boot.screen()[:, :, :3].std() > 10
