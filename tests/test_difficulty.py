"""Difficulties (song.inc chart table): a song has up to three charts, EASY,
NORMAL and HARD. One chosen difficulty (wDifficulty) applies to the whole
song select: each song plays its chart for it, or the closest one it has
(easier first). Select picks the selected song's next chart.

Test songs: songs/test_diff.asm (EASY 2, NORMAL 5, HARD 10; 1, 2 and 3 notes)
and songs/test_diff_eh.asm (EASY 3 and HARD 7, no NORMAL).
"""
import pytest

from conftest import ROOT
from test_menu import (ATTR_BANK1, INFO_COL, LEVEL_COL, LIST_ROW, PAL_SEL, PAL_TEXT, RECORD_ROW,
                       REC_SCORE_COL, RES_TITLE_ROW, STATE_MENU, STATE_PLAY, STATE_RESULTS, T_LEVEL,
                       VISIBLE, bcd, map_attr, map_text, map_tiles, reload_menu, show_results,
                       write)
from test_play import start
from test_save import SaveEmu, song_id

EASY, NORMAL, HARD = 0, 1, 2
NAMES = {EASY: "EASY", NORMAL: "NORMAL", HARD: "HARD"}
TABS_ROW = 3
TAB_COLS = {EASY: 1, NORMAL: 7, HARD: 15}
PAL_GOLD, PAL_PO, PAL_CG = 1, 4, 5
DIM = PAL_TEXT | ATTR_BANK1
TAB_ATTR = {EASY: PAL_CG, NORMAL: PAL_GOLD, HARD: PAL_PO | ATTR_BANK1}   # green, gold, pink
STAR_ATTR = {EASY: PAL_CG, NORMAL: PAL_GOLD, HARD: PAL_PO}
T_LEVEL2 = int(next(l.split()[3] for l in (ROOT / "src/menu/menu_gfx.inc").read_text().splitlines()
                    if l.startswith("DEF T_LEVEL2 ")))
STAR_TILE = {EASY: T_LEVEL, NORMAL: T_LEVEL, HARD: T_LEVEL2}
LEVELS = {"TestDiff": {EASY: 2, NORMAL: 5, HARD: 10}, "TestDiffEH": {EASY: 3, HARD: 7}}
SUFFIX = {EASY: "Easy", NORMAL: "", HARD: "Hard"}


def chart_span(emu, song, diff):
    """[first, end) address of a test song's chart (charts are written in
    EASY, NORMAL, HARD order, then <Song>_ChartEnd)."""
    labels = sorted(emu.addr(f"{song}_Chart{SUFFIX[d]}") for d in LEVELS[song])
    start = emu.addr(f"{song}_Chart{SUFFIX[diff]}")
    return start, ([a for a in labels if a > start] + [emu.addr(f"{song}_ChartEnd")])[0]


def set_difficulty(emu, diff):
    write(emu, "wDifficulty", [diff])


def all_songs_menu(emu, song):
    """The song select listing every song (test hook), cursor on `song`."""
    write(emu, "wMenuDebugAll", [1])
    write(emu, "wCurrentSong", [emu.song_index(song)])
    reload_menu(emu)


def entry_row(emu, song):
    """Screen row of a song's title on the song select."""
    e = emu.song_index(song) - emu.read("wMenuScroll")
    assert 0 <= e < VISIBLE
    return LIST_ROW + 2 * e


def tabs(emu):
    """{difficulty: attribute} of the tabs shown, and the row's text."""
    text = map_text(emu, TABS_ROW, 0, 20)
    shown = {d: map_attr(emu, TABS_ROW, c) for d, c in TAB_COLS.items()
             if text[c:c + len(NAMES[d])] == NAMES[d]}
    return shown, text


def press_select(emu):
    emu.press("SELECT")
    emu.run(4)                    # rebuilt, copied in VBlank


# --- play ------------------------------------------------------------------------
@pytest.mark.parametrize("diff", [EASY, NORMAL, HARD])
def test_play_uses_the_chosen_chart(emu, diff):
    set_difficulty(emu, diff)
    start(emu, "TestDiff")
    assert emu.read("wPlayDiff") == diff
    first, end = chart_span(emu, "TestDiff", diff)
    assert first <= emu.read16("wLoadPtr") < end


@pytest.mark.parametrize("chosen, played", [(EASY, EASY), (NORMAL, EASY), (HARD, HARD)])
def test_play_falls_back_to_the_closest_chart(emu, chosen, played):
    """No NORMAL chart: NORMAL plays EASY (easier first)."""
    set_difficulty(emu, chosen)
    start(emu, "TestDiffEH")
    assert emu.read("wPlayDiff") == played
    first, end = chart_span(emu, "TestDiffEH", played)
    assert first <= emu.read16("wLoadPtr") < end
    assert emu.read("wDifficulty") == chosen, "the choice itself stays"


def test_single_chart_songs_play_normal_whatever_the_choice(emu):
    set_difficulty(emu, HARD)
    start(emu, "TestPlay")
    assert emu.read("wPlayDiff") == NORMAL


# --- song select -------------------------------------------------------------------
def test_tabs_show_the_selected_songs_charts(emu):
    set_difficulty(emu, NORMAL)
    all_songs_menu(emu, "TestDiff")
    shown, text = tabs(emu)
    assert text == " EASY  NORMAL  HARD "
    assert shown == {EASY: DIM, NORMAL: TAB_ATTR[NORMAL], HARD: DIM}
    for c in range(TAB_COLS[NORMAL], TAB_COLS[NORMAL] + 6):
        assert map_attr(emu, TABS_ROW, c) == TAB_ATTR[NORMAL]


def test_tabs_of_a_song_without_normal(emu):
    set_difficulty(emu, NORMAL)
    all_songs_menu(emu, "TestDiffEH")
    shown, text = tabs(emu)
    assert text == " EASY          HARD "
    assert shown == {EASY: TAB_ATTR[EASY], HARD: DIM}   # NORMAL plays EASY


def test_tabs_of_a_song_with_one_chart(emu):
    set_difficulty(emu, HARD)
    all_songs_menu(emu, "TestPlay")                    # NORMAL only
    shown, text = tabs(emu)
    assert text.strip() == "NORMAL" and shown == {NORMAL: TAB_ATTR[NORMAL]}


def test_select_cycles_through_the_charts(emu):
    set_difficulty(emu, NORMAL)
    all_songs_menu(emu, "TestDiff")
    row = entry_row(emu, "TestDiff") + 1
    for want in (HARD, EASY, NORMAL, HARD):
        press_select(emu)
        assert emu.read("wDifficulty") == want
        shown, _ = tabs(emu)
        assert shown[want] == TAB_ATTR[want]
        assert all(a == DIM for d, a in shown.items() if d != want)
        # the selected entry: a white star, the chart's level
        assert map_tiles(emu, row, LEVEL_COL, 1) == [T_LEVEL]
        assert map_attr(emu, row, LEVEL_COL) == PAL_SEL
        assert map_text(emu, row, LEVEL_COL + 1, 2).rstrip() == str(LEVELS["TestDiff"][want])


def test_select_skips_missing_charts(emu):
    set_difficulty(emu, NORMAL)                        # plays EASY
    all_songs_menu(emu, "TestDiffEH")
    press_select(emu)
    assert emu.read("wDifficulty") == HARD
    press_select(emu)
    assert emu.read("wDifficulty") == EASY


def test_select_does_nothing_on_a_song_with_one_chart(emu):
    set_difficulty(emu, HARD)
    all_songs_menu(emu, "TestPlay")                    # NORMAL only
    press_select(emu)
    assert emu.read("wDifficulty") == HARD
    assert emu.read("hGameState") == STATE_MENU


@pytest.mark.parametrize("chosen, shown", [(HARD, HARD), (NORMAL, NORMAL), (EASY, EASY)])
def test_other_entries_show_their_charts_level_in_its_color(emu, chosen, shown):
    """TEST DIFF, above the selected TEST DIFF EH: its star in the
    difficulty's color and the level of the chart it would play."""
    set_difficulty(emu, chosen)
    all_songs_menu(emu, "TestDiffEH")
    row = entry_row(emu, "TestDiff") + 1
    assert map_text(emu, row, INFO_COL, 7) == "BPM 120"
    assert map_tiles(emu, row, LEVEL_COL, 1) == [STAR_TILE[shown]]
    assert map_attr(emu, row, LEVEL_COL) == STAR_ATTR[shown]
    assert map_text(emu, row, LEVEL_COL + 1, 2).rstrip() == str(LEVELS["TestDiff"][shown])


def test_entry_of_a_song_without_normal_shows_the_fallback(emu):
    set_difficulty(emu, NORMAL)
    all_songs_menu(emu, "TestDiff")                    # the last entry on screen
    emu.press("DOWN")                                  # cursor to TEST DIFF EH
    emu.run(4)
    emu.press("UP")                                    # and back: EH not selected
    emu.run(4)
    row = entry_row(emu, "TestDiffEH") + 1
    assert map_tiles(emu, row, LEVEL_COL, 1) == [STAR_TILE[EASY]]
    assert map_attr(emu, row, LEVEL_COL) == STAR_ATTR[EASY]
    assert map_text(emu, row, LEVEL_COL + 1, 2).rstrip() == "3"


def test_preview_autoplays_the_chart_that_would_play(emu):
    for chosen, played in ((HARD, HARD), (NORMAL, EASY)):
        set_difficulty(emu, chosen)
        all_songs_menu(emu, "TestDiffEH")
        emu.run(30)                                    # the preview has started
        assert emu.read("wPreviewOn") == 1
        assert emu.read16("wAutoChart") == emu.addr(f"TestDiffEH_Chart{SUFFIX[played]}")


def test_select_restarts_the_preview_with_the_new_chart(emu):
    set_difficulty(emu, NORMAL)
    all_songs_menu(emu, "TestDiff")
    emu.run(30)
    press_select(emu)
    emu.run(30)
    assert emu.read("wPreviewOn") == 1
    assert emu.read16("wAutoChart") == emu.addr("TestDiff_ChartHard")


# --- records and results ---------------------------------------------------------------
@pytest.fixture
def save_emu(rom):
    e = SaveEmu()
    yield e
    e.stop()


def test_each_chart_has_its_own_record(save_emu):
    e = save_emu
    song = e.song_index("TestDiff")
    e.write_result(song, 51234, 1, 1, diff=HARD)
    assert e.read_record(song, HARD)["score"] == 51234
    assert e.read_record(song, NORMAL)["rank"] == 0xFF
    assert e.read_record(song, EASY)["rank"] == 0xFF
    e.write_result(song, 777, 3, 1, diff=EASY)
    assert e.read_record(song, EASY)["score"] == 777
    assert e.read_record(song, HARD)["score"] == 51234
    # the IDs: title, BPM, length (+ the difficulty unless NORMAL)
    ids = {e.sram(0xA000 + 16 + 12 * i) | e.sram(0xA000 + 17 + 12 * i) << 8 for i in range(64)}
    assert {song_id(e.header(song), HARD), song_id(e.header(song), EASY)} <= ids
    assert song_id(e.header(song), NORMAL) not in ids


def test_normal_keeps_the_id_from_before_difficulties(save_emu):
    e = save_emu
    song = e.song_index("FirstSteps")
    e.write_result(song, 100, 2, 1, diff=NORMAL)
    assert e.sram(0xA000 + 16) | e.sram(0xA000 + 17) << 8 == song_id(e.header(song))


def test_the_chosen_difficulty_is_saved(save_emu):
    e = save_emu
    assert e.read("wDifficulty") == NORMAL             # a fresh save
    e.pb.memory[e.addr("wDifficulty")] = HARD
    e.write_result(e.song_index("TestDiff"), 1, 4, 0, diff=HARD)
    assert e.sram(0xA000 + 7) == HARD + 1
    again = SaveEmu(sram=e.dump())
    assert again.read("wDifficulty") == HARD
    again.stop()


def test_older_saves_choose_normal(save_emu):
    data = save_emu.dump()
    assert data[7] == 0                                # never written
    again = SaveEmu(sram=data)
    assert again.read("wDifficulty") == NORMAL
    again.stop()


def test_record_line_shows_the_chosen_charts_record(save_emu):
    e = save_emu
    song = e.song_index("TestDiff")
    e.write_result(song, 51234, 1, 1, diff=HARD)
    e.go_to(STATE_MENU)
    write(e, "wDifficulty", [NORMAL])
    all_songs_menu(e, "TestDiff")
    assert map_text(e, RECORD_ROW, 0, 20).strip() == "NEW"
    press_select(e)                                    # HARD
    row = map_text(e, RECORD_ROW, 0, 20)
    assert row[REC_SCORE_COL:REC_SCORE_COL + 8] == "00051234"


@pytest.mark.parametrize("song, played, chosen, text", [
    ("TestDiff", HARD, HARD, "HARD  10"),
    ("TestDiff", NORMAL, NORMAL, "NORMAL  5"),
    ("TestDiffEH", NORMAL, EASY, "EASY  3"),       # no NORMAL chart: EASY
])
def test_results_show_and_save_the_chart(emu, song, played, chosen, text):
    write(emu, "wPlayDiff", [played])
    show_results(emu, score=bcd(1000), judges=(1, 0, 0, 0), combo=1, song=emu.song_index(song))
    row = map_text(emu, RES_TITLE_ROW + 1, 0, 20)
    assert row.strip() == text                        # the star is not a letter
    first = row.index(text[0])
    star = first + len(NAMES[chosen]) + 1
    assert map_tiles(emu, RES_TITLE_ROW + 1, star, 1) == [STAR_TILE[chosen]]
    assert map_attr(emu, RES_TITLE_ROW + 1, star) == STAR_ATTR[chosen]
    assert map_attr(emu, RES_TITLE_ROW + 1, first) == TAB_ATTR[chosen]
    left, right = len(row) - len(row.lstrip()), len(row) - len(row.rstrip())
    assert left - right in (-1, 0), "centred"
    assert emu.read("wResultSavedDiff") == chosen
    assert emu.read("wResultSavedSong") == emu.song_index(song)


def test_retry_plays_the_same_chart(emu):
    set_difficulty(emu, HARD)
    start(emu, "TestDiff")
    emu.go_to(STATE_RESULTS)
    starts = emu.read("wSongStarts")
    emu.press("B")                                    # retry
    for _ in range(120):
        emu.run(1)
        if emu.read("wSongStarts") != starts:
            break
    assert emu.read("hGameState") == STATE_PLAY
    assert emu.read("wPlayDiff") == HARD
