"""Menu module: song select and results screens (src/menu/)."""
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]

STATE_MENU, STATE_PLAY, STATE_RESULTS = 0, 1, 2

# Layout (src/menu/menu_gfx.inc)
LIST_ROW, VISIBLE, TITLE_COL = 5, 5, 2
ARROW_COL, ARROW_UP_ROW, ARROW_DOWN_ROW = 18, 4, 15
RES_TITLE_ROW, RES_SCORE_ROW, RES_JUDGE_ROW = 4, 6, 8
RES_COMBO_ROW, RES_HOLDS_ROW, RES_VALUE_END, RES_SCORE_END = 13, 14, 13, 14
RES_RANK_ROW, RES_RANK_COL, RES_FC_ROW = 8, 15, 12
INFO_COL, LEVEL_COL, LEN_END = 3, 11, 18             # "BPM nnn", star + level, "m:ss"
PAL_TEXT, PAL_SEL, PAL_RANK = 0, 2, 7
ATTR_BANK1 = 0x08
T_LEVEL = int(next(l.split()[3] for l in (ROOT / "src/menu/menu_gfx.inc").read_text().splitlines()
                   if l.startswith("DEF T_LEVEL ")))


@pytest.fixture(autouse=True)
def settled(emu):
    """The fixture's go_to(STATE_MENU) returns 2 frames after the switch; the
    LCD restart takes a few more before MenuUpdate runs (first press, preview)."""
    emu.run(6)


# --- helpers -----------------------------------------------------------------
def menu_songs(emu):
    """SongList indices listed in SongMenu."""
    base = emu.addr("SongMenu")
    return [emu.pb.memory[base + 1 + i] for i in range(emu.pb.memory[base])]


def song_header(emu, index):
    e = emu.addr("SongList") + 1 + 3 * index
    m = emu.pb.memory
    return m[e], m[e + 1] | m[e + 2] << 8


def song_title(emu, index):
    bank, addr = song_header(emu, index)
    raw = bytes(emu.pb.memory[bank, addr + 5:addr + 21])
    return raw.split(b"\0")[0].decode()


def song_lead(emu, index):
    bank, addr = song_header(emu, index)
    return emu.pb.memory[bank, addr + 33]                # SONGHDR_LEAD


EASY, NORMAL, HARD = 0, 1, 2                             # DIFF_*


def song_chart(emu, index, diff=NORMAL):
    """(level, chart address) of a chart table entry (SONGHDR_CHARTS)."""
    bank, addr = song_header(emu, index)
    m = emu.pb.memory
    e = addr + 36 + 3 * diff
    return m[bank, e], m[bank, e + 1] | m[bank, e + 2] << 8


def song_level(emu, index):
    return song_chart(emu, index)[0]


def song_word(emu, index, offset):
    bank, addr = song_header(emu, index)
    m = emu.pb.memory
    return m[bank, addr + offset] | m[bank, addr + offset + 1] << 8


def map_text(emu, row, col, n):
    a = 0x9800 + row * 32 + col
    return "".join(chr(t) if 0x20 <= t < 0x60 else " " for t in emu.pb.memory[0, a:a + n])


def map_tiles(emu, row, col, n):
    a = 0x9800 + row * 32 + col
    return list(emu.pb.memory[0, a:a + n])


def map_attr(emu, row, col):
    return emu.pb.memory[1, 0x9800 + row * 32 + col]


def write(emu, name, values, offset=0):
    a = emu.addr(name) + offset
    for i, v in enumerate(values):
        emu.pb.memory[a + i] = v


def wait_state(emu, state, frames=60):
    for _ in range(frames):
        emu.run(1)
        if emu.read("hGameState") == state and emu.io(0xFF40) & 0x80:
            return
    raise AssertionError(f"state {emu.read('hGameState')}, wanted {state}")


def reload_menu(emu, count=0):
    """Re-enter the song select through its test hook, with an optional
    longer list (SongMenu repeated to `count` entries)."""
    write(emu, "wMenuDebugCount", [count])
    write(emu, "wMenuDebug", [2])
    emu.run(2)
    wait_state(emu, STATE_MENU)
    emu.run(2)


def show_results(emu, score=0, judges=(0, 0, 0, 0), combo=0, holds=0, song=None):
    """Fill the playfield's result labels and open the results screen
    through the menu's test hook."""
    write(emu, "wScore", [(score >> (8 * i)) & 0xFF for i in range(4)])
    write(emu, "wJudgeCounts", [b for j in judges for b in (j & 0xFF, j >> 8)])
    write(emu, "wCombo", [combo & 0xFF, combo >> 8])
    if "wMaxCombo" in emu.syms:
        write(emu, "wMaxCombo", [combo & 0xFF, combo >> 8])
    write(emu, "wHoldsCompleted", [holds & 0xFF, holds >> 8])
    if song is not None:
        write(emu, "wCurrentSong", [song])
    write(emu, "wMenuDebug", [1])
    emu.run(2)
    wait_state(emu, STATE_RESULTS)
    emu.run(2)


def bcd(n):
    return int(str(n), 16)


def cursor_y(emu):
    return emu.read("wShadowOAM")


# --- song select -------------------------------------------------------------------
def test_boot_reaches_song_select(emu):
    assert emu.read("hGameState") == STATE_MENU
    assert emu.io(0xFF40) & 0x80, "LCD on"
    assert emu.read("wMenuCount") == len(menu_songs(emu)) >= 1
    assert emu.read("wMenuCursor") == 0


def test_list_shows_playable_songs(emu):
    songs = menu_songs(emu)
    for e, index in enumerate(songs[:VISIBLE]):
        row = LIST_ROW + 2 * e
        title = song_title(emu, index)
        assert map_text(emu, row, TITLE_COL, 16).rstrip() == title
        info = map_text(emu, row + 1, INFO_COL, LEN_END + 1 - INFO_COL)
        bpm = song_word(emu, index, 21)
        assert info.startswith(f"BPM {bpm}")
        level = song_level(emu, index)
        star = map_tiles(emu, row + 1, LEVEL_COL, 1)[0]
        if level:
            assert star == T_LEVEL and not map_attr(emu, row + 1, LEVEL_COL) & ATTR_BANK1
            assert map_text(emu, row + 1, LEVEL_COL + 1, 2).rstrip() == str(level)
        else:
            assert map_text(emu, row + 1, LEVEL_COL, 3) == "   "
        secs = int(song_word(emu, index, 31) / 59.7275)
        assert info.endswith(f"{secs // 60:2d}:{secs % 60:02d}")
    # test songs are not listed
    assert all(not song_title(emu, i).startswith("TEST") for i in songs)


def test_up_down_moves_selection(emu):
    n = len(menu_songs(emu))
    assert map_attr(emu, LIST_ROW, TITLE_COL) & 7 == PAL_SEL
    y0 = cursor_y(emu)
    emu.press("DOWN")
    emu.run(3)
    assert emu.read("wMenuCursor") == 1 % n
    if n > 1:
        assert map_attr(emu, LIST_ROW, TITLE_COL) & 7 == PAL_TEXT
        assert map_attr(emu, LIST_ROW + 2, TITLE_COL) & 7 == PAL_SEL
        assert cursor_y(emu) == y0 + 16
    emu.press("UP")
    emu.run(3)
    assert emu.read("wMenuCursor") == 0
    emu.press("UP")                 # wraps to the last song
    emu.run(3)
    assert emu.read("wMenuCursor") == n - 1


def test_held_button_acts_once_then_repeats(emu):
    reload_menu(emu, count=12)
    emu.hold("DOWN")
    emu.run(10)
    assert emu.read("wMenuCursor") == 1, "one move for one press"
    emu.run(30)
    emu.release("DOWN")
    assert emu.read("wMenuCursor") > 2, "auto-repeat while held"


def test_long_list_scrolls(emu):
    songs = menu_songs(emu)
    reload_menu(emu, count=12)
    assert emu.read("wMenuCount") == 12
    assert map_tiles(emu, ARROW_UP_ROW, ARROW_COL, 1)[0] != map_tiles(emu, ARROW_DOWN_ROW, ARROW_COL, 1)[0]
    for _ in range(6):
        emu.press("DOWN")
        emu.run(2)
    assert emu.read("wMenuCursor") == 6
    assert emu.read("wMenuScroll") == 2
    emu.run(2)
    # the cursor's entry is the last one on screen, highlighted
    row = LIST_ROW + 2 * (VISIBLE - 1)
    assert map_attr(emu, row, TITLE_COL) & 7 == PAL_SEL
    assert map_text(emu, row, TITLE_COL, 16).rstrip() == song_title(emu, songs[6 % len(songs)])
    assert map_text(emu, LIST_ROW, TITLE_COL, 16).rstrip() == song_title(emu, songs[2 % len(songs)])
    assert cursor_y(emu) == (row * 8) + 16
    # scroll arrows: both directions now
    up = map_tiles(emu, ARROW_UP_ROW, ARROW_COL, 1)[0]
    down = map_tiles(emu, ARROW_DOWN_ROW, ARROW_COL, 1)[0]
    sep = map_tiles(emu, ARROW_UP_ROW, 0, 1)[0]
    assert up != sep and down != sep and up != down

    # wrap from the top to the bottom of the list
    for _ in range(6):
        emu.press("UP")
        emu.run(2)
    assert emu.read("wMenuCursor") == 0 and emu.read("wMenuScroll") == 0
    emu.press("UP")
    emu.run(3)
    assert emu.read("wMenuCursor") == 11
    assert emu.read("wMenuScroll") == 12 - VISIBLE
    assert map_tiles(emu, ARROW_DOWN_ROW, ARROW_COL, 1)[0] == sep


def test_a_starts_the_selected_song(emu):
    songs = menu_songs(emu)
    pick = 1 if len(songs) > 1 else 0
    for _ in range(pick):
        emu.press("DOWN")
        emu.run(2)
    starts = emu.read("wSongStarts")
    emu.press("A")
    emu.run(20)                 # the play screen takes ~11 frames to set up
    assert emu.read("hGameState") == STATE_PLAY
    assert emu.read("wCurrentSong") == songs[pick]
    assert emu.read("wSongStarts") == (starts + 1) & 0xFF


def test_a_on_scrolled_entry_plays_that_song(emu):
    songs = menu_songs(emu)
    reload_menu(emu, count=12)
    for _ in range(7):
        emu.press("DOWN")
        emu.run(2)
    emu.press("A")
    emu.run(10)
    assert emu.read("hGameState") == STATE_PLAY
    assert emu.read("wCurrentSong") == songs[7 % len(songs)]


def test_preview_plays_selected_song(emu):
    songs = menu_songs(emu)
    assert emu.read("wPreviewOn") == 1
    f = emu.read16("wSongFrame")
    emu.run(30)
    assert emu.read16("wSongFrame") == f + 30
    if len(songs) > 1:
        emu.press("DOWN")
        emu.run(3)
        assert emu.read("wPreviewOn") == 0, "preview waits for the cursor to rest"
        emu.run(30)
        assert emu.read("wPreviewOn") == 1
        # the preview skips the lead-in: the clock starts at the lead
        lead = song_lead(emu, songs[1])
        assert lead <= emu.read16("wSongFrame") < lead + 30
        # the audio driver plays the selected song from that song's bank
        assert emu.read("wAudioBank") == song_header(emu, songs[1])[0]


def test_preview_starts_over_at_the_end(emu):
    songs = menu_songs(emu)
    shortest = min(range(len(songs)), key=lambda e: song_word(emu, songs[e], 31))
    for _ in range(shortest):
        emu.press("DOWN")
        emu.run(2)
    emu.run(20)
    assert emu.read("wPreviewOn") == 1
    length = song_word(emu, songs[shortest], 31)
    lead = song_lead(emu, songs[shortest])
    emu.run(length - lead + 10)
    assert emu.read("wPreviewOn") == 1
    assert lead <= emu.read16("wSongFrame") < lead + 40, "preview restarted"


def test_preview_starts_without_the_lead_in(emu):
    """Songs have 2 s of silence before the music (SONGHDR_LEAD); the preview
    starts the music at once, at song frame `lead`."""
    songs = menu_songs(emu)
    pick = songs.index(emu.song_index("FirstSteps"))
    if len(songs) < 2:
        pytest.skip("needs two songs (moving the cursor restarts the preview)")
    # move onto it from another entry, so its preview starts while we watch
    away = 1 if pick == 0 else pick - 1
    for _ in range(away):
        emu.press("DOWN")
        emu.run(2)
    emu.press("UP" if away > pick else "DOWN")
    emu.run(2)
    assert emu.read("wPreviewOn") == 0
    trig = emu.read("wAudioTrigCount", 4)               # stopped meanwhile
    lead = song_lead(emu, songs[pick])
    assert lead == round(2 * 59.7275)
    for _ in range(60):
        if emu.read("wPreviewOn"):
            break
        emu.run(1)
    assert emu.read("wPreviewOn") == 1
    f = emu.read16("wSongFrame")
    assert lead - 1 <= f <= lead + 1
    emu.run(5)
    # FirstSteps' bass (pulse 2) has a note on the music's frame 0
    assert emu.read("wAudioTrigCount", 4)[1] != trig[1], "music plays at once"
    assert emu.read16("wSongFrame") == f + 5
    sound = emu.sound()
    assert (sound != sound[0]).any(), "audible"


def test_menu_returns_to_last_played_song(emu):
    songs = menu_songs(emu)
    if len(songs) < 2:
        pytest.skip("needs two songs")
    write(emu, "wCurrentSong", [songs[1]])
    reload_menu(emu)
    assert emu.read("wMenuCursor") == 1


# --- albums ----------------------------------------------------------------------------
ALBUM_ROW = ARROW_UP_ROW


def album_table(emu, label="SongAlbums"):
    """[(label column, label text, [SongList indices])] of an album table
    (tools/gen_song_list.py); entry 0 is ALL SONGS."""
    m = emu.pb.memory
    base = emu.addr(label)
    word = lambda a: m[a] | m[a + 1] << 8
    out = []
    for k in range(m[base]):
        lab, lst = word(base + 1 + 4 * k), word(base + 3 + 4 * k)
        text = ""
        a = lab + 1
        while m[a]:
            text += chr(m[a])
            a += 1
        out.append((m[lab], text, [m[lst + 1 + i] for i in range(m[lst])]))
    return out


def debug_all_menu(emu):
    """The song select with every song and the albums of the test songs
    (songs/test_diff*.asm, test_auto.asm)."""
    write(emu, "wMenuDebugAll", [1])
    reload_menu(emu)
    albums = album_table(emu, "SongAlbumsAll")
    names = [t.strip(" <>") for _, t, _ in albums]
    assert "TEST ALBUM A" in names and "TEST ALBUM B" in names
    return albums


def listed_titles(emu, n):
    return [map_text(emu, LIST_ROW + 2 * e, TITLE_COL, 16).rstrip() for e in range(min(n, VISIBLE))]


def test_album_tables(emu):
    menu = album_table(emu)
    every = album_table(emu, "SongAlbumsAll")
    assert menu[0][1] == every[0][1] == " < ALL SONGS > "
    assert menu[0][2] == menu_songs(emu)
    assert every[0][2] == list(range(emu.read("SongList")))
    names = [t.strip(" <>") for _, t, _ in every[1:]]
    assert "TEST ALBUM A" in names and "TEST ALBUM B" in names
    # albums sorted by name, songs by title
    for table in (menu, every):
        albums = [t.strip(" <>") for _, t, _ in table[1:]]
        assert albums == sorted(albums)
    for _, _, songs in menu:
        titles = [song_title(emu, i) for i in songs]
        assert titles == sorted(titles)
    a = every[1 + names.index("TEST ALBUM A")][2]
    assert sorted(song_title(emu, i) for i in a) == ["TEST DIFF", "TEST DIFF EH"]
    # test songs are in no album of the song select
    for _, _, songs in menu[1:]:
        assert all(not song_title(emu, i).startswith("TEST") for i in songs)
    for col, text, _ in menu + every:
        assert col + len(text) <= ARROW_COL


def test_song_select_shows_its_albums(emu):
    """The song select without test hooks: ALL SONGS and the songs' albums."""
    albums = album_table(emu)
    if len(albums) == 1:                        # no song has an album: no label
        sep = map_tiles(emu, ARROW_DOWN_ROW, 0, 1)[0]
        assert map_tiles(emu, ALBUM_ROW, 0, ARROW_COL) == [sep] * ARROW_COL
        emu.press("RIGHT")
        emu.run(3)
        assert emu.read("wMenuAlbum") == 0
        return
    for k in list(range(1, len(albums))) + [0]:
        emu.press("RIGHT")
        emu.run(3)
        col, text, songs = albums[k]
        assert emu.read("wMenuAlbum") == k and emu.read("wMenuCount") == len(songs)
        assert map_text(emu, ALBUM_ROW, col, len(text)) == text


def test_left_right_page_through_albums(emu):
    albums = debug_all_menu(emu)
    n = len(albums)

    def check(k):
        col, text, songs = albums[k]
        assert emu.read("wMenuAlbum") == k
        assert emu.read("wMenuCount") == len(songs)
        assert map_text(emu, ALBUM_ROW, col, len(text)) == text
        assert map_attr(emu, ALBUM_ROW, col + len(text) // 2) == 5 | ATTR_BANK1   # PAL_CG
        top = emu.read("wMenuScroll")
        shown = songs[top:top + VISIBLE]
        assert listed_titles(emu, len(shown)) == [song_title(emu, i) for i in shown]
        assert song_title(emu, songs[emu.read("wMenuCursor")]) in listed_titles(emu, len(shown))

    check(0)
    for k in list(range(1, n)) + [0]:           # Right: next album, wraps to ALL SONGS
        emu.press("RIGHT")
        emu.run(3)
        check(k)
    emu.press("LEFT")                           # Left from ALL SONGS: the last album
    emu.run(3)
    check(n - 1)
    # the label is drawn over the separator, the rest of the row stays a line
    col, text, _ = albums[n - 1]
    sep = map_tiles(emu, ARROW_DOWN_ROW, 0, 1)[0]
    if col:
        assert map_tiles(emu, ALBUM_ROW, 0, 1)[0] == sep
    assert map_tiles(emu, ALBUM_ROW, col + len(text), 1)[0] == sep


def test_album_change_keeps_the_selected_song(emu):
    albums = debug_all_menu(emu)
    n = len(albums)

    def step(to):                               # to a neighboring album (they wrap)
        emu.press("RIGHT" if (emu.read("wMenuAlbum") + 1) % n == to else "LEFT")
        emu.run(4)
        assert emu.read("wMenuAlbum") == to

    # an album next to ALL SONGS with two songs or more, and its other neighbor
    t = next(k for k in (n - 1, 1) if len(albums[k][2]) >= 2)
    other = t - 1 if t == n - 1 else t + 1
    song = albums[t][2][1]                      # its second song
    assert song not in albums[other][2]
    write(emu, "wCurrentSong", [song])
    reload_menu(emu)
    assert emu.read("wMenuCursor") == song      # ALL SONGS = every song with wMenuDebugAll
    emu.run(30)
    assert emu.read("wPreviewOn") == 1
    preview = emu.read16("wSongFrame")
    step(t)
    assert emu.read("wMenuCursor") == 1, "still the same song"
    assert emu.read("wMenuScroll") == 0
    assert emu.read("wPreviewOn") == 1 and emu.read16("wSongFrame") > preview, "its preview plays on"
    assert map_attr(emu, LIST_ROW + 2, TITLE_COL) & 7 == PAL_SEL
    # back to ALL SONGS: on that song, scrolled to it
    step(0)
    assert emu.read("wMenuCursor") == song
    s = emu.read("wMenuScroll")
    assert s <= song < s + VISIBLE
    assert map_attr(emu, LIST_ROW + 2 * (song - s), TITLE_COL) & 7 == PAL_SEL
    # an album without that song: its first song, a new preview
    step(t)
    step(other)
    assert emu.read("wMenuCursor") == 0 and emu.read("wMenuScroll") == 0
    assert emu.read("wPreviewOn") == 0
    assert map_attr(emu, LIST_ROW, TITLE_COL) & 7 == PAL_SEL


def test_album_is_kept_across_screens(emu):
    albums = debug_all_menu(emu)
    emu.press("RIGHT")
    emu.run(3)
    col, text, songs = albums[1]
    emu.press("A")                              # play its first song
    emu.run(20)
    assert emu.read("hGameState") == STATE_PLAY
    assert emu.read("wCurrentSong") == songs[0]
    emu.go_to(STATE_MENU)
    emu.run(4)
    assert emu.read("wMenuAlbum") == 1
    assert emu.read("wMenuCount") == len(songs)
    assert emu.read("wMenuCursor") == 0
    assert map_text(emu, ALBUM_ROW, col, len(text)) == text


def test_screenshot_song_select_album(emu):
    debug_all_menu(emu)
    emu.press("RIGHT")
    emu.run(12)
    emu.screenshot(ROOT / "build" / "menu_album.png")


# --- results -------------------------------------------------------------------------
def test_results_show_the_numbers(emu):
    songs = menu_songs(emu)
    show_results(emu, score=bcd(51234), judges=(120, 30, 5, 2), combo=88, holds=7,
                 song=songs[0])
    assert map_text(emu, RES_TITLE_ROW, 0, 20).strip() == song_title(emu, songs[0])
    assert map_text(emu, RES_SCORE_ROW, RES_SCORE_END - 7, 8) == "00051234"
    for i, n in enumerate((120, 30, 5, 2)):
        assert map_text(emu, RES_JUDGE_ROW + i, RES_VALUE_END - 2, 3) == f"{n:3d}"
    assert map_text(emu, RES_COMBO_ROW, RES_VALUE_END - 3, 4) == "  88"
    assert map_text(emu, RES_HOLDS_ROW, RES_VALUE_END - 2, 3) == "  7"
    assert map_text(emu, RES_COMBO_ROW, 1, 9) == "MAX COMBO"
    # (240 + 30) / 314 = 86% -> A
    assert emu.read("wResultsRank") == 1
    assert emu.read("wFullCombo") == 0
    assert map_attr(emu, RES_RANK_ROW, RES_RANK_COL) & 7 == PAL_RANK
    assert map_text(emu, RES_FC_ROW, RES_RANK_COL, 4) == "    "
    emu.screenshot(ROOT / "build" / "results.png")


@pytest.mark.parametrize("judges, rank, fc", [
    ((100, 0, 0, 0), 0, 1),      # all Great: S, full combo
    ((90, 10, 0, 0), 0, 1),      # 95%: S
    ((80, 20, 0, 0), 1, 1),      # 90%: A
    ((50, 40, 10, 0), 2, 0),     # 70%: B
    ((20, 60, 10, 10), 3, 0),    # 50%: C
    ((0, 10, 20, 70), 4, 0),     # 5%: D
    ((0, 0, 0, 0), 4, 0),        # nothing judged: D
])
def test_rank(emu, judges, rank, fc):
    show_results(emu, judges=judges)
    assert emu.read("wResultsRank") == rank
    assert emu.read("wFullCombo") == fc
    assert (map_text(emu, RES_FC_ROW, RES_RANK_COL, 4) == "FULL") == bool(fc)
    # the rank letter's tiles differ per rank
    tiles = map_tiles(emu, RES_RANK_ROW + 1, RES_RANK_COL, 4)
    assert any(tiles)


def test_results_a_returns_to_song_select(emu):
    show_results(emu, judges=(10, 0, 0, 0))
    emu.press("A")
    wait_state(emu, STATE_MENU)
    emu.run(2)
    assert emu.read("hGameState") == STATE_MENU
    assert map_text(emu, LIST_ROW, TITLE_COL, 16).strip() != ""


def test_results_start_returns_to_song_select(emu):
    show_results(emu)
    emu.press("START")
    wait_state(emu, STATE_MENU)


def test_results_b_retries(emu):
    songs = menu_songs(emu)
    song = songs[-1]
    show_results(emu, judges=(1, 2, 3, 4), song=song)
    starts = emu.read("wSongStarts")
    emu.press("B")
    for _ in range(20):                     # loading the song takes about 10 frames
        if emu.read("wSongStarts") != starts:
            break
        emu.run(1)
    emu.run(5)                              # ... and it starts only once
    assert emu.read("hGameState") == STATE_PLAY
    assert emu.read("wCurrentSong") == song
    assert emu.read("wSongStarts") == (starts + 1) & 0xFF


def test_results_ignore_button_held_on_entry(emu):
    emu.hold("A")
    show_results(emu)
    emu.run(10)
    assert emu.read("hGameState") == STATE_RESULTS, "A held from play must not skip results"
    emu.release("A")
    emu.run(2)
    emu.press("A")
    wait_state(emu, STATE_MENU)


def test_screenshot_song_select(emu):
    write(emu, "wFrontDebugRecordData", [0x34, 0x12, 0x05, 0x00, 1, 3, 4, 0])
    write(emu, "wFrontDebugRecord", [1])
    reload_menu(emu)
    emu.run(10)
    emu.screenshot(ROOT / "build" / "menu.png")
    assert emu.screen()[:, :, :3].std() > 10


# --- best results on the song select ---------------------------------------------
RECORD_ROW, REC_LABEL_COL, REC_SCORE_COL, REC_RANK_COL, REC_MARK_COL = 16, 1, 4, 13, 15
PAL_BAND = 6
RES_NEW_ROW, RES_NEW_COL = RES_SCORE_ROW + 1, RES_SCORE_END - 11


def record(score=0, rank=0xFF, flags=0, plays=0):
    return [(score >> (8 * i)) & 0xFF for i in range(4)] + [rank, flags, plays & 0xFF, plays >> 8]


def fake_record(emu, rec):
    """Make FrontReadRecord return `rec` (test hook) instead of asking the
    save module."""
    write(emu, "wFrontDebugRecordData", rec)
    write(emu, "wFrontDebugRecord", [1])


def rom_words(emu, name, n):
    bank, addr = emu.syms[name]
    m = emu.pb.memory
    return [m[bank, addr + 2 * i] | m[bank, addr + 2 * i + 1] << 8 for i in range(n)]


def test_record_line_new_when_never_played(emu):
    fake_record(emu, record(rank=0xFF))
    reload_menu(emu)
    assert map_text(emu, RECORD_ROW, 0, 20).strip() == "NEW"
    assert map_attr(emu, RECORD_ROW, REC_LABEL_COL) & 7 == PAL_RANK
    # the save stub's all-zero record (0 plays) counts as never played too
    write(emu, "wFrontDebugRecord", [0])
    reload_menu(emu)
    if emu.read16("wSaveRecord", 6) == 0:
        assert map_text(emu, RECORD_ROW, 0, 20).strip() == "NEW"


@pytest.mark.parametrize("rank, flags, mark", [
    (1, 3, "FC"), (2, 1, "CLEAR"), (4, 0, ""), (0, 3, "FC")])
def test_record_line_shows_the_best(emu, rank, flags, mark):
    fake_record(emu, record(score=bcd(51234), rank=rank, flags=flags, plays=2))
    reload_menu(emu)
    row = map_text(emu, RECORD_ROW, 0, 20)
    assert row[REC_LABEL_COL:REC_LABEL_COL + 2] == "HI"
    assert row[REC_SCORE_COL:REC_SCORE_COL + 8] == "00051234"
    assert row[REC_RANK_COL] == "SABCD"[rank]
    assert row[REC_MARK_COL:].rstrip() == mark
    assert map_attr(emu, RECORD_ROW, REC_SCORE_COL) & 7 == PAL_BAND
    assert map_attr(emu, RECORD_ROW, REC_RANK_COL) & 7 == PAL_RANK
    # palette PAL_RANK: color 3 = the rank's color, color 2 = the mark's
    pal = [emu.read16("wRecordPal", 2 * i) for i in range(4)]
    assert pal[3] == rom_words(emu, "MenuRecordRankColors", 5)[rank]
    if mark:
        assert pal[2] == rom_words(emu, "MenuRecordMarkColors", 3)[0 if mark == "FC" else 1]


def test_record_line_follows_the_cursor(emu):
    songs = menu_songs(emu)
    if len(songs) < 2:
        pytest.skip("needs two songs")
    fake_record(emu, record(rank=0xFF))
    reload_menu(emu)
    assert map_text(emu, RECORD_ROW, 0, 20).strip() == "NEW"
    fake_record(emu, record(score=bcd(777), rank=3, flags=1, plays=1))
    emu.press("DOWN")
    emu.run(3)
    assert map_text(emu, RECORD_ROW, REC_SCORE_COL, 8) == "00000777"


# --- results save the result ------------------------------------------------------
@pytest.mark.parametrize("judges, rank, flags", [
    ((100, 0, 0, 0), 0, 3),      # S, full combo (and cleared)
    ((50, 40, 10, 0), 2, 1),     # B: cleared
    ((20, 60, 10, 10), 3, 1),    # C: cleared (50%)
    ((0, 10, 20, 70), 4, 0),     # D: not cleared
])
def test_results_save_the_result(emu, judges, rank, flags):
    songs = menu_songs(emu)
    saves = emu.read("wResultSaves")
    show_results(emu, score=bcd(43210), judges=judges, song=songs[-1])
    assert emu.read("wResultSaves") == saves + 1, "SaveWriteResult called once"
    assert emu.read("wResultSavedSong") == songs[-1]
    assert emu.read("wResultSavedRecord", 8) == record(bcd(43210), rank, flags, plays=1)


@pytest.mark.parametrize("best, score, new", [
    (record(bcd(1000), 2, 1, 3), bcd(2000), True),
    (record(bcd(1000), 2, 1, 3), bcd(1000), False),
    (record(bcd(99000), 0, 3, 3), bcd(2000), False),
    (record(0x12000000, 0, 3, 3), 0x11999999, False),   # compares every byte
    (record(rank=0xFF), bcd(10), True),                   # first play
    (record(rank=0xFF), 0, False),
])
def test_results_new_record(emu, best, score, new):
    fake_record(emu, best)
    show_results(emu, score=score, judges=(10, 0, 0, 0))
    assert emu.read("wNewRecord") == int(new)
    text = map_text(emu, RES_NEW_ROW, RES_NEW_COL, 10)
    assert text == ("NEW RECORD" if new else " " * 10)
    if new:
        emu.run(40)                 # flashes, stays readable
        assert map_text(emu, RES_NEW_ROW, RES_NEW_COL, 10) == "NEW RECORD"


def test_song_select_clean_after_playing(emu):
    """The play screen draws into VRAM bank 1 tiles 0-98; coming back, the
    song list must look exactly as it does after boot (regression: lane
    bitmap showed through bank 1 tile 0 as dashes)."""
    import numpy as np
    emu.run(30)
    clean = emu.screen()[32:120, :, :3].copy()     # list rows, not the record row
    emu.start_song("FirstSteps", settle=200)        # draws lanes and beat lines
    emu.go_to(0)
    emu.run(40)
    after = emu.screen()[32:120, :, :3]
    # allow the bobbing cursor (x < 16) to differ
    assert (after[:, 16:] == clean[:, 16:]).all()


# --- Preview autoplay ----------------------------------------------------------
CH_SIZEOF, CH_SFX = 16, 14                               # src/audio/audio.asm
CHART_NOTE, CHART_HOLD, CHART_KEYSOUND, CHART_END = 1, 2, 3, 0xFF
SOUND_SILENT = 0xFE


def song_note_sounds(emu, index):
    """(frame, sound) of every chart note and hold start, in chart order."""
    bank, _ = song_header(emu, index)
    m = emu.pb.memory
    p = song_chart(emu, index)[1]                        # the NORMAL chart
    events = []
    while True:
        frame, kind = m[bank, p] | m[bank, p + 1] << 8, m[bank, p + 2]
        if kind == CHART_END:
            return events
        if kind == CHART_NOTE:
            events.append((frame, m[bank, p + 4]))
            p += 5
        elif kind == CHART_HOLD:
            events.append((frame, m[bank, p + 6]))
            p += 7
        else:
            assert kind == CHART_KEYSOUND
            p += 5


def song_sound(emu, index, sound):
    """(channel, frames) of a sound table entry."""
    bank, _ = song_header(emu, index)
    e = song_word(emu, index, 27) + 8 * sound            # SONGHDR_SOUNDS
    return emu.pb.memory[bank, e] & 3, emu.pb.memory[bank, e + 2]


def test_preview_plays_the_note_sounds(emu):
    """The preview is the song as a perfect player hears it: the music plus
    every note's own sound at its frame (the driver autoplays the chart)."""
    songs = menu_songs(emu)
    pick = songs.index(emu.song_index("FirstSteps"))
    if len(songs) < 2:
        pytest.skip("needs two songs (moving the cursor restarts the preview)")
    away = 1 if pick == 0 else pick - 1
    for _ in range(away):
        emu.press("DOWN")
        emu.run(2)
    emu.press("UP" if away > pick else "DOWN")
    for _ in range(60):
        emu.run(1)
        if emu.read("wPreviewOn"):
            break
    assert emu.read("wPreviewOn") == 1
    index = songs[pick]
    notes = [(f, s) for f, s in song_note_sounds(emu, index) if s < SOUND_SILENT]
    start = emu.read16("wSongFrame")
    window = [(f, s) for f, s in notes if start < f <= start + 400]
    assert len(window) >= 10
    played = 0
    for frame in range(start + 1, window[-1][0] + 1):
        emu.run(1)
        assert emu.read16("wSongFrame") == frame
        due = {}
        for f, s in window:
            if f == frame:                               # last one wins a channel
                ch, length = song_sound(emu, index, s)
                due[ch] = length
        for ch, length in due.items():
            sfx = emu.read("wChannels", offset=ch * CH_SIZEOF + CH_SFX)
            assert sfx == length, f"frame {frame}: note sound on channel {ch}"
            played += 1
    assert played >= 10


def test_play_does_not_autoplay(emu):
    """Only the preview autoplays: in play the notes sound when hit."""
    emu.start_song("FirstSteps")
    assert emu.read16("wAutoChart") == 0
    emu.run(400)                                         # notes go by, nobody presses
    assert emu.read16("wAutoChart") == 0
    assert emu.read("wChannels", 4 * CH_SIZEOF)[CH_SFX::CH_SIZEOF] == [0] * 4
