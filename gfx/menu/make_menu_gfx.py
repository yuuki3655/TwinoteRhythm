#!/usr/bin/env python3
"""Generate the front-end graphics (title, song select, results, options).

Writes two files that are committed to the repository, because the Makefile
does not run this script:

    src/menu/menu_gfx.inc   constants (tile numbers, palettes, layout)
    src/menu/menu_gfx.asm   ROMX data (palettes, tiles, static screen maps)

Usage: python3 gfx/menu/make_menu_gfx.py [OUT_DIR] [--png DIR]
  --png DIR also writes preview PNGs of the static screens (needs Pillow).

VRAM layout ($8000 addressing, map $9800):
  bank 0 tiles $20-$5F  font, glyph in color 3 (tile number = ASCII code)
  bank 1 tiles $20-$5F  the same font, glyph in color 2
  bank 0 other tiles    logos, icons, frames, cursor sprite
  bank 1 tiles $80-     big rank letters (the title screen loads its logo
                        equalizer and mascot here instead)
Every font glyph has a color-1 drop shadow, so each BG palette gives two text
colors: color 3 (bank 0 font) and color 2 (bank 1 font).
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
args = [a for a in sys.argv[1:]]
PNG_DIR = None
if "--png" in args:
    i = args.index("--png")
    PNG_DIR = pathlib.Path(args[i + 1])
    del args[i:i + 2]
OUT_DIR = pathlib.Path(args[0]) if args else ROOT / "src" / "menu"

# The game's name, drawn as the big title logo. Rename it here and re-run.
GAME_NAME = "TWINOTE RHYTHM"
# Optional fixed logo layout: (line, scale) per line. A line too wide for its
# scale gets its letters packed closer. None = split GAME_NAME automatically.
GAME_LOGO = [("TWINOTE", 3), ("RHYTHM", 2)]

# Every front-end code file uses this section (FRAGMENT), so the code and
# its graphics end up in the same ROMX bank.
SECTION = 'SECTION FRAGMENT "Front end", ROMX'

# --- Colors (same family as the playfield) ------------------------------------
BG = "#161c44"       # screen background (navy)
DARK = "#0c0e22"     # shadows, outlines, bottom band
LINE = "#262e66"     # separators
WHITE = "#e8e8ff"
DIM = "#9aa2e0"
GOLD = "#f4cc2c"
GOLD_D = "#b4781c"
HILITE = "#3a2f8c"   # selected entry band
HSHADOW = "#1c1650"
LAVENDER = "#c4bcff"
GRAY = "#b8b8cc"
VIOLET = "#6c54ee"
PINK = "#ee4474"
ORANGE = "#f49c2c"
CYAN = "#2cc4ee"
GREEN = "#7cdc4c"

BG_PALETTES = [
    ("PAL_TEXT", [BG, DARK, DIM, WHITE]),            # white / dim text
    ("PAL_GOLD", [BG, DARK, GOLD_D, GOLD]),          # logos, score
    ("PAL_SEL", [HILITE, HSHADOW, LAVENDER, WHITE]), # selected entry
    ("PAL_GV", [BG, DARK, GRAY, VIOLET]),            # gray / violet
    ("PAL_PO", [BG, DARK, PINK, ORANGE]),            # pink / orange
    ("PAL_CG", [BG, DARK, CYAN, GREEN]),             # cyan / green
    ("PAL_BAND", [DARK, "#04050c", DIM, WHITE]),            # bottom hint band
    ("PAL_RANK", [BG, DARK, "#fff4b0", GOLD]),       # rank letter (set at run time)
]
PAL = {name: i for i, (name, _) in enumerate(BG_PALETTES)}

# Rank palettes for PAL_RANK: S A B C D
RANK_NAMES = "SABCD"
RANK_PALETTES = [
    [BG, DARK, "#fff4b0", GOLD],
    [BG, DARK, "#ffa4c0", PINK],
    [BG, DARK, "#b4a4ff", VIOLET],
    [BG, DARK, "#acf0ff", CYAN],
    [BG, DARK, "#e0e0f0", "#8c8ca8"],
]

OUTLINE = "#1a1030"   # mascot outline (as in the play screen's scene)
OBJ_PALETTES = [
    ("OPAL_CURSOR", ["#000000", DARK, GREEN, "#d4ffb4"]),
    ("OPAL_MASCOT", ["#000000", OUTLINE, "#ffe070", PINK]),
    ("OPAL_BEAT_ON", ["#000000", DARK, GOLD, "#fff4b0"]),   # calibration beat marker
    ("OPAL_BEAT_OFF", ["#000000", DARK, HILITE, VIOLET]),
]
OPAL = {name: i for i, (name, _) in enumerate(OBJ_PALETTES)}

# Song select record line (palette PAL_RANK on the bottom band, set at run
# time): color 0/1 band, color 2 = mark (FC / CLEAR / NEW), color 3 = rank.
RECORD_BAND = [DARK, "#04050c"]
RECORD_RANK_COLORS = [GOLD, PINK, VIOLET, CYAN, "#8c8ca8"]    # S A B C D
RECORD_MARK_COLORS = [GOLD, CYAN, PINK]                       # FC, CLEAR, NEW

BANK1 = 0x08


def rgb555(c: str) -> int:
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10


# --- Font: 7x7 glyphs in 8x8 cells, Press Start 2P style -------------------------
FONT = {
    " ": ["......."] * 7,
    "!": ["..##...", "..##...", "..##...", "..##...", "..##...", ".......", "..##..."],
    '"': ["##.##..", "##.##..", "#..#...", ".......", ".......", ".......", "......."],
    "#": [".##.##.", "#######", ".##.##.", ".##.##.", ".##.##.", "#######", ".##.##."],
    "$": ["..##...", ".######", "##.....", ".#####.", ".....##", "######.", "..##..."],
    "%": ["##...##", "##..##.", "...##..", "..##...", ".##....", "##..##.", "#...##."],
    "&": [".###...", "##.##..", "##.##..", ".###...", "##.####", "##..##.", ".###.##"],
    "'": ["..##...", "..##...", ".##....", ".......", ".......", ".......", "......."],
    "(": ["...##..", "..##...", ".##....", ".##....", ".##....", "..##...", "...##.."],
    ")": [".##....", "..##...", "...##..", "...##..", "...##..", "..##...", ".##...."],
    "*": [".......", ".##.##.", "..###..", "#######", "..###..", ".##.##.", "......."],
    "+": [".......", "..##...", "..##...", "######.", "..##...", "..##...", "......."],
    ",": [".......", ".......", ".......", ".......", "..##...", "..##...", ".##...."],
    "-": [".......", ".......", ".......", "######.", ".......", ".......", "......."],
    ".": [".......", ".......", ".......", ".......", ".......", "..##...", "..##..."],
    "/": [".....##", "....##.", "...##..", "..##...", ".##....", "##.....", "#......"],
    "0": ["..###..", ".#..##.", "##...##", "##...##", "##...##", ".##..#.", "..###.."],
    "1": ["..##...", ".###...", "..##...", "..##...", "..##...", "..##...", "######."],
    "2": [".#####.", "##...##", "....###", "..####.", ".####..", "###....", "#######"],
    "3": [".######", "....##.", "...##..", "..####.", ".....##", "##...##", ".#####."],
    "4": ["...###.", "..####.", ".##.##.", "##..##.", "#######", "....##.", "....##."],
    "5": ["######.", "##.....", "######.", ".....##", ".....##", "##...##", ".#####."],
    "6": ["..####.", ".##....", "##.....", "######.", "##...##", "##...##", ".#####."],
    "7": ["#######", "##...##", "....##.", "...##..", "..##...", "..##...", "..##..."],
    "8": [".####..", "##...#.", "###..#.", ".####..", "#..####", "#....##", ".#####."],
    "9": [".#####.", "##...##", "##...##", ".######", ".....##", "....##.", ".####.."],
    ":": [".......", "..##...", "..##...", ".......", "..##...", "..##...", "......."],
    ";": [".......", "..##...", "..##...", ".......", "..##...", "..##...", ".##...."],
    "<": ["....##.", "...##..", "..##...", ".##....", "..##...", "...##..", "....##."],
    "=": [".......", ".......", "######.", ".......", "######.", ".......", "......."],
    ">": [".##....", "..##...", "...##..", "....##.", "...##..", "..##...", ".##...."],
    "?": [".#####.", "##...##", ".....##", "...###.", "..##...", ".......", "..##..."],
    "@": [".#####.", "##...##", "##.####", "##.####", "##.####", "##.....", ".#####."],
    "A": ["..###..", ".##.##.", "##...##", "##...##", "#######", "##...##", "##...##"],
    "B": ["######.", "##...##", "##...##", "######.", "##...##", "##...##", "######."],
    "C": ["..####.", ".##..##", "##.....", "##.....", "##.....", ".##..##", "..####."],
    "D": ["#####..", "##..##.", "##...##", "##...##", "##...##", "##..##.", "#####.."],
    "E": ["#######", "##.....", "##.....", "######.", "##.....", "##.....", "#######"],
    "F": ["#######", "##.....", "##.....", "######.", "##.....", "##.....", "##....."],
    "G": ["..#####", ".##....", "##.....", "##..###", "##...##", ".##..##", "..#####"],
    "H": ["##...##", "##...##", "##...##", "#######", "##...##", "##...##", "##...##"],
    "I": [".######", "...##..", "...##..", "...##..", "...##..", "...##..", ".######"],
    "J": ["...####", ".....##", ".....##", ".....##", "##...##", "##...##", ".#####."],
    "K": ["##...##", "##..##.", "##.##..", "####...", "#####..", "##.###.", "##..###"],
    "L": [".##....", ".##....", ".##....", ".##....", ".##....", ".##....", ".######"],
    "M": ["##...##", "###.###", "#######", "#######", "##.#.##", "##...##", "##...##"],
    "N": ["##...##", "###..##", "####.##", "#######", "##.####", "##..###", "##...##"],
    "O": [".#####.", "##...##", "##...##", "##...##", "##...##", "##...##", ".#####."],
    "P": ["######.", "##...##", "##...##", "##...##", "######.", "##.....", "##....."],
    "Q": [".#####.", "##...##", "##...##", "##...##", "##.####", "##..##.", ".####.#"],
    "R": ["######.", "##...##", "##...##", "##..###", "#####..", "##.###.", "##..###"],
    "S": [".####..", "##..##.", "##.....", ".#####.", ".....##", "##...##", ".#####."],
    "T": ["######.", "..##...", "..##...", "..##...", "..##...", "..##...", "..##..."],
    "U": ["##...##", "##...##", "##...##", "##...##", "##...##", "##...##", ".#####."],
    "V": ["##...##", "##...##", "##...##", "###.###", ".#####.", "..###..", "...#..."],
    "W": ["##...##", "##...##", "##.#.##", "#######", "#######", "###.###", "##...##"],
    "X": ["##...##", "###.###", ".#####.", "..###..", ".#####.", "###.###", "##...##"],
    "Y": [".##..##", ".##..##", ".##..##", "..####.", "...##..", "...##..", "...##.."],
    "Z": ["#######", "....###", "...###.", "..###..", ".###...", "###....", "#######"],
    "[": [".####..", ".##....", ".##....", ".##....", ".##....", ".##....", ".####.."],
    "\\": ["##.....", ".##....", "..##...", "...##..", "....##.", ".....##", "......#"],
    "]": [".####..", "...##..", "...##..", "...##..", "...##..", "...##..", ".####.."],
    "^": ["..##...", ".####..", "##..##.", ".......", ".......", ".......", "......."],
    "_": [".......", ".......", ".......", ".......", ".......", ".......", "#######"],
}
assert all(len(g) == 7 and all(len(r) == 7 for r in g) for g in FONT.values()), "bad glyph"
assert len(FONT) == 64

# Extra 7x7 symbols (not ASCII)
SYMBOLS = {
    "UP": ["...#...", "..###..", ".#####.", "#######", "..###..", "..###..", "......."],
    "DOWN": [".......", "..###..", "..###..", "#######", ".#####.", "..###..", "...#..."],
    "STAR": ["...#...", "..###..", "#######", ".#####.", "..###..", ".##.##.", ".#...#."],  # song level
}


def glyph_rows(ch):
    return SYMBOLS[ch] if ch in SYMBOLS else FONT[ch]


# --- Canvas / tiles -------------------------------------------------------------
class Canvas:
    def __init__(self, w, h, fill=0):
        self.w, self.h = w, h
        self.px = [[fill] * w for _ in range(h)]

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < self.w and 0 <= y < self.h else None

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c

    def rect(self, x, y, w, h, c):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.set(i, j, c)

    def glyph(self, ch, x, y, c, sx=1, sy=1, shadow=None):
        g = glyph_rows(ch)
        if shadow is not None:
            for j, row in enumerate(g):
                for i, v in enumerate(row):
                    if v == "#":
                        self.rect(x + i * sx + 1, y + j * sy + 1, sx, sy, shadow)
        for j, row in enumerate(g):
            for i, v in enumerate(row):
                if v == "#":
                    self.rect(x + i * sx, y + j * sy, sx, sy, c)

    def text(self, s, x, y, c, sx=1, sy=1, shadow=None, adv=None):
        adv = adv or 8 * sx
        for k, ch in enumerate(s):
            self.glyph(ch, x + k * adv, y, c, sx, sy, shadow)

    def outline(self, c, inside):
        """Pixels next to (8-neighbourhood) any pixel in `inside` become c."""
        src = [row[:] for row in self.px]
        for y in range(self.h):
            for x in range(self.w):
                if src[y][x] in inside:
                    continue
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if 0 <= x + dx < self.w and 0 <= y + dy < self.h and src[y + dy][x + dx] in inside:
                            self.px[y][x] = c

    def tile(self, tx, ty):
        return tuple(tuple(self.px[ty * 8 + j][tx * 8:tx * 8 + 8]) for j in range(8))


def encode(tile):
    out = []
    for row in tile:
        p0 = p1 = 0
        for i, v in enumerate(row):
            p0 |= (v & 1) << (7 - i)
            p1 |= (v >> 1 & 1) << (7 - i)
        out += [p0, p1]
    return out


class TileSet:
    def __init__(self, first, limit):
        self.first, self.limit = first, limit
        self.tiles = []
        self.index = {}

    def add(self, tile, unique=False):
        if unique or tile not in self.index:
            n = self.first + len(self.tiles)
            if n >= self.limit:
                raise SystemExit(f"make_menu_gfx: out of tiles in {self.first:#x}-{self.limit:#x}")
            self.index.setdefault(tile, n)
            self.tiles.append(tile)
            return n
        return self.index[tile]


def font_tile(ch, color):
    cv = Canvas(8, 8, 0)
    cv.glyph(ch, 0, 0, color, shadow=1)
    return cv.tile(0, 0)


# bank 0: tiles 0-$1F misc, $20-$5F font (color 3), $60-$FF logos/icons
# bank 1: $20-$5F font (color 2), $80-$FF rank letters
MISC = TileSet(0, 0x20)
TS0 = TileSet(0x60, 0x100)
TS1 = TileSet(0x80, 0x100)

EMPTY = tuple(tuple([0] * 8) for _ in range(8))
T_BLANK = MISC.add(EMPTY)                   # 0: background color
T_SOLID1 = MISC.add(tuple(tuple([1] * 8) for _ in range(8)))  # 1: color 1 everywhere

# separator line (color 2 line in the middle of the tile)
cv = Canvas(8, 8, 0)
cv.rect(0, 3, 8, 1, 2)
cv.rect(0, 4, 8, 1, 1)
T_SEP = MISC.add(cv.tile(0, 0))

symbol_tiles = {}
for name in SYMBOLS:
    symbol_tiles[name] = MISC.add(font_tile(name, 3))
T_LEVEL2 = MISC.add(font_tile("STAR", 2))   # the level star in color 2 (HARD: pink)

# cursor sprite: a right arrow like the playfield's Left/Right notes
cur = Canvas(8, 8, 0)
arrow = ["...#...", "...##..", "######.", "#######", "######.", "...##..", "...#..."]
for j, row in enumerate(arrow):
    for i, v in enumerate(row):
        if v == "#":
            cur.set(i, j, 2)
cur.set(0, 2, 3)
cur.set(1, 2, 3)
cur.set(2, 2, 3)
cur.set(3, 1, 3)
cur.outline(1, (2, 3))
T_CURSOR = MISC.add(cur.tile(0, 0))

# background stars for the title screen
cv = Canvas(8, 8, 0)
cv.set(3, 3, 2)
T_STAR1 = MISC.add(cv.tile(0, 0))
cv = Canvas(8, 8, 0)
cv.set(4, 2, 2)
cv.set(3, 3, 2)
cv.set(4, 3, 3)
cv.set(5, 3, 2)
cv.set(4, 4, 2)
T_STAR2 = MISC.add(cv.tile(0, 0))

font0 = [encode(font_tile(chr(c), 3)) for c in range(0x20, 0x60)]
font1 = [encode(font_tile(chr(c), 2)) for c in range(0x20, 0x60)]


# --- Lane icons: the seven note shapes in lane colors -------------------------------
def icon(kind, color):
    cv = Canvas(8, 8, 0)
    if kind == "pill":
        rows = ["........", "........", ".######.", "########", "########", ".######.", "........", "........"]
    elif kind == "round":
        rows = ["..####..", ".######.", "########", "########", "########", "########", ".######.", "..####.."]
    elif kind == "up":
        rows = ["...##...", "..####..", ".######.", "########", "..####..", "..####..", "..####..", "........"]
    elif kind == "down":
        rows = ["........", "..####..", "..####..", "..####..", "########", ".######.", "..####..", "...##..."]
    elif kind == "left":
        rows = ["...#....", "..##....", ".#######", "########", "########", ".#######", "..##....", "...#...."]
    elif kind == "right":
        rows = ["....#...", "....##..", "#######.", "########", "########", "#######.", "....##..", "...#...."]
    for j, row in enumerate(rows):
        for i, v in enumerate(row):
            if v == "#":
                cv.set(i, j, color)
    # dark rim on the lower right edge for depth
    for j in range(8):
        for i in range(8):
            if cv.get(i, j) == color and (cv.get(i + 1, j) == 0 or cv.get(i, j + 1) == 0) \
                    and (i >= 4 or j >= 5):
                cv.set(i, j, 1)
    return cv.tile(0, 0)


# (kind, palette, color index)
ICONS = [
    ("pill", "PAL_GV", 2), ("pill", "PAL_GV", 2), ("round", "PAL_GV", 3), ("round", "PAL_PO", 2),
    ("up", "PAL_PO", 3), ("down", "PAL_CG", 2), ("left", "PAL_CG", 3), ("right", "PAL_CG", 3),
]
icon_cells = [(TS0.add(icon(k, c)), PAL[p]) for k, p, c in ICONS]


# --- Screens (20x18 cells of (tile, attr)) --------------------------------------------
class Screen:
    def __init__(self):
        self.cells = [[(T_BLANK, PAL["PAL_TEXT"]) for _ in range(20)] for _ in range(18)]

    def put(self, col, row, tile, attr):
        self.cells[row][col] = (tile, attr)

    def text(self, col, row, s, pal="PAL_TEXT", color=3):
        for k, ch in enumerate(s):
            attr = PAL[pal] | (0 if color == 3 else BANK1)
            self.put(col + k, row, ord(ch), attr)

    def fill(self, col, row, w, h, tile, attr):
        for r in range(row, row + h):
            for c in range(col, col + w):
                self.put(c, r, tile, attr)

    def canvas(self, col, row, cv, pal, ts=TS0, bank=0):
        for ty in range(cv.h // 8):
            for tx in range(cv.w // 8):
                t = cv.tile(tx, ty)
                n = T_BLANK if t == EMPTY else ts.add(t)
                self.put(col + tx, row + ty, n, PAL[pal] | (bank if n != T_BLANK else 0))

    def tiles(self):
        return [t for row in self.cells for t, _ in row]

    def attrs(self):
        return [a for row in self.cells for _, a in row]


def logo(text, width_tiles):
    """Tall gold title: glyphs scaled 1x2, gold body with a lighter top,
    dark outline (color 1) and drop shadow."""
    w = width_tiles * 8
    cv = Canvas(w, 16, 0)
    adv = 8
    x0 = (w - len(text) * adv) // 2 + 1
    for k, ch in enumerate(text):
        g = glyph_rows(ch)
        for j, row in enumerate(g):
            for i, v in enumerate(row):
                if v == "#":
                    c = 3 if j < 4 else 2
                    cv.rect(x0 + k * adv + i, 1 + j * 2, 1, 2, c)
    cv.outline(1, (2, 3))
    return cv


def frame_hline(scr, row, col0=0, col1=20):
    scr.fill(col0, row, col1 - col0, 1, T_SEP, PAL["PAL_TEXT"])


consts = {}

# ---- Song select ----
MENU_LIST_ROW = 5       # first list row
MENU_VISIBLE = 5        # entries on screen (2 rows each)
MENU_TITLE_COL = 2
MENU_INFO_COL = 3       # "BPM nnn" (cols 3-9)
MENU_LEVEL_COL = 11     # star (bank 0 tile) + level, 1-2 digits (cols 11-13)
MENU_LEN_COL = 14       # " m:ss" / "mm:ss" right part, 5 chars (cols 14-18)
MENU_ARROW_COL = 18
MENU_TABS_ROW = 3       # "EASY  NORMAL  HARD" (cols 1-4, 7-12, 15-18)
MENU_TAB_COLS = (1, 7, 15)
MENU_ARROW_UP_ROW = MENU_LIST_ROW - 1
MENU_ARROW_DOWN_ROW = MENU_LIST_ROW + 2 * MENU_VISIBLE

menu = Screen()
menu.canvas(0, 1, logo("SONG SELECT", 20), "PAL_GOLD")
# row 3 (MENU_TABS_ROW): difficulty tabs, built at run time
frame_hline(menu, MENU_ARROW_UP_ROW)
frame_hline(menu, MENU_ARROW_DOWN_ROW)
# bottom band (rows 16-17): row 16 = best result of the selected song
# (built at run time), row 17 = hint
MENU_RECORD_ROW = 16
MENU_REC_LABEL_COL = 1      # "HI" / "NEW"
MENU_REC_SCORE_COL = 4      # 8 digits
MENU_REC_RANK_COL = 13
MENU_REC_MARK_COL = 15      # "FC" / "CLEAR"
menu.fill(0, 16, 20, 2, T_BLANK, PAL["PAL_BAND"])
menu.text(1, 17, "A", "PAL_PO", color=2)
menu.text(2, 17, ":PLAY", "PAL_BAND")
menu.text(8, 17, "B", "PAL_GV", color=3)
menu.text(9, 17, ":TITLE", "PAL_BAND")
menu.put(16, 17, symbol_tiles["UP"], PAL["PAL_BAND"])
menu.put(17, 17, symbol_tiles["DOWN"], PAL["PAL_BAND"])

# ---- Results ----
RES_TITLE_ROW = 4
RES_SCORE_ROW = 6
RES_JUDGE_ROW = 8       # Great, Good, Bad, Miss on rows 8-11
RES_COMBO_ROW = 13
RES_HOLDS_ROW = 14
RES_VALUE_END = 13      # values are right-aligned, last digit in this column
RES_SCORE_END = 14      # 8 score digits end here
RES_RANK_COL = 15
RES_RANK_ROW = 8        # 4x4 tiles: rows 8-11
RES_FC_ROW = 12         # "FULL" / "COMBO" under the rank (rows 12-13)

res = Screen()
res.canvas(0, 1, logo("RESULTS", 20), "PAL_GOLD")
frame_hline(res, 3)
frame_hline(res, 15)
res.text(1, RES_SCORE_ROW, "SCORE", "PAL_TEXT", color=2)
res.text(1, RES_JUDGE_ROW + 0, "GREAT", "PAL_GOLD", color=3)
res.text(1, RES_JUDGE_ROW + 1, "GOOD", "PAL_CG", color=3)
res.text(1, RES_JUDGE_ROW + 2, "BAD", "PAL_PO", color=3)
res.text(1, RES_JUDGE_ROW + 3, "MISS", "PAL_PO", color=2)
res.text(1, RES_COMBO_ROW, "MAX COMBO", "PAL_TEXT", color=2)
res.text(1, RES_HOLDS_ROW, "HOLDS", "PAL_TEXT", color=2)
res.text(RES_RANK_COL, RES_RANK_ROW - 1, "RANK", "PAL_TEXT", color=2)
res.fill(0, 16, 20, 2, T_BLANK, PAL["PAL_BAND"])
res.text(1, 16, "A", "PAL_PO", color=2)
res.text(2, 16, ":SONGS", "PAL_BAND")
res.text(11, 16, "B", "PAL_GV", color=3)
res.text(12, 16, ":RETRY", "PAL_BAND")

# big rank letters: 4x4 tiles each, glyph scaled 4x with a light top
# highlight (color 2), body color 3, outline + shadow color 1. Bank 1.
rank_tiles = []
for ch in RANK_NAMES:
    cv = Canvas(32, 32, 0)
    g = glyph_rows(ch)
    for j, row in enumerate(g):
        for i, v in enumerate(row):
            if v == "#":
                cv.rect(2 + i * 4, 2 + j * 4, 4, 4, 3)
    # highlight: top pixel row of each filled block that has nothing above it
    for y in range(32):
        for x in range(32):
            if cv.get(x, y) == 3 and cv.get(x, y - 1) == 0:
                cv.set(x, y, 2)
    # drop shadow then outline
    sh = Canvas(32, 32, 0)
    for y in range(32):
        for x in range(32):
            if cv.get(x, y) in (2, 3):
                sh.set(x + 1, y + 1, 1)
                sh.set(x + 2, y + 2, 1)
    cv.outline(1, (2, 3))
    for y in range(32):
        for x in range(32):
            if cv.get(x, y) == 0 and sh.get(x, y) == 1:
                cv.set(x, y, 1)
    rank_tiles.append([TS1.add(cv.tile(tx, ty), unique=True) for ty in range(4) for tx in range(4)])


# ---- Beat marker (options: calibration), 16x16 sprite from 2 tiles + X flip ----
cv = Canvas(16, 16, 0)
for y in range(16):
    for x in range(16):
        dx, dy = x - 7.5, y - 7.5
        if dx * dx + dy * dy <= 6.6 * 6.6:
            cv.set(x, y, 2)
for y in range(16):
    for x in range(16):
        dx, dy = x - 5.5, y - 5.5
        if cv.get(x, y) == 2 and dx * dx + dy * dy <= 2.2 * 2.2:
            cv.set(x, y, 3)
mirror = [row[:] for row in cv.px]
for y in range(16):
    for x in range(8, 16):
        cv.px[y][x] = mirror[y][15 - x]      # symmetric: right half = flipped left
cv.outline(1, (2, 3))
T_BEAT_TOP = TS0.add(cv.tile(0, 0), unique=True)
T_BEAT_BOTTOM = TS0.add(cv.tile(0, 1), unique=True)


# ---- Title screen ----
# Bank 1 tiles from $80: the big logo and the mascot sprite (the rank letters
# are not needed there).
TT = TileSet(0x80, 0x100)


def big_logo_lines(name, max_w=152):
    """Split the name into at most 2 lines and pick a scale (3 or 2) per line."""
    def width(s, sc):
        return len(s) * 8 * sc
    for sc in (3, 2):
        if width(name, sc) <= max_w:
            return [(name, sc)]
    lines, cur = [], ""
    for w in name.split():
        cand = (cur + " " + w).strip()
        if not cur or width(cand, 3) <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    out = []
    for line in lines:
        sc = 3 if width(line, 3) <= max_w else 2
        if width(line, sc) > max_w + 8:
            raise SystemExit(f"make_menu_gfx: game name line {line!r} is too long")
        out.append((line, sc))
    if len(out) > 2:
        raise SystemExit("make_menu_gfx: game name needs more than 2 lines")
    return out


def big_logo(text, sc):
    """One logo line, 160x24 px: glyphs scaled sc times, light top (color 3),
    darker body (color 2), dark outline and drop shadow (color 1)."""
    cv = Canvas(160, 24, 0)
    adv = 8 * sc
    if len(text) > 1 and len(text) * adv - sc > 156:     # pack the letters closer
        adv = (156 - 7 * sc) // (len(text) - 1)
        if adv < 7 * sc + 1:
            raise SystemExit(f"make_menu_gfx: logo line {text!r} does not fit")
    x0 = (160 - ((len(text) - 1) * adv + 7 * sc)) // 2
    y0 = (24 - 7 * sc) // 2 - 1
    for k, ch in enumerate(text):
        for j, row in enumerate(glyph_rows(ch)):
            for i, v in enumerate(row):
                if v == "#":
                    cv.rect(x0 + k * adv + i * sc, y0 + j * sc, sc, sc, 3 if j < 3 else 2)
    # shine: the top pixel row of every block with nothing above is color 3
    body = [row[:] for row in cv.px]
    shadow = Canvas(160, 24, 0)
    for y in range(24):
        for x in range(160):
            if body[y][x]:
                shadow.set(x + 1, y + 2, 1)
    cv.outline(1, (2, 3))
    for y in range(24):
        for x in range(160):
            if cv.px[y][x] == 0 and shadow.px[y][x]:
                cv.px[y][x] = 1
    return cv


TITLE_LOGO_ROW = 1
TITLE_LOGO_PALS = ["PAL_GOLD", "PAL_PO"]
TITLE_EQ_ROW = 7            # equalizer bars: rows 7-9, all 20 columns
TITLE_EQ_ROWS = 3
TITLE_TRACK_ROW = 10        # ground line the bars and the mascot stand on
TITLE_PLAY_ROW = 12
TITLE_OPTIONS_ROW = 14
TITLE_ITEM_COL = 7
TITLE_HILITE_COL = 4        # highlight band cols 4-15
TITLE_HILITE_W = 12

title = Screen()
logo_lines = GAME_LOGO or big_logo_lines(GAME_NAME)
row = TITLE_LOGO_ROW + (3 if len(logo_lines) == 1 else 0) // 2
for n, (line, sc) in enumerate(logo_lines):
    title.canvas(0, row + 3 * n, big_logo(line, sc), TITLE_LOGO_PALS[n % 2], ts=TT, bank=BANK1)
# stars
for c, r, t in [(1, 0, T_STAR1), (6, 0, T_STAR2), (12, 0, T_STAR1), (17, 0, T_STAR1),
                (19, 2, T_STAR2), (0, 4, T_STAR1), (1, 12, T_STAR1), (17, 13, T_STAR2),
                (2, 15, T_STAR2), (14, 15, T_STAR1), (8, 0, T_STAR1)]:
    if title.cells[r][c][0] == T_BLANK:
        title.put(c, r, t, PAL["PAL_TEXT"])
cv = Canvas(8, 8, 0)                        # ground: a line at the top of its row
cv.rect(0, 0, 8, 1, 2)
cv.rect(0, 1, 8, 1, 1)
title.fill(0, TITLE_TRACK_ROW, 20, 1, TT.add(cv.tile(0, 0)), PAL["PAL_TEXT"] | BANK1)
title.text(TITLE_ITEM_COL, TITLE_PLAY_ROW, "PLAY")
title.text(TITLE_ITEM_COL, TITLE_OPTIONS_ROW, "OPTIONS")
title.fill(0, 16, 20, 2, T_BLANK, PAL["PAL_BAND"])
title.text(2, 16, "A", "PAL_PO", color=2)
title.text(3, 16, ":OK", "PAL_BAND")
title.put(9, 16, symbol_tiles["UP"], PAL["PAL_BAND"])
title.put(10, 16, symbol_tiles["DOWN"], PAL["PAL_BAND"])
title.text(11, 16, ":SELECT", "PAL_BAND")

# Mascot (as in the play screen's scene, 12 x 11): o outline,
# ; body, e eye, m mouth, at x 2-13 of a 16 x 16 block; the right half is the
# left half X-flipped.
MASCOT = [
    "....oooo....",
    "..oo;;;;oo..",
    ".o;;;;;;;;o.",
    ".o;;e;;e;;o.",
    "o;;;e;;e;;;o",
    "o;;;;;;;;;;o",
    "o;;;;mm;;;;o",
    ".o;;;;;;;;o.",
    "..oo;;;;oo..",
    "....oooo....",
    "...oo..oo...",
]


def mascot_block(blink=False, arms=False):
    cvm = Canvas(16, 16, 0)
    for y, r in enumerate(MASCOT):
        for x, ch in enumerate(r):
            v = {"o": 1, ";": 2, "e": 1, "m": 3}.get(ch, 0)
            if blink and ch == "e":
                v = 2
            cvm.set(x + 2, y + 5, v)
    if blink:
        for x in range(4, 8):
            cvm.set(x + 2, 4 + 5, 1)
    if arms:
        for side in (0, 1):
            for x, y in [(1, 2), (1, 3), (1, 4)]:
                cvm.set(x if side == 0 else 15 - x, y + 5, 1)
            for x, y in [(0, 0), (1, 0), (0, 1), (1, 1)]:
                cvm.set(x if side == 0 else 15 - x, y + 5, 2)
    return cvm


mascot_tops = [TT.add(mascot_block(b, a).tile(0, 0), unique=True)
               for a, b in ((False, False), (False, True), (True, False))]
T_MASCOT_BOTTOM = TT.add(mascot_block().tile(0, 1), unique=True)
assert mascot_tops == list(range(mascot_tops[0], mascot_tops[0] + 3))

# Equalizer bars, as in the play screen's scene (gfx/scene/make_scene_gfx.py):
# 6 px wide, heights 2/4/6/8 with a light top row, plus a full bar without it
# (under another one). Colors 1 body, 2 light top.
eq_tiles = []
for h in (2, 4, 6, 8):
    cv = Canvas(8, 8, 0)
    cv.rect(1, 8 - h, 6, h, 1)
    cv.rect(1, 8 - h, 6, 1, 2)
    eq_tiles.append(TT.add(cv.tile(0, 0), unique=True))
cv = Canvas(8, 8, 0)
cv.rect(1, 0, 6, 8, 1)
eq_tiles.append(TT.add(cv.tile(0, 0), unique=True))
assert eq_tiles == list(range(eq_tiles[0], eq_tiles[0] + 5))

# Their colors take three BG palettes the title doesn't use (the other screens
# load their own again): SELECT / START, B and A, the columns split 4:2:2 as
# the scene's bars are.
TITLE_EQ_PALS = [
    ("PAL_GV", 10, [BG, "#9a9ab4", "#f4f4ff", WHITE]),
    ("PAL_CG", 5, [BG, VIOLET, "#b4a4ff", WHITE]),
    ("PAL_RANK", 5, [BG, PINK, "#ffa4c0", WHITE]),
]
assert sum(n for _, n, _ in TITLE_EQ_PALS) == 20
title_eq_attrs = [PAL[p] | BANK1 for p, n, _ in TITLE_EQ_PALS for _ in range(n)]
used = {a & 7 for a in title.attrs()}
assert not used & {PAL[p] for p, _, _ in TITLE_EQ_PALS}, "the title uses an equalizer palette"


# ---- Options ----
OPT_OFFSET_ROW = 5          # value row; the ms line is the row below
OPT_SPEED_ROW = 8
OPT_CAL_ROW = 10
OPT_BACK_ROW = 12
OPT_STATUS_ROW = 14
OPT_LABEL_COL = 2
OPT_LT_COL = 12             # "<"
OPT_VALUE_END = 15          # numbers end here (right-aligned)
OPT_UNIT_COL = 16           # "F" / "MS"
OPT_GT_COL = 18             # ">"
OPT_MARKER_COL = 17         # 16x16 beat marker sprite: cols 17-18, rows 13-14

opts = Screen()
opts.canvas(0, 1, logo("OPTIONS", 20), "PAL_GOLD")
for k, (t, pal) in enumerate(icon_cells):
    opts.put(3 + 2 * k, 3, t, pal)
opts.fill(0, 16, 20, 2, T_BLANK, PAL["PAL_BAND"])


# --- Output ----------------------------------------------------------------------------
def db_lines(data, per=16):
    return [
        "    db " + ", ".join(f"${b:02X}" for b in data[i:i + per])
        for i in range(0, len(data), per)
    ]


def dw_lines(data, per=8):
    return [
        "    dw " + ", ".join(f"${w:04X}" for w in data[i:i + per])
        for i in range(0, len(data), per)
    ]


inc = [
    "; Generated by gfx/menu/make_menu_gfx.py. Do not edit.",
    "IF !DEF(MENU_GFX_INC)",
    "DEF MENU_GFX_INC EQU 1",
    "",
]
for i, (name, _) in enumerate(BG_PALETTES):
    inc.append(f"DEF {name} EQU {i}")
for i, (name, _) in enumerate(OBJ_PALETTES):
    inc.append(f"DEF {name} EQU {i}")
inc += [
    f"DEF ATTR_BANK1 EQU ${BANK1:02X}",
    f"DEF T_BLANK EQU {T_BLANK}",
    f"DEF T_SEP EQU {T_SEP}",
    f"DEF T_CURSOR EQU {T_CURSOR}",
    f"DEF T_ARROW_UP EQU {symbol_tiles['UP']}",
    f"DEF T_ARROW_DOWN EQU {symbol_tiles['DOWN']}",
    f"DEF T_LEVEL EQU {symbol_tiles['STAR']}             ; bank 0: song select level star",
    f"DEF T_LEVEL2 EQU {T_LEVEL2}            ; bank 0: the same in color 2",
    f"DEF MISC_TILE_COUNT EQU {len(MISC.tiles)}",
    f"DEF TS0_FIRST EQU ${TS0.first:02X}",
    f"DEF TS0_COUNT EQU {len(TS0.tiles)}",
    f"DEF TS1_FIRST EQU ${TS1.first:02X}",
    f"DEF TS1_COUNT EQU {len(TS1.tiles)}",
    f"DEF RANK_COUNT EQU {len(RANK_NAMES)}",
    f"DEF OBJ_PAL_COUNT EQU {len(OBJ_PALETTES)}",
    f"DEF T_STAR1 EQU {T_STAR1}",
    f"DEF T_STAR2 EQU {T_STAR2}",
    f"DEF T_BEAT_TOP EQU ${T_BEAT_TOP:02X}       ; bank 0, 16x16 with X flip",
    f"DEF T_BEAT_BOTTOM EQU ${T_BEAT_BOTTOM:02X}",
    f"DEF TT_FIRST EQU ${TT.first:02X}            ; title tiles, bank 1",
    f"DEF TT_COUNT EQU {len(TT.tiles)}",
    f"DEF T_MASCOT_TOP EQU ${mascot_tops[0]:02X}        ; bank 1; + 1 blink, + 2 arms up",
    f"DEF T_MASCOT_BOTTOM EQU ${T_MASCOT_BOTTOM:02X}",
    f"DEF T_EQ_2 EQU ${eq_tiles[0]:02X}               ; bank 1; bar heights 2, 4, 6, 8 px",
    f"DEF T_EQ_FULL EQU ${eq_tiles[4]:02X}            ; 8 px without the light top row",
    f"DEF TITLE_EQ_PAL_COUNT EQU {len(TITLE_EQ_PALS)}",
    "",
    f"DEF TITLE_EQ_ROW EQU {TITLE_EQ_ROW}",
    f"DEF TITLE_EQ_ROWS EQU {TITLE_EQ_ROWS}",
    f"DEF TITLE_TRACK_ROW EQU {TITLE_TRACK_ROW}",
    f"DEF TITLE_PLAY_ROW EQU {TITLE_PLAY_ROW}",
    f"DEF TITLE_OPTIONS_ROW EQU {TITLE_OPTIONS_ROW}",
    f"DEF TITLE_ITEM_COL EQU {TITLE_ITEM_COL}",
    f"DEF TITLE_HILITE_COL EQU {TITLE_HILITE_COL}",
    f"DEF TITLE_HILITE_W EQU {TITLE_HILITE_W}",
    "",
    f"DEF OPT_OFFSET_ROW EQU {OPT_OFFSET_ROW}",
    f"DEF OPT_SPEED_ROW EQU {OPT_SPEED_ROW}",
    f"DEF OPT_CAL_ROW EQU {OPT_CAL_ROW}",
    f"DEF OPT_BACK_ROW EQU {OPT_BACK_ROW}",
    f"DEF OPT_STATUS_ROW EQU {OPT_STATUS_ROW}",
    f"DEF OPT_LABEL_COL EQU {OPT_LABEL_COL}",
    f"DEF OPT_LT_COL EQU {OPT_LT_COL}",
    f"DEF OPT_VALUE_END EQU {OPT_VALUE_END}",
    f"DEF OPT_UNIT_COL EQU {OPT_UNIT_COL}",
    f"DEF OPT_GT_COL EQU {OPT_GT_COL}",
    f"DEF OPT_MARKER_COL EQU {OPT_MARKER_COL}",
    "",
    f"DEF MENU_RECORD_ROW EQU {MENU_RECORD_ROW}",
    f"DEF MENU_REC_LABEL_COL EQU {MENU_REC_LABEL_COL}",
    f"DEF MENU_REC_SCORE_COL EQU {MENU_REC_SCORE_COL}",
    f"DEF MENU_REC_RANK_COL EQU {MENU_REC_RANK_COL}",
    f"DEF MENU_REC_MARK_COL EQU {MENU_REC_MARK_COL}",
    "",
    f"DEF MENU_LIST_ROW EQU {MENU_LIST_ROW}",
    f"DEF MENU_VISIBLE EQU {MENU_VISIBLE}",
    f"DEF MENU_TITLE_COL EQU {MENU_TITLE_COL}",
    f"DEF MENU_INFO_COL EQU {MENU_INFO_COL}",
    f"DEF MENU_LEVEL_COL EQU {MENU_LEVEL_COL}",
    f"DEF MENU_LEN_COL EQU {MENU_LEN_COL}",
    f"DEF MENU_ARROW_COL EQU {MENU_ARROW_COL}",
    f"DEF MENU_TABS_ROW EQU {MENU_TABS_ROW}",
    f"DEF MENU_TAB_EASY_COL EQU {MENU_TAB_COLS[0]}",
    f"DEF MENU_TAB_NORMAL_COL EQU {MENU_TAB_COLS[1]}",
    f"DEF MENU_TAB_HARD_COL EQU {MENU_TAB_COLS[2]}",
    f"DEF MENU_ARROW_UP_ROW EQU {MENU_ARROW_UP_ROW}",
    f"DEF MENU_ARROW_DOWN_ROW EQU {MENU_ARROW_DOWN_ROW}",
    "",
    f"DEF RES_TITLE_ROW EQU {RES_TITLE_ROW}",
    f"DEF RES_SCORE_ROW EQU {RES_SCORE_ROW}",
    f"DEF RES_JUDGE_ROW EQU {RES_JUDGE_ROW}",
    f"DEF RES_COMBO_ROW EQU {RES_COMBO_ROW}",
    f"DEF RES_HOLDS_ROW EQU {RES_HOLDS_ROW}",
    f"DEF RES_VALUE_END EQU {RES_VALUE_END}",
    f"DEF RES_SCORE_END EQU {RES_SCORE_END}",
    f"DEF RES_RANK_COL EQU {RES_RANK_COL}",
    f"DEF RES_RANK_ROW EQU {RES_RANK_ROW}",
    f"DEF RES_FC_ROW EQU {RES_FC_ROW}",
    "",
    "ENDC",
]

asm = [
    "; Generated by gfx/menu/make_menu_gfx.py. Do not edit.",
    "",
    SECTION,
    "",
    "MenuBGPalettes::",
]
for name, cols in BG_PALETTES:
    asm += dw_lines([rgb555(c) for c in cols])
asm += ["MenuOBJPalettes::"]
for name, cols in OBJ_PALETTES:
    asm += dw_lines([rgb555(c) for c in cols])
asm += ["MenuRankPalettes::  ; S A B C D, 8 bytes each"]
for cols in RANK_PALETTES:
    asm += dw_lines([rgb555(c) for c in cols])
asm += ["MenuRecordBand::    ; record palette colors 0-1 (song select band)"]
asm += dw_lines([rgb555(c) for c in RECORD_BAND])
asm += ["MenuRecordRankColors:: ; color 3 per rank S A B C D"]
asm += dw_lines([rgb555(c) for c in RECORD_RANK_COLORS])
asm += ["MenuRecordMarkColors:: ; color 2: FC, CLEAR, NEW"]
asm += dw_lines([rgb555(c) for c in RECORD_MARK_COLORS])
asm += ["", "MenuMiscTiles::     ; bank 0 tiles 0-"]
for t in MISC.tiles:
    asm += db_lines(encode(t))
asm += [".end::", "", "MenuFont0::         ; bank 0 tiles $20-$5F (glyph color 3)"]
for t in font0:
    asm += db_lines(t)
asm += [".end::", "", "MenuFont1::         ; bank 1 tiles $20-$5F (glyph color 2)"]
for t in font1:
    asm += db_lines(t)
asm += [".end::", "", "MenuTiles0::        ; bank 0 tiles from TS0_FIRST"]
for t in TS0.tiles:
    asm += db_lines(encode(t))
asm += [".end::", "", "MenuTiles1::        ; bank 1 tiles from TS1_FIRST (rank letters)"]
for t in TS1.tiles:
    asm += db_lines(encode(t))
asm += [".end::", "", "; Rank letters: 16 tile numbers each (4x4, row by row), bank 1",
        "MenuRankTiles::"]
for tiles in rank_tiles:
    asm += db_lines(tiles)
asm += ["", "MenuTitleTiles::    ; bank 1 tiles from TT_FIRST (title logo, mascot, equalizer)"]
for t in TT.tiles:
    asm += db_lines(encode(t))
asm += [".end::", "", "MenuTitleEqAttrs::  ; attributes of the 20 equalizer columns"]
asm += db_lines(title_eq_attrs, 20)
asm += ["MenuTitleEqPals::   ; BG palette number, 4 colors"]
for p, _, cols in TITLE_EQ_PALS:
    asm += [f"    db {PAL[p]}"] + dw_lines([rgb555(c) for c in cols])
for label, scr in (("MenuScreen", menu), ("ResultsScreen", res),
                   ("TitleScreen", title), ("OptionsScreen", opts)):
    asm += ["", f"; 20x18 static map: tiles, then attributes", f"{label}Tiles::"]
    asm += db_lines(scr.tiles(), 20)
    asm += [f"{label}Attrs::"]
    asm += db_lines(scr.attrs(), 20)

OUT_DIR.mkdir(parents=True, exist_ok=True)
(OUT_DIR / "menu_gfx.inc").write_text("\n".join(inc) + "\n")
(OUT_DIR / "menu_gfx.asm").write_text("\n".join(asm) + "\n")
print(f"menu gfx: misc {len(MISC.tiles)}, bank0 {len(TS0.tiles)}, bank1 {len(TS1.tiles)}, "
      f"title {len(TT.tiles)} tiles; logo {logo_lines}")


# --- Optional previews -------------------------------------------------------------
if PNG_DIR:
    from PIL import Image

    def tile_px(n, bank):
        if 0x20 <= n < 0x60:
            return font_tile(chr(n), 3 if bank == 0 else 2)
        if bank == 0:
            if n < 0x20:
                return MISC.tiles[n]
            return TS0.tiles[n - TS0.first]
        if render.tt:
            return TT.tiles[n - TT.first]
        return TS1.tiles[n - TS1.first]

    def render(scr, path, extra=None, tt=False):
        render.tt = tt
        img = Image.new("RGB", (160, 144))
        cells = [row[:] for row in scr.cells]
        for (c, r, t, a) in extra or []:
            cells[r][c] = (t, a)
        for r in range(18):
            for c in range(20):
                t, a = cells[r][c]
                pal = (BG_PALETTES[a & 7][1] if a & 7 != PAL["PAL_RANK"] else RANK_PALETTES[0])
                px = tile_px(t, 1 if a & BANK1 else 0)
                for j in range(8):
                    for i in range(8):
                        col = pal[px[j][i]]
                        img.putpixel((c * 8 + i, r * 8 + j), tuple(int(col[k:k + 2], 16) for k in (1, 3, 5)))
        img.resize((480, 432), Image.NEAREST).save(path)

    PNG_DIR.mkdir(parents=True, exist_ok=True)
    render(menu, PNG_DIR / "menu_static.png")
    extra = [(RES_RANK_COL + k % 4, RES_RANK_ROW + k // 4, t, PAL["PAL_RANK"] | BANK1)
             for k, t in enumerate(rank_tiles[0])]
    render(res, PNG_DIR / "results_static.png", extra)
    render(title, PNG_DIR / "title_static.png", tt=True)
    render(opts, PNG_DIR / "options_static.png")
