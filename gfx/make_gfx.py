#!/usr/bin/env python3
"""Generate the playfield graphics (palettes, tiles, maps, note shapes).

Writes two files that are committed to the repository, because the Makefile
does not run this script:

    src/play/gfx.inc        constants (tile numbers, palette numbers, sizes)
    src/play/gfx_data.asm   ROM0 data with exported labels

Usage: python3 gfx/make_gfx.py [OUT_DIR]   (default: src/play)

Button note shapes are masks that get an automatic outline and a top-left
highlight. D-pad notes
are drawn by hand (ASCII art below, docs/game-design.md "D-pad lane"):
sharp triangles (the whole note is the arrow: 10x8 for Up / Down in the
middle of the lane, 6x8 for Left / Right against their side's edge), 8x8
arrows with a shaft for diagonals (in the Up / Down color, against their
Left / Right side's edge), and "chevron rail" hold bodies (8 px wide, a
chevron every 8 px, a T-bar cap) in three styles: not hit yet, held
(bright), dimmed. Left / Right long notes are always a narrow rail against
their side's edge (6 px wide; left rail lane x 0-5 in D-pad tiles 0-1,
right rail lane x 10-15 in tile 2). Where an Up / Down long note overlaps
one, it becomes a rail on the other side, so each keeps its own color. Button long notes have a body
in their lane's colors (8 px wide, a 2-px rung every 8 px, the same T-bar
cap) in the same three styles.

Color indices inside a tile (2bpp):
  lane tiles   0 = lane background, 1 = outline / separator / line,
               2 = note color, 3 = note highlight
  D-pad tiles  0 = lane background, 1 = dark (margin, gap, arrow outline,
               line), 2 = arrow color, 3 = highlight

BG palette 4 belongs to the scene module (PAL_SCENE): the playfield never
writes it. D-pad tiles without an arrow use one of the arrow palettes
(PAL_DPAD_IDLE); colors 0 and 1 are the same in all of them.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT_DIR = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "src" / "play"
OUT_INC = OUT_DIR / "gfx.inc"
OUT_ASM = OUT_DIR / "gfx_data.asm"

# --- Palettes ---------------------------------------------------------------
FIELD = "#161c44"   # button lanes
DFIELD = "#0e2a3c"  # D-pad lane
SEP = "#262e66"     # separators, beat and bar lines, note outlines
HUD = "#0c0e22"     # panel, margins, arrow outlines
TEXT = "#e8e8ff"
GAUGE = "#f4cc2c"
DIM = "#9aa2e0"

PALETTES = [
    ("PAL_SEL", [FIELD, SEP, "#b8b8cc", "#f4f4ff"]),    # SELECT / START lanes
    ("PAL_B", [FIELD, SEP, "#6c54ee", "#b4a4ff"]),      # B lane
    ("PAL_A", [FIELD, SEP, "#ee4474", "#ffa4c0"]),      # A lane
    ("PAL_PANEL", [HUD, DIM, TEXT, GAUGE]),             # right panel, pause menu
    ("PAL_SCENE", [HUD, HUD, HUD, HUD]),                # scene module's (never loaded)
    ("PAL_UP", [DFIELD, HUD, "#f8a828", "#fff0a0"]),    # Up notes / holds (amber)
    ("PAL_DOWN", [DFIELD, HUD, "#38c8f0", "#c8f8ff"]),  # Down notes / holds (cyan)
    ("PAL_LR", [DFIELD, HUD, "#78e048", "#e0ffb0"]),    # Left / Right notes (green)
]
PAL = {name: i for i, (name, _) in enumerate(PALETTES)}
PAL_DPAD_IDLE = PAL["PAL_DOWN"]     # D-pad tiles without an arrow
assert PAL["PAL_SCENE"] == 4
LANE_PAL = [PAL["PAL_SEL"], PAL["PAL_SEL"], PAL["PAL_B"], PAL["PAL_A"]]


def rgb555(c: str) -> int:
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10


def dim(c: str) -> str:
    """Pause menu backdrop: the lanes go dark."""
    return "#" + "".join(f"{int(c[i:i + 2], 16) * 2 // 5:02x}" for i in (1, 3, 5))


# --- Layout (pixels) --------------------------------------------------------
LANE_D = 6
BTN = [24, 40, 56, 72]
STATIC_FIRST = 99       # first static tile in VRAM bank 1 (0-98: lane rows 23-31)
BANK1 = 0x08            # attribute bit: tile in VRAM bank 1


# --- Shapes -------------------------------------------------------------------
def mask(fn):
    return [[1 if fn(x, y) else 0 for x in range(16)] for y in range(8)]


M = {
    "pill": mask(lambda x, y: 1 <= y <= 6 and not (x in (0, 15) and y in (1, 6))),
    "gem": mask(lambda x, y: ((x - 7.5) / 8) ** 2 + ((y - 3.5) / 4) ** 2 <= 1),
}


def shade(m):
    """0 empty, 1 outline, 2 body, 3 highlight."""
    def at(x, y):
        return 0 <= x < 16 and 0 <= y < 8 and m[y][x]
    out = []
    for y in range(8):
        row = []
        for x in range(16):
            if not at(x, y):
                row.append(0)
            elif not (at(x - 1, y) and at(x + 1, y) and at(x, y - 1) and at(x, y + 1)):
                row.append(1)
            elif not at(x, y - 2) or not at(x - 2, y):
                row.append(3)
            else:
                row.append(2)
        out.append(row)
    return out


S = {k: shade(v) for k, v in M.items()}

# D-pad notes are drawn by hand: the whole note is the arrow
# ("silhouette"), so its outline alone shows the direction, even inside a tile
# whose palette another direction decides. . 0 background, # 1 outline,
# o 2 main color, + 3 highlight.
ART = {".": 0, "#": 1, "o": 2, "+": 3}


def art(rows):
    assert len(rows) == 8 and all(len(r) == 16 for r in rows)
    return [[ART[ch] for ch in r] for r in rows]


def flip_v(sh):
    return [row[:] for row in sh[::-1]]


S["up"] = art([                         # a sharp triangle, lane x 3-12
    ".......##.......",
    "......#++#......",
    "......#+o#......",
    ".....#+ooo#.....",
    ".....#+ooo#.....",
    "....#+ooooo#....",
    "....#+ooooo#....",
    "...##########...",
])
# Left / Right notes sit on their own side of the lane, against its edge,
# like their long notes' rails: a 6x8 triangle on its side. Right: lane x
# 10-15 (D-pad tile 2); Left: lane x 0-5 (tiles 0-1: lane x 0-1 is in tile
# 0, which a Left note colors with tile 1).
_SIDE_RIGHT = [
    "##....",
    "#+##..",
    "#+oo#.",
    "#+ooo#",
    "#oooo#",
    "#ooo#.",
    "#o##..",
    "##....",
]
S["right"] = art(["." * 10 + r for r in _SIDE_RIGHT])
S["left"] = art([r[::-1] + "." * 10 for r in _SIDE_RIGHT])
# Diagonals (two directions at once: a diagonal tap, or a long note starting
# while a perpendicular one is held): an 8x8 arrow with a shaft, pointing to
# the corner, in the Up / Down color (Up amber, Down cyan). Like the Left /
# Right notes it sits against its side's edge: up-left / down-left at lane x
# 0-7 (tiles 0-1), up-right / down-right at lane x 8-15 (tiles 1-2). So the
# color tells up from down, and the side tells left from right.
_ARROW = [                               # up-right: x = the arrow's pixels
    "........",
    "...xxxx.",
    "....xxx.",
    "...xxxx.",
    "..xxx.x.",
    ".xxx....",
    ".xx.....",
    "........",
]


def outlined(mask):
    """x pixels -> art: a dark outline around them (4-neighbours), the
    highlight on their top and left edges."""
    h, w = len(mask), len(mask[0])

    def at(x, y):
        return 0 <= x < w and 0 <= y < h and mask[y][x] == "x"
    rows = []
    for y in range(h):
        r = ""
        for x in range(w):
            if at(x, y):
                r += "+" if not at(x - 1, y) or not at(x, y - 1) else "o"
            elif at(x - 1, y) or at(x + 1, y) or at(x, y - 1) or at(x, y + 1):
                r += "#"
            else:
                r += "."
        rows.append(r)
    return rows


def diagonal(up, left):
    m = _ARROW if up else _ARROW[::-1]
    if left:
        return art([r + "." * 8 for r in outlined([r[::-1] for r in m])])
    return art(["." * 8 + r for r in outlined(m)])


S["upleft"] = diagonal(True, True)
S["upright"] = diagonal(True, False)
S["downleft"] = diagonal(False, True)
S["downright"] = diagonal(False, False)
S["down"] = flip_v(S["up"])


# --- 8x8 font (7x7 glyphs) ------------------------------------------------------
FONT = {
    "0": [".#####.", "##...##", "##...##", "##...##", "##...##", "##...##", ".#####."],
    "1": ["...##..", "..###..", "...##..", "...##..", "...##..", "...##..", ".######"],
    "2": [".#####.", "##...##", ".....##", "..####.", ".##....", "##.....", "#######"],
    "3": ["######.", ".....##", ".....##", "..####.", ".....##", ".....##", "######."],
    "4": ["...###.", "..####.", ".##.##.", "##..##.", "#######", "....##.", "....##."],
    "5": ["######.", "##.....", "######.", ".....##", ".....##", "##...##", ".#####."],
    "6": [".#####.", "##.....", "##.....", "######.", "##...##", "##...##", ".#####."],
    "7": ["#######", "##...##", "....##.", "...##..", "..##...", "..##...", "..##..."],
    "8": [".#####.", "##...##", "##...##", ".#####.", "##...##", "##...##", ".#####."],
    "9": [".#####.", "##...##", "##...##", ".######", ".....##", ".....##", ".#####."],
    "A": ["..###..", ".##.##.", "##...##", "##...##", "#######", "##...##", "##...##"],
    "B": ["######.", "##...##", "##...##", "######.", "##...##", "##...##", "######."],
    "C": [".#####.", "##...##", "##.....", "##.....", "##.....", "##...##", ".#####."],
    "D": ["#####..", "##..##.", "##...##", "##...##", "##...##", "##..##.", "#####.."],
    "E": ["#######", "##.....", "##.....", "######.", "##.....", "##.....", "#######"],
    "G": [".#####.", "##...##", "##.....", "##.####", "##...##", "##...##", ".######"],
    "I": ["######.", "..##...", "..##...", "..##...", "..##...", "..##...", "######."],
    "M": ["##...##", "###.###", "#######", "##.#.##", "##...##", "##...##", "##...##"],
    "O": [".#####.", "##...##", "##...##", "##...##", "##...##", "##...##", ".#####."],
    "R": ["######.", "##...##", "##...##", "######.", "##.##..", "##..##.", "##...##"],
    "S": [".#####.", "##...##", "##.....", ".#####.", ".....##", "##...##", ".#####."],
    "T": ["######.", "..##...", "..##...", "..##...", "..##...", "..##...", "..##..."],
    "N": ["##...##", "###..##", "####.##", "##.####", "##..###", "##...##", "##...##"],
    "P": ["######.", "##...##", "##...##", "######.", "##.....", "##.....", "##....."],
    "Q": [".#####.", "##...##", "##...##", "##...##", "##.#.##", "##..##.", ".###.##"],
    "U": ["##...##", "##...##", "##...##", "##...##", "##...##", "##...##", ".#####."],
    "Y": ["##..##.", "##..##.", "##..##.", ".####..", "..##...", "..##...", "..##..."],
}


# --- Canvas / tiles ---------------------------------------------------------------
class Canvas:
    def __init__(self, w, h, fill=0):
        self.w, self.h = w, h
        self.px = [[fill] * w for _ in range(h)]

    def rect(self, x, y, w, h, c):
        for j in range(y, y + h):
            for i in range(x, x + w):
                if 0 <= i < self.w and 0 <= j < self.h:
                    self.px[j][i] = c

    def blit(self, img, x, y, cmap=None, transparent=0):
        for j, row in enumerate(img):
            for i, v in enumerate(row):
                if v == transparent:
                    continue
                c = cmap[v] if cmap else v
                if 0 <= x + i < self.w and 0 <= y + j < self.h:
                    self.px[y + j][x + i] = c

    def text(self, s, x, y, c, scale=1):
        for k, ch in enumerate(s):
            g = FONT[ch]
            for j, row in enumerate(g):
                for i, v in enumerate(row):
                    if v == "#":
                        self.rect(x + k * 8 * scale + i * scale, y + j * scale, scale, scale, c)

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
    def __init__(self, first, limit=256):
        self.first, self.limit = first, limit
        self.tiles = []
        self.index = {}

    def add(self, tile):
        if tile not in self.index:
            self.index[tile] = self.first + len(self.tiles)
            self.tiles.append(tile)
            if self.first + len(self.tiles) > self.limit:
                raise SystemExit("make_gfx: out of static tiles")
        return self.index[tile]

    def add_canvas(self, cv):
        """All tiles of a canvas, row by row."""
        return [[self.add(cv.tile(tx, ty)) for tx in range(cv.w // 8)] for ty in range(cv.h // 8)]


TS = TileSet(STATIC_FIRST)

# --- Right panel (window, 9x18 tiles) -----------------------------------------------
# Rows 2-8 (y 16-71, the animation box) belong to the scene module: the
# playfield never writes them, so they stay empty here.
P_PANEL = PAL["PAL_PANEL"]
panel = Canvas(72, 144, 0)
# (no left border line: the panel's dark background separates it from the lanes)             # left border
panel.text("0000000", 8, 1, 3)          # score, replaced at run time
panel_map = TS.add_canvas(panel)
panel_attr = [[P_PANEL | BANK1] * 9 for _ in range(18)]

BLANK0 = TS.add(tuple(tuple([0] * 8) for _ in range(8)))

# score digits (row 0, glyph one pixel down)
score_digits = []
for d in "0123456789":
    cv = Canvas(8, 8, 0)
    cv.text(d, 0, 1, 3)
    score_digits.append(TS.add(cv.tile(0, 0)))

# big combo digits: 16x16, glyph scaled 2x
big_digits = []
for d in "0123456789":
    cv = Canvas(16, 16, 0)
    cv.text(d, 1, 1, 2, scale=2)
    t = TS.add_canvas(cv)
    big_digits.append([t[0][0], t[0][1], t[1][0], t[1][1]])

# words are 6 tiles wide (window cols 2-7), centered on window x 40
WORD_COL, WORD_TILES, WORD_CENTER = 2, 6, 40 - 16


def word_tiles(s, fg, bg):
    cv = Canvas(48, 8, bg)
    cv.text(s, WORD_CENTER - len(s) * 4, 0, fg)
    return [TS.add(cv.tile(i, 0)) for i in range(WORD_TILES)]


combo_label = word_tiles("COMBO", 1, 0)     # PAL_PANEL: lavender
JUDGE_WORDS = [  # (word, fg, bg, palette)  index = judgment number
    (None, 0, 0, P_PANEL),
    ("GREAT", 3, 0, P_PANEL),
    ("GOOD", 3, 1, PAL["PAL_DOWN"]),
    ("BAD", 2, 1, PAL["PAL_UP"]),
    ("MISS", 1, 0, P_PANEL),
]
judge_tiles, judge_attrs = [], []
for word, fg, bg, pal in JUDGE_WORDS:
    judge_tiles.append([BLANK0] * WORD_TILES if word is None else word_tiles(word, fg, bg))
    judge_attrs.append(pal | BANK1)

# The judgment word is halfway between the combo and the counters, which is
# half a tile off the grid: the playfield hides the window for 4 lines above
# its row and 4 below it (WIN_GAP1 / WIN_GAP2), and each time the rest of the
# window moves down 4 lines. So the rows below are 4 lines (the word) and
# 8 lines (the counters) lower on the screen, and row 17 is not shown.
PANEL_SCORE_ROW, PANEL_LABEL_ROW, PANEL_COMBO_ROW, PANEL_JUDGE_ROW = 0, 9, 10, 12

# Judgment counters (rows 13-16: Great, Good, Bad, Miss): the judgment word's
# own tiles and palette in columns 0-5, then 3 score digits (columns 6-8,
# written at run time, up to 999). No new tiles: VRAM bank 1 is nearly full.
PANEL_COUNT_ROW, PANEL_COUNT_COL, PANEL_COUNT_DIGITS = 13, 6, 3
assert PANEL_COUNT_ROW + 4 == 17 and WORD_TILES + PANEL_COUNT_DIGITS == 9
for j in range(4):
    panel_map[PANEL_COUNT_ROW + j][:WORD_TILES] = judge_tiles[j + 1]
    panel_attr[PANEL_COUNT_ROW + j][:WORD_TILES] = [judge_attrs[j + 1]] * WORD_TILES
    panel_map[PANEL_COUNT_ROW + j][PANEL_COUNT_COL:] = [BLANK0] * (PANEL_COUNT_DIGITS - 1) + [score_digits[0]]

# --- Song title and level badge (panel row 1) ---------------------------------------
# Tiles 253-255 of VRAM bank 0 and 210-215 of bank 1 are the only ones no one
# else uses: 8 for the title (16 characters, 4 px each) and 1 for the badge.
# PlayfieldInit draws them for the song and sets the badge's palette.
PANEL_TITLE_ROW = 1
T_TITLE0, T_TITLE1 = 253, 210           # in bank 0, then in bank 1
TITLE_TILES0, TITLE_TILES1 = 3, 6
panel_map[PANEL_TITLE_ROW] = ([T_TITLE0 + i for i in range(TITLE_TILES0)] +
                              [T_TITLE1 + i for i in range(TITLE_TILES1)])
panel_attr[PANEL_TITLE_ROW] = [P_PANEL] * TITLE_TILES0 + [P_PANEL | BANK1] * TITLE_TILES1

# 3x6 glyphs, ASCII 32-95, 6 rows each (a digit = the row's 3 pixels, 4 = left)
TITLE_FONT = """
    000000 222202 550000 575750 276372 512245 252567 220000
    122221 422224 052500 027200 000024 007000 000002 112244
    755557 262227 611247 711317 455711 744617 344757 711222
    755757 757116 020020 020024 124210 070700 421240 611202
    755747 755755 656556 344443 655556 744647 744644 344553
    555755 722227 111152 556655 444447 577555 655555 755557
    755744 755573 655655 344216 722222 555557 555552 555775
    552255 555222 712247 644446 442211 311113 250000 000007
""".split()
assert len(TITLE_FONT) == 64 and all(len(g) == 6 and set(g) <= set("01234567") for g in TITLE_FONT)

# Badge tiles: dark text (color 0) on the difficulty's color (color 2), so
# only plane 1 is stored. Levels 1-10, then E, N, H (a chart without a level).


def title_badge(glyphs):
    """8 rows of plane 1; glyphs = [(character, x)]"""
    rows = [0xFF] * 8
    for ch, x in glyphs:
        for j, v in enumerate(TITLE_FONT[ord(ch) - 32]):
            rows[1 + j] &= ~(int(v) << 5 >> x) & 0xFF
    return rows


title_badges = [title_badge([(ch, 3)]) for ch in "123456789"]
title_badges.append([b & (0xDF if 1 <= j <= 6 else 0xFF)             # 10: a 1-px 1 (x 2)
                     for j, b in enumerate(title_badge([("0", 4)]))])
BADGE_LETTERS = [  # E, N, H: 5 px wide (x 2-6; clearer than the title font's N)
    ["#####", "#....", "####.", "#....", "#....", "#####"],
    ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#"],
    ["#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
]
for rows in BADGE_LETTERS:
    bits = [0] + [sum(1 << (5 - i) for i, v in enumerate(r) if v == "#") for r in rows] + [0]
    title_badges.append([0xFF & ~b for b in bits])

# --- Bottom strip (BG map 2, 11x3 tiles: judgment line row + 2 icon rows) ----------
# Strip map rows: 0 = only its last pixel row is visible (y 127, the judgment
# line), 1-2 = input icons (y 128-143), right under the line.
STRIP_ROWS = 3
col_pal = [PAL_DPAD_IDLE] * 3 + [LANE_PAL[(c - 3) // 2] for c in range(3, 11)]


def strip_bg(cv, y, h):
    """Lane backgrounds: D-pad lane color, dark margins, button lane color."""
    cv.rect(0, y, 88, h, 0)
    cv.rect(0, y, LANE_D, h, 1)
    cv.rect(22, y, 2, h, 1)


strip = Canvas(88, 8, 0)
strip_bg(strip, 0, 8)
strip.rect(LANE_D, 7, 16, 1, 3)         # judgment line, D-pad part
strip.rect(24, 7, 64, 1, 3)             # judgment line, button part
strip_line = [TS.add(strip.tile(c, 0)) for c in range(11)]
strip_attr = [[col_pal[c] | BANK1 for c in range(11)] for _ in range(STRIP_ROWS)]
for c in range(3):
    strip_attr[0][c] = PAL["PAL_DOWN"] | BANK1   # cyan-white judgment line in the D-pad lane

# Input icons (y 128-143). Idle icons use color 2; a held input's icon turns
# color 3 (the buttons also move 1 px down, pressed) and its lane glows right
# under the judgment line. The D-pad cross lights the held arms.
CROSS = ["...###...", "...###...", "...###...", "#########", "#########", "#########",
         "...###...", "...###...", "...###..."]
CROSS_ARM = {"U": (3, 0), "D": (3, 6), "L": (0, 3), "R": (6, 3)}   # 3x3 blocks (x, y)
PILL_ICON = [".##########.", "############", "############", ".##########."]
CIRCLE = [[(x - 5) ** 2 + (y - 5) ** 2 <= 30 for x in range(11)] for y in range(11)]


def under_glow(cv, x0, w):
    """A held lane glows right under the judgment line (one line of color 2)."""
    cv.rect(x0, 0, w, 1, 2)


def dpad_icon(arms):
    """D-pad lane (x 0-23) icon tiles: arms = held D-pad bits >> 4
    (bit 0 Right, 1 Left, 2 Up, 3 Down). Row 1 x3, then row 2 x3."""
    cv = Canvas(24, 16, 0)
    strip_bg(cv, 0, 16)
    held = {d for d, b in (("R", 1), ("L", 2), ("U", 4), ("D", 8)) if arms & b}
    if held:
        under_glow(cv, LANE_D, 16)
    for y, row in enumerate(CROSS):
        for x, ch in enumerate(row):
            if ch != "#":
                continue
            arm = next((d for d, (ax, ay) in CROSS_ARM.items()
                        if ax <= x < ax + 3 and ay <= y < ay + 3), None)
            lit = arm in held if arm else bool(held)    # the middle: any direction
            cv.rect(LANE_D + 4 + x, 2 + y, 1, 1, 3 if lit else 2)
    return [cv.tile(c, r) for r in range(2) for c in range(3)]


def button_icon(lane, lit):
    """Button lane icon tiles: row 1 x2, then row 2 x2."""
    cv = Canvas(16, 16, 0)
    dy = 1 if lit else 0
    if lit:
        under_glow(cv, 0, 16)
    fg, letter = (3, 2) if lit else (2, 3)
    if lane < 2:
        cv.blit([[fg if ch == "#" else 0 for ch in r] for r in PILL_ICON], 2, 5 + dy)
    else:
        cv.blit([[fg if v else 0 for v in r] for r in CIRCLE], 2, 1 + dy)
        cv.text("BA"[lane - 2], 4, 3 + dy, letter)
    return [cv.tile(c, r) for r in range(2) for c in range(2)]


icon_dpad = [[TS.add(t) for t in dpad_icon(arms)] for arms in range(16)]
icon_btn = [[[TS.add(t) for t in button_icon(lane, lit)] for lit in (False, True)]
            for lane in range(4)]
strip_map = [strip_line,
             icon_dpad[0][:3] + [t for lane in range(4) for t in icon_btn[lane][0][:2]],
             icon_dpad[0][3:] + [t for lane in range(4) for t in icon_btn[lane][0][2:]]]

# Key beams: 2 sprites (8x8) per held lane on lines 119-126, right above the
# judgment line, behind every BG color but 0 (notes, beat lines and
# separators stay on top). 3 fade levels; OBJ palette 6 for every lane, 7
# (yellow) for a lane whose last press was a Great (OBJ palettes 0-5 are the
# scene's).
BEAM_ROWS = ["d1", "1", "1", "2", "2", "2", "3", "3"]   # top to bottom; d = dithered


def beam_tile(level):
    rows = []
    for y, spec in enumerate(BEAM_ROWS):
        c = max(0, int(spec[-1]) - (3 - level))
        rows.append(tuple(c if spec[0] != "d" or (x + y) % 2 else 0 for x in range(8)))
    return tuple(rows)


beam_tiles = [TS.add(beam_tile(level)) for level in (1, 2, 3)]
assert beam_tiles == list(range(beam_tiles[0], beam_tiles[0] + 3)), "beam tiles in a row"
OBJ_PALETTES = [  # (name, number, colors); color 0 is transparent
    ("OBJPAL_BEAM", 6, ["#000000", "#262f66", "#36428a", "#4a5aae"]),
    ("OBJPAL_BEAM_GREAT", 7, ["#000000", "#6a5418", "#b48c1c", "#f8d030"]),
]

# --- Lane rendering data -------------------------------------------------------------
def row_bytes(row_px):
    """8 pixels of color indices -> (p0, p1)."""
    p0 = p1 = 0
    for i, v in enumerate(row_px):
        p0 |= (v & 1) << (7 - i)
        p1 |= (v >> 1 & 1) << (7 - i)
    return p0, p1


def lane_line():
    line = [0] * 88
    for x in range(88):
        if x < LANE_D or 22 <= x < 24:
            line[x] = 1
        elif x >= 24:
            line[x] = 1 if x in BTN[1:] else 0
    return [b for c in range(11) for b in row_bytes(line[c * 8:c * 8 + 8])]


def shape_rows(sh, x0, ncols):
    """Shape (16 wide) placed at pixel x0 in a strip of ncols tiles.
    Per row, per column: (inverted mask, p0, p1)."""
    out = []
    for y in range(8):
        line = [0] * (ncols * 8)
        msk = [0] * (ncols * 8)
        for x in range(16):
            if sh[y][x]:
                line[x0 + x] = sh[y][x]
                msk[x0 + x] = 1
        for c in range(ncols):
            m = sum(msk[c * 8 + i] << (7 - i) for i in range(8))
            p0, p1 = row_bytes(line[c * 8:c * 8 + 8])
            out += [~m & 0xFF, p0, p1]
    return out


def cover(sh, x0):
    bits = 0
    for y in range(8):
        for x in range(16):
            if sh[y][x]:
                bits |= 1 << ((x0 + x) // 8)
    return bits


# Hold bodies ("chevron rail"): 8 px wide (lane x 4-11), a direction chevron
# every 8 px, a T-bar cap at the top end (lane x 3-12). Rows are 16 px wide,
# lane-relative; each body is drawn into two D-pad tiles: tiles 1-2 (strip x
# 8-23), or tiles 0-1 (strip x 0-15) for the left rail (lane x 0-5).
# Repeat rows are listed top-down for q = 0, 7, 6, ..., 1, where
# q = (chart pixel - head pixel) & 7: the pattern scrolls with the note, and
# the 4 rows right above the head's 1-px gap (q 1-4) are plain.
HOLD_CAP = [
    "...##########...",
    "...#++++++++#...",
    "...###oooo###...",
]
PLAIN = "....#oooooo#...."
_UP = ["....#oo++oo#....", "....#o++++o#....", "....#++oo++#....", "....#+oooo+#...."]
_LEFT = ["....#ooo++o#....", "....#oo++oo#....", "....#o++ooo#....", "....#oo++oo#....",
         "....#ooo++o#...."]
HOLD_REPEAT = {                         # top-down, 8 rows
    "up": _UP + [PLAIN] * 4,
    "down": _UP[::-1] + [PLAIN] * 4,
    "left": _LEFT + [PLAIN] * 3,
    "right": [r[::-1] for r in _LEFT] + [PLAIN] * 3,
}
# styles: not hit yet, being held (bright: highlight fill, main-color
# chevrons), dimmed (missed or released: dark bar, chevrons cut out)
HOLD_STYLES = [
    {"#": 1, "o": 2, "+": 3},
    {"#": 1, "o": 3, "+": 2},
    {"#": 1, "o": 1, "+": 0},
]
HOLD_X0, HOLD_NCOLS = LANE_D, 2     # lane x 0 in the strip; 2 tiles per body


def hold_line(row, cmap, col0=1):
    """A 16-px body row -> (inverted mask, p0, p1) for D-pad tiles col0 and
    col0 + 1 (1: tiles 1-2; 0: tiles 0-1, the left rail)."""
    line = [0] * 24
    msk = [0] * 24
    for i, ch in enumerate(row):
        if ch != ".":
            assert col0 * 8 <= HOLD_X0 + i < (col0 + HOLD_NCOLS) * 8
            msk[HOLD_X0 + i] = 1
            line[HOLD_X0 + i] = 0 if ch == "_" else cmap[ch]
    out = []
    for c in range(col0, col0 + HOLD_NCOLS):
        m = sum(msk[c * 8 + i] << (7 - i) for i in range(8))
        p0, p1 = row_bytes(line[c * 8:c * 8 + 8])
        out += [~m & 0xFF, p0, p1]
    return out


def rail_at(rail, side):
    """A 6-px rail row at lane x 0-5 (side 0: D-pad tiles 0-1, and lane x 6-9
    is cleared: "_" is background that still overwrites) or at lane x 10-15
    (side 1: only tile 2). Drawn as a pair over the same lines, the two
    rails replace the full body and its cap in both tiles."""
    return rail + "____" + "." * 6 if side == 0 else "." * 10 + rail


def narrow(row, side):
    """A full body row (lane x 4-11): its middle 4 px between two outline
    pixels, so the chevrons keep their shape."""
    return rail_at("#" + row[6:10] + "#", side)


NARROW_CAP = ["######", "#++++#", "#oooo#"]      # a flat end, as wide as the rail


def narrow_cap(row, side):
    return rail_at(NARROW_CAP[HOLD_CAP.index(row)], side)


# Hold variants: full width, then a narrow rail on the left / right (two
# long notes at once: the horizontal one on its own side, the other one on
# the other side).
HOLD_VARIANTS = [
    (lambda r: r, lambda r: r),
    (lambda r: narrow(r, 0), lambda r: narrow_cap(r, 0)),
    (lambda r: narrow(r, 1), lambda r: narrow_cap(r, 1)),
]


def hold_pattern(dir_name, cmap, variant=0):
    """8 lines indexed by q (see above): q 0 is the top row of the list."""
    rows = [HOLD_VARIANTS[variant][0](r) for r in HOLD_REPEAT[dir_name]]
    by_q = [rows[0]] + rows[1:][::-1]   # top-down q 0, 7, 6, ... 1 -> q order
    return [b for r in by_q for b in hold_line(r, cmap, hold_col0(variant))]


def hold_cap(cmap, variant=0):
    return [b for r in HOLD_CAP
            for b in hold_line(HOLD_VARIANTS[variant][1](r), cmap, hold_col0(variant))]


def hold_col0(variant):
    """The first of the body's two D-pad tiles: the left rail is in 0-1."""
    return 0 if variant == 1 else 1


# Button long notes: a body in the lane's palette, 8 px wide (lane x 4-11)
# with a 2-px rung every 8 px, and the D-pad bodies' T-bar cap (lane x 3-12).
# Rows top-down for q = 0, 7, 6, ..., 1, like HOLD_REPEAT.
BTN_HOLD_REPEAT = ["....#++++++#....", "....#++++++#...."] + ["....#oooooo#...."] * 6


def btn_hold_line(row, cmap):
    """A 16-px button body row -> (inverted mask, p0, p1) for the lane's 2 tiles."""
    line, msk = [0] * 16, [0] * 16
    for i, ch in enumerate(row):
        if ch != ".":
            msk[i] = 1
            line[i] = cmap[ch]
    out = []
    for c in range(2):
        m = sum(msk[c * 8 + i] << (7 - i) for i in range(8))
        p0, p1 = row_bytes(line[c * 8:c * 8 + 8])
        out += [~m & 0xFF, p0, p1]
    return out


def btn_hold_pattern(cmap):
    by_q = [BTN_HOLD_REPEAT[0]] + BTN_HOLD_REPEAT[1:][::-1]
    return [b for r in by_q for b in btn_hold_line(r, cmap)]


def btn_hold_cap(cmap):
    return [b for r in HOLD_CAP for b in btn_hold_line(r, cmap)]


# A button note over a button body clears the body (cap width) under its 8
# rows and 1 row above and below: AND masks for the lane's 2 tiles.
btn_gap_keep = [0xFF, 0xFF]
for i, ch in enumerate(HOLD_CAP[0]):
    if ch != "." or BTN_HOLD_REPEAT[-1][i] != ".":
        btn_gap_keep[i // 8] &= ~(0x80 >> (i % 8)) & 0xFF


DPAD_SHAPES = ["up", "down", "left", "right", "upleft", "upright", "downleft", "downright"]
dpad_cover = [cover(S[n], LANE_D) for n in DPAD_SHAPES]
body_cover = 0
for row in HOLD_CAP + [r for rows in HOLD_REPEAT.values() for r in rows]:
    for i, ch in enumerate(row):
        if ch != ".":
            body_cover |= 1 << ((LANE_D + i) // 8)
assert body_cover == 0b110

# A D-pad note over a hold body clears the body (cap width, and the narrow
# rails' width) under its 8 rows and 1 row above and below: AND masks for
# D-pad tiles 0, 1 and 2.
gap_keep = [0xFF, 0xFF, 0xFF]
for i, ch in enumerate(HOLD_CAP[0]):
    if ch != "." or narrow(PLAIN, 0)[i] != "." or narrow(PLAIN, 1)[i] != ".":
        x = LANE_D + i
        gap_keep[x // 8] &= ~(0x80 >> (x % 8)) & 0xFF


# --- Pause menu (drawn into the lane bitmap, palette PAL_PANEL) -----------------------
# 88x56 px = 11 tiles x 7 map rows over the lanes. Stored 1bpp per line plus a
# color per line; item lines are lavender (1), the selected item white (2).
# The playfield adds the side borders (white) and the cursor (yellow).
MENU_W, MENU_H = 88, 56
MENU_ITEMS = ["CONTINUE", "RETRY", "QUIT"]
MENU_TEXT_X, MENU_ITEM_Y, MENU_ITEM_STEP = 16, 20, 11
MENU_CURSOR_X = 7
menu_px = Canvas(MENU_W, MENU_H, 0)
menu_color = [0] * MENU_H
for y in (0, MENU_H - 1):                  # outer frame, top and bottom
    menu_px.rect(0, y, MENU_W, 1, 1)
    menu_color[y] = 2
for y in (2, MENU_H - 3):                  # inner line
    menu_px.rect(3, y, MENU_W - 6, 1, 1)
    menu_color[y] = 1
menu_px.text("PAUSED", (MENU_W - 6 * 8) // 2 + 1, 6, 1)
for y in range(6, 13):
    menu_color[y] = 3
for i, item in enumerate(MENU_ITEMS):
    y0 = MENU_ITEM_Y + i * MENU_ITEM_STEP
    menu_px.text(item, MENU_TEXT_X, y0, 1)
    for y in range(y0, y0 + 7):
        menu_color[y] = 0x80 | i
menu_bits = []
for y in range(MENU_H):
    for c in range(MENU_W // 8):
        menu_bits.append(sum(menu_px.px[y][c * 8 + i] << (7 - i) for i in range(8)))
CURSOR = ["#....", "##...", ".##..", "..##.", ".##..", "##...", "#...."]
cursor_bits = []        # per line: tile 0 bits, tile 1 bits
for row in CURSOR:
    line = [0] * 16
    for i, ch in enumerate(row):
        line[MENU_CURSOR_X + i] = ch == "#"
    cursor_bits += [sum(line[c * 8 + i] << (7 - i) for i in range(8)) for c in (0, 1)]
assert not any(b & 0x80 for b in cursor_bits[0::2]), "cursor must leave the border free"
menu_masks = []         # per item: map rows of the box it touches (bit = row from the top)
for i in range(len(MENU_ITEMS)):
    y0 = MENU_ITEM_Y + i * MENU_ITEM_STEP
    menu_masks.append(sum(1 << r for r in {y0 // 8, (y0 + 6) // 8}))


# --- Output ----------------------------------------------------------------------------
def db(data, per=16):
    lines = []
    for i in range(0, len(data), per):
        lines.append("    db " + ", ".join(f"${b & 0xFF:02X}" for b in data[i:i + per]))
    return lines


static_bytes = [b for t in TS.tiles for b in encode(t)]

inc = [
    "; Generated by gfx/make_gfx.py. Do not edit.",
    "IF !DEF(PLAY_GFX_INC)",
    "DEF PLAY_GFX_INC EQU 1",
    "",
]
for name, _ in PALETTES:
    inc.append(f"DEF {name} EQU {PAL[name]}")
inc += [
    f"DEF ATTR_BANK1 EQU ${BANK1:02X}",
    f"DEF GFX_STATIC_FIRST EQU {STATIC_FIRST}",
    f"DEF GFX_STATIC_COUNT EQU {len(TS.tiles)}",
    f"DEF T_BLANK0 EQU {BLANK0}",
    f"DEF PAL_DPAD_IDLE EQU {PAL_DPAD_IDLE}",
    f"DEF STRIP_ROWS EQU {STRIP_ROWS}",
    f"DEF T_BEAM EQU {beam_tiles[0]}",
] + [f"DEF {name} EQU {num}" for name, num, _ in OBJ_PALETTES] + [
    f"DEF PANEL_SCORE_ROW EQU {PANEL_SCORE_ROW}",
    f"DEF PANEL_TITLE_ROW EQU {PANEL_TITLE_ROW}",
    f"DEF T_TITLE0 EQU {T_TITLE0}",
    f"DEF T_TITLE1 EQU {T_TITLE1}",
    f"DEF TITLE_TILES0 EQU {TITLE_TILES0}",
    f"DEF TITLE_TILES1 EQU {TITLE_TILES1}",
    f"DEF PANEL_LABEL_ROW EQU {PANEL_LABEL_ROW}",
    f"DEF PANEL_COMBO_ROW EQU {PANEL_COMBO_ROW}",
    f"DEF PANEL_JUDGE_ROW EQU {PANEL_JUDGE_ROW}",
    f"DEF PANEL_COUNT_ROW EQU {PANEL_COUNT_ROW}",
    f"DEF PANEL_COUNT_COL EQU {PANEL_COUNT_COL}",
    f"DEF PANEL_COUNT_DIGITS EQU {PANEL_COUNT_DIGITS}",
    f"DEF PANEL_WORD_COL EQU {WORD_COL}",
    f"DEF PANEL_WORD_TILES EQU {WORD_TILES}",
] + [f"DEF COVER_{n.upper()} EQU {c}" for n, c in zip(DPAD_SHAPES, dpad_cover)] + [
    f"DEF COVER_BODY EQU {body_cover}",
    f"DEF HOLD_STYLES EQU {len(HOLD_STYLES)}",
    f"DEF HOLD_VARIANTS EQU {len(HOLD_VARIANTS)}",
    f"DEF HOLD_PATTERN_BYTES EQU {len(HOLD_VARIANTS) * len(HOLD_STYLES) * 4 * 8 * 6}",
    f"DEF HOLD_CAP_BYTES EQU {len(HOLD_VARIANTS) * len(HOLD_STYLES) * 3 * 6}",
    f"DEF HOLD_BTN_PATTERN_BYTES EQU {len(HOLD_STYLES) * 8 * 6}",
    f"DEF HOLD_BTN_CAP_BYTES EQU {len(HOLD_STYLES) * 3 * 6}",
    f"DEF GAP_KEEP0 EQU ${gap_keep[0]:02X}",
    f"DEF GAP_KEEP1 EQU ${gap_keep[1]:02X}",
    f"DEF GAP_KEEP2 EQU ${gap_keep[2]:02X}",
    f"DEF BTN_GAP_KEEP1 EQU ${btn_gap_keep[0]:02X}",
    f"DEF BTN_GAP_KEEP2 EQU ${btn_gap_keep[1]:02X}",
    f"DEF MENU_LINES EQU {MENU_H}",
    f"DEF MENU_ROWS EQU {MENU_H // 8}",
    f"DEF MENU_ITEMS EQU {len(MENU_ITEMS)}",
    f"DEF MENU_ITEM_Y EQU {MENU_ITEM_Y}",
    f"DEF MENU_ITEM_STEP EQU {MENU_ITEM_STEP}",
    "",
    "ENDC",
]

asm = [
    "; Generated by gfx/make_gfx.py. Do not edit.",
    "",
    "; Used during play (the song's bank is mapped then), so it stays in ROM0.",
    'SECTION "Playfield graphics", ROM0',
    "",
    "; 8 BG palettes x 4 colors (RGB555)",
    "GfxPalettes::",
]
for name, cols in PALETTES:
    asm.append(f"    dw {', '.join(f'${rgb555(c):04X}' for c in cols)}  ; {name}")
asm += ["", "; The same, dimmed (lanes behind the pause menu)", "GfxPalettesDim::"]
for name, cols in PALETTES:
    cols = cols if name == "PAL_PANEL" else [dim(c) for c in cols]   # the menu stays bright
    asm.append(f"    dw {', '.join(f'${rgb555(c):04X}' for c in cols)}  ; {name}")
asm += ["", "; Score digit tiles 0-9", "GfxScoreDigits::"]
asm += db(score_digits)
asm += ["", "; Big combo digits: 4 tiles each (top-left, top-right, bottom-left, bottom-right)",
        "GfxBigDigits::"]
asm += db([t for d in big_digits for t in d])
asm += ["", "; 'COMBO' label, 6 tiles (palette PAL_PANEL)", "GfxComboLabel::"]
asm += db(combo_label)
asm += ["", "; Judgment words (none, GREAT, GOOD, BAD, MISS): 6 tiles each", "GfxJudgeTiles::"]
asm += db([t for w in judge_tiles for t in w], 6)
asm.append("GfxJudgeAttrs::")
asm += db(judge_attrs)
asm += ["", "; OBJ palettes 6-7 (key beams)", "GfxObjPalettes::"]
for name, num, cols in OBJ_PALETTES:
    asm.append(f"    dw {', '.join(f'${rgb555(c):04X}' for c in cols)}  ; {name}")
asm += ["", "; D-pad icon per held D-pad state (bits >> 4: R, L, U, D):",
        "; strip row 1 (3 tiles), then row 2 (3 tiles)", "GfxIconDpad::"]
asm += db([t for st in icon_dpad for t in st], 6)
asm += ["", "; Button icons per lane (SEL, STA, B, A), idle then held:",
        "; row 1 (2 tiles), then row 2 (2 tiles)", "GfxIconBtn::"]
asm += db([t for lane in icon_btn for st in lane for t in st], 4)
asm += ["", "; Lane background line for the 11 lane tiles: (p0, p1) per tile", "LaneTemplate::"]
asm += db(lane_line(), 22)
asm += ["", "; Button notes, 8 rows x 2 tiles x (inverted mask, p0, p1)", "ShapePill::"]
asm += db(shape_rows(S["pill"], 0, 2), 6)
asm.append("ShapeGem::")
asm += db(shape_rows(S["gem"], 0, 2), 6)
asm += ["", "; D-pad notes at lane x 6 (up, down, left, right, up-left, up-right,",
        "; down-left, down-right): 8 rows x 3 tiles x (inverted mask, p0, p1)", "ShapeDpad::"]
for n in DPAD_SHAPES:
    asm.append(f"; {n}")
    asm += db(shape_rows(S[n], LANE_D, 3), 9)
asm += ["", f"; Pause menu, {MENU_W}x{MENU_H} px: 1bpp, 11 bytes per line", "GfxMenuBits::"]
asm += db(menu_bits, 11)
asm += ["GfxMenuLineColor::   ; per line: color 0-3, or $80 + item (color 2 if selected, else 1)"]
asm += db(menu_color, 8)
asm += ["GfxMenuCursor::      ; 7 lines x (tile 0 bits, tile 1 bits), color 3"]
asm += db(cursor_bits, 2)
asm += ["GfxMenuItemRows::    ; per item: box map rows it touches (bit 0 = top row)"]
asm += db(menu_masks)

# Only PlayfieldInit / PlayfieldStartSong read these (they map the bank).
asm += ["", "; Init-only data: PlayfieldInit / LoadPanelMaps map this bank, then restore",
        'SECTION FRAGMENT "Playfield init", ROMX   ; with PlayfieldInit\'s code']
asm += ["", f"; {len(TS.tiles)} tiles for VRAM bank 1, from tile {STATIC_FIRST}", "GfxStaticTiles::"]
asm += db(static_bytes)
asm.append("GfxStaticTilesEnd::")
asm += ["", "; Window map, 9x18 tiles (row by row), then attributes", "GfxPanelMap::"]
asm += db([t for row in panel_map for t in row], 9)
asm.append("GfxPanelAttr::")
asm += db([a for row in panel_attr for a in row], 9)
asm += ["", "; Title font: ASCII 32-95, 3x6 pixels, 6 rows per glyph (bits 2-0)", "GfxTitleFont::"]
asm += db([int(v) for g in TITLE_FONT for v in g], 12)
asm += ["", "; Level badges (1-10, E, N, H): plane 1, 8 rows each (plane 0 is empty)", "GfxTitleBadges::"]
asm += db([b for t in title_badges for b in t], 8)
asm += ["", "; Hold bodies, copied to WRAM (wHoldPattern, wHoldCap, wBtnHoldPattern,",
        "; wBtnHoldCap) by PlayfieldInit.",
        "; Per variant (full, left rail, right rail), per style (normal, held,",
        "; dimmed), per direction (up, down, left, right): 8 lines by",
        "; q = (pixel - head pixel) & 7; then per variant and style the 3 cap lines",
        "; (top first). A line: D-pad tiles 1-2 x (inverted mask, p0, p1).",
        "; Then the button bodies: per style 8 lines by q, then per style the 3 cap",
        "; lines. A line: the lane's 2 tiles x (inverted mask, p0, p1)",
        "GfxHoldTables::"]
for v, vname in enumerate(("full", "left rail", "right rail")):
    for si, cmap in enumerate(HOLD_STYLES):
        for n in DPAD_SHAPES[:4]:
            asm.append(f"; {vname}, style {si}, {n}")
            asm += db(hold_pattern(n, cmap, v), 6)
for v, vname in enumerate(("full", "left rail", "right rail")):
    for si, cmap in enumerate(HOLD_STYLES):
        asm.append(f"; cap: {vname}, style {si}")
        asm += db(hold_cap(cmap, v), 6)
for si, cmap in enumerate(HOLD_STYLES):
    asm.append(f"; button body, style {si}")
    asm += db(btn_hold_pattern(cmap), 6)
for si, cmap in enumerate(HOLD_STYLES):
    asm.append(f"; button cap, style {si}")
    asm += db(btn_hold_cap(cmap), 6)
asm.append("GfxHoldTablesEnd::")
asm += ["", f"; Bottom strip, 11x{STRIP_ROWS} tiles, then attributes", "GfxStripMap::"]
asm += db([t for row in strip_map for t in row], 11)
asm.append("GfxStripAttr::")
asm += db([a for row in strip_attr for a in row], 11)

OUT_INC.write_text("\n".join(inc) + "\n")
OUT_ASM.write_text("\n".join(asm) + "\n")
print(f"{len(TS.tiles)} static tiles ({STATIC_FIRST}-{STATIC_FIRST + len(TS.tiles) - 1})")
