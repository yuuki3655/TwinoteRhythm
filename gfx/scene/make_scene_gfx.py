#!/usr/bin/env python3
"""Generate the scene graphics (animation box in the play screen's right panel).

Writes two files that are committed to the repository, because the Makefile
does not run this script:

    src/scene/scene_gfx.inc   constants (tile numbers, palettes, OAM layout)
    src/scene/scene_gfx.asm   ROM0 data with exported labels

Usage: python3 gfx/scene/make_scene_gfx.py [OUT_DIR] [--preview PNG]
       (default OUT_DIR: src/scene; --preview writes a 4x preview of the box)

Resources (docs/engine-contract.md, "Play screen: what the scene module gets"):
  * VRAM bank 1 tiles 216-255, shared by the box background and the sprites
  * BG palette 4 for the box: 0 = panel color, 1 = separator (panel border and
    box frame), 2 = sky, 3 = light (moon, lit windows)
  * OBJ palettes 0-5: mascot (yellow, green), bubble/stars, equalizer x 3
  * window map $9C00 rows 2-8, columns 0-8 (box = panel x 0-71, y 16-71)
Tiles, maps and OBJ palettes go to ROMX (loaded once by SceneInit); the small
tables used during play (default BG palette, emotes, stars) stay in ROM0.

The sky gradient, moon and skyline are background tiles; stars, the mascot,
the equalizer and the emote bubbles are sprites. The skyline's body tiles get
flipped (attribute X/Y flip) to change which windows are lit.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
args = [a for a in sys.argv[1:]]
PREVIEW = None
if "--preview" in args:
    i = args.index("--preview")
    PREVIEW = pathlib.Path(args[i + 1])
    del args[i:i + 2]
OUT_DIR = pathlib.Path(args[0]) if args else ROOT / "src" / "scene"
OUT_INC = OUT_DIR / "scene_gfx.inc"
OUT_ASM = OUT_DIR / "scene_gfx.asm"

FIRST_TILE = 216
LAST_TILE = 255
BANK1 = 0x08            # attribute bit: tile in VRAM bank 1
XFLIP, YFLIP = 0x20, 0x40
PAL_SCENE = 4           # BG palette


def rgb555(c: str) -> int:
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10


# --- Palettes ------------------------------------------------------------------
HUD = "#0c0e22"         # = the playfield's panel color (PAL_PANEL 0)
SEP = "#262e66"         # = the playfield's separator color (panel border)
SKY = "#4a2486"
SKY_DEEP = "#1e3c78"    # alternative sky color (used by song scenes)
LIGHT = "#f8d870"
OUTLINE = "#1a1030"
BG_PAL = [HUD, SEP, SKY, LIGHT]
OBJ_PALS = [
    ("OPAL_MASCOT", [OUTLINE, OUTLINE, "#ffe070", "#ee4474"]),        # pulse voice
    ("OPAL_MASCOT_GREEN", [OUTLINE, OUTLINE, "#b4f08c", "#ee4474"]),  # wave voice
    ("OPAL_BUBBLE", [OUTLINE, OUTLINE, "#ffffff", "#ee4474"]),        # bubbles, stars
    ("OPAL_EQ_SEL", [OUTLINE, "#9a9ab4", "#f4f4ff", "#ffffff"]),
    ("OPAL_EQ_B", [OUTLINE, "#6c54ee", "#b4a4ff", "#ffffff"]),
    ("OPAL_EQ_A", [OUTLINE, "#ee4474", "#ffa4c0", "#ffffff"]),
]


# --- Tiles -----------------------------------------------------------------------
def encode(tile):
    out = []
    for row in tile:
        p0 = p1 = 0
        for i, v in enumerate(row):
            p0 |= (v & 1) << (7 - i)
            p1 |= (v >> 1 & 1) << (7 - i)
        out += [p0, p1]
    return out


def hflip(t):
    return tuple(tuple(reversed(r)) for r in t)


def vflip(t):
    return tuple(reversed(t))


class TileSet:
    def __init__(self):
        self.tiles = []
        self.index = {}

    def add(self, tile, flips=False):
        """Tile number and the attribute flip bits needed to show `tile`."""
        tile = tuple(tuple(r) for r in tile)
        variants = [(tile, 0)]
        if flips:
            variants += [(hflip(tile), XFLIP), (vflip(tile), YFLIP), (hflip(vflip(tile)), XFLIP | YFLIP)]
        for t, f in variants:
            if t in self.index:
                return self.index[t], f
        n = FIRST_TILE + len(self.tiles)
        if n > LAST_TILE:
            raise SystemExit("make_scene_gfx: out of tiles (216-255)")
        self.index[tile] = n
        self.tiles.append(tile)
        return n, 0


TS = TileSet()


def art(rows, cmap):
    return [[cmap.get(ch, 0) for ch in r] for r in rows]


# --- Box background (72 x 56 px = 9 x 7 tiles) -------------------------------------
BW, BH = 72, 56
SX0, SY0, SW, SH = 4, 3, 64, 50          # scene area inside the frame
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def sky(x, y):
    t = y // 8                            # tile row inside the box
    lvl = BAYER[y % 4][x % 4]
    if t == 0:
        return 1 if lvl < 4 else 0        # panel dark with a few navy dots
    if t == 1:
        return 1 if lvl < 12 else 0       # navy
    if t == 2:
        return 2 if lvl < 8 else 1        # navy -> purple
    return 2


box = [[0] * BW for _ in range(BH)]
for y in range(SY0, SY0 + SH):
    for x in range(SX0, SX0 + SW):
        box[y][x] = sky(x, y)

# moon: a crescent (circle r 4 minus a circle shifted up-left)
MOON_X, MOON_Y = 59, 12
for dy in range(-4, 5):
    for dx in range(-4, 5):
        if dx * dx + dy * dy <= 12 and not ((dx + 2) ** 2 + (dy + 1) ** 2 <= 6):
            box[MOON_Y + dy][MOON_X + dx] = 3

# skyline: roof y per 8-px column (box x 0-7, 8-15, ..., 64-71)
ROOFS = [42, 35, 29, 40, 37, 30, 35, 40, 37]
LIT = {(2, 2)}                            # lit window(s) of a body tile, the rest are dim
for c, top in enumerate(ROOFS):
    for y in range(top, SY0 + SH):
        for x in range(max(c * 8, SX0), min(c * 8 + 8, SX0 + SW)):
            lx, ly = x % 8, y % 8
            win = lx in (2, 5) and ly in (2, 5) and y >= top + 2
            if win:
                box[y][x] = 3 if (lx, ly) in LIT else 1
            else:
                box[y][x] = 0

# frame (the panel has no left border line)
for x in range(3, 69):
    box[2][x] = box[53][x] = 1
for y in range(2, 54):
    box[y][3] = box[y][68] = 1


def box_tile(tx, ty):
    return [box[ty * 8 + j][tx * 8:tx * 8 + 8] for j in range(8)]


# full body tiles (rows above the bottom row, below the roof's tile) get flipped
# at run time; everything else is fixed
BODY_TILE = None
box_map, box_attr, body_cells = [], [], []
for ty in range(7):
    mrow, arow = [], []
    for tx in range(9):
        t = box_tile(tx, ty)
        top_tile = ROOFS[tx] // 8
        is_body = 1 <= tx <= 7 and ty < 6 and (ty > top_tile or ROOFS[tx] == ty * 8)
        n, f = TS.add(t, flips=False)
        if is_body:
            body_cells.append((tx, ty))
            if BODY_TILE is None:
                BODY_TILE = n
            assert n == BODY_TILE, "all body cells must use the same tile"
        mrow.append(n)
        arow.append(PAL_SCENE | BANK1 | f)
    box_map.append(mrow)
    box_attr.append(arow)
BG_TILES = len(TS.tiles)

# --- Sprite tiles -------------------------------------------------------------------
# Mascot (12 x 11): o outline, ; body, e eye, m mouth. Placed at
# x 2-13 of a 16 x 16 block, rows 0-10; the right half is the left half X-flipped.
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
    px = [[0] * 16 for _ in range(16)]
    for y, r in enumerate(MASCOT):
        for x, ch in enumerate(r):
            v = {"o": 1, ";": 2, "e": 1, "m": 3}.get(ch, 0)
            if blink and ch == "e":
                v = 2
            px[y][x + 2] = v
    if blink:
        for x in range(4, 8):
            px[4][x + 2] = 1
    if arms:                       # both arms up (hits)
        for side in (0, 1):
            pts = [(1, 2), (1, 3), (1, 4)]
            hand = [(0, 0), (1, 0), (0, 1), (1, 1)]
            for x, y in pts:
                px[y][x if side == 0 else 15 - x] = 1
            for x, y in hand:
                px[y][x if side == 0 else 15 - x] = 2
    for y in range(16):
        assert px[y] == px[y][::-1], "mascot must be symmetric"
    return px


def sub(px, tx, ty):
    return [row[tx * 8:tx * 8 + 8] for row in px[ty * 8:ty * 8 + 8]]


mascot_top = []
for arms in (False, True):
    for blink in (False, True):
        mascot_top.append(TS.add(sub(mascot_block(blink, arms), 0, 0))[0])
mascot_bottom = TS.add(sub(mascot_block(), 0, 1))[0]

# Equalizer bars: 6 px wide at x 1-6, heights 2/4/6/8 with a light top row,
# plus a full bar without the light row (lower half under an upper sprite).
eq_tiles = []
for h in (2, 4, 6, 8):
    t = [[0] * 8 for _ in range(8)]
    for y in range(8 - h, 8):
        for x in range(1, 7):
            t[y][x] = 2 if y == 8 - h else 1
    eq_tiles.append(TS.add(t)[0])
t = [[1 if 1 <= x <= 6 else 0 for x in range(8)] for _ in range(8)]
eq_full = TS.add(t)[0]

# Emote bubbles: 16 x 8 (2 sprites; right = left X-flipped unless it isn't
# symmetric). 1 outline, 2 white, 3 accent.
BUBBLE = [
    "...1111111111...",
    "..122222222221..",
    "..122222222221..",
    "..122222222221..",
    "..122222222221..",
    "..122222222221..",
    "...1111111111...",
    ".......11.......",
]
EMOTES = {          # content drawn over the bubble interior (x 3-12, rows 1-5)
    "EXCLAIM": ["....33....", "....33....", "....33....", "..........", "....33...."],
    "NOTE": ["....11....", "....1.1...", "....1.....", "..111.....", "..11......"],
    "HEART": ["..33..33..", ".33333333.", "..333333..", "...3333...", "....33...."],
}
emote_tiles = []
for name, content in EMOTES.items():
    px = [[int(c) if c != "." else 0 for c in r] for r in BUBBLE]
    for y, r in enumerate(content):
        for x, ch in enumerate(r):
            if ch != ".":
                px[y + 1][x + 3] = int(ch)
    left = TS.add(sub(px, 0, 0))[0]
    right_px = sub(px, 1, 0)
    if hflip(tuple(tuple(r) for r in right_px)) == TS.tiles[left - FIRST_TILE]:
        emote_tiles.append((left, left, XFLIP))
    else:
        emote_tiles.append((left, TS.add(right_px)[0], 0))

# Stars: a dot and a small plus, centered on (1, 1)
star_dot = TS.add([[2 if (x, y) == (1, 1) else 0 for x in range(8)] for y in range(8)])[0]
star_plus = TS.add([[2 if (x, y) in ((1, 1), (0, 1), (2, 1), (1, 0), (1, 2)) else 0
                     for x in range(8)] for y in range(8)])[0]

# --- Sprite layout ----------------------------------------------------------------
BOX_X, BOX_Y = 88 + SX0, 16 + SY0      # screen position of the scene area (92, 19)
MASCOT_X = BOX_X + 24                  # 16-px block, art at x 26-37 of the scene
MASCOT_Y = BOX_Y + SH - 13             # block top at rest (feet at scene row 47)
EQ_X = BOX_X                           # bar i at EQ_X + 8 i
EQ_Y_LOW = BOX_Y + SH - 8
EQ_Y_HIGH = BOX_Y + SH - 16
STARS = [(5, 4, 0), (14, 10, 40), (22, 3, 70), (33, 7, 20),
         (41, 13, 95), (60, 17, 60), (9, 18, 110), (28, 15, 85)]   # x, y, phase
STAR_PLUS = {2, 5}                     # these stars sparkle (plus shape) now and then


# --- Preview (optional) -----------------------------------------------------------------
def preview(path):
    from PIL import Image
    hexc = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    img = Image.new("RGB", (BW, BH))
    for ty in range(7):
        for tx in range(9):
            t = TS.tiles[box_map[ty][tx] - FIRST_TILE]
            for j in range(8):
                for i in range(8):
                    img.putpixel((tx * 8 + i, ty * 8 + j), hexc(BG_PAL[t[j][i]]))

    def put(tile_n, x, y, pal, flip=0):
        t = TS.tiles[tile_n - FIRST_TILE]
        if flip & XFLIP:
            t = hflip(t)
        for j in range(8):
            for i in range(8):
                v = t[j][i]
                px, py = x - 88 + i, y - 16 + j
                if v and 0 <= px < BW and 0 <= py < BH:
                    img.putpixel((px, py), hexc(OBJ_PALS[pal][1][v]))
    for i, (x, y, _) in enumerate(STARS):
        put(star_plus if i in STAR_PLUS else star_dot, BOX_X + x - 1, BOX_Y + y - 1, 2)
    for i, h in enumerate([3, 5, 9, 4, 12, 6, 7, 2]):
        pal = 3 if i < 4 else 4 if i < 6 else 5
        q = h // 2
        if q > 4:
            put(eq_full, EQ_X + 8 * i, EQ_Y_LOW, pal)
            put(eq_tiles[q - 5], EQ_X + 8 * i, EQ_Y_HIGH, pal)
        elif q:
            put(eq_tiles[q - 1], EQ_X + 8 * i, EQ_Y_LOW, pal)
    my = MASCOT_Y - 3
    put(mascot_top[2], MASCOT_X, my, 1)
    put(mascot_top[2], MASCOT_X + 8, my, 1, XFLIP)
    put(mascot_bottom, MASCOT_X, my + 8, 1)
    put(mascot_bottom, MASCOT_X + 8, my + 8, 1, XFLIP)
    left, right, flip = emote_tiles[0]
    put(left, MASCOT_X, my - 8, 2)
    put(right, MASCOT_X + 8, my - 8, 2, flip)
    img.resize((BW * 4, BH * 4), Image.NEAREST).save(path)


# --- Output -----------------------------------------------------------------------------
def db(data, per=16):
    return ["    db " + ", ".join(f"${b & 0xFF:02X}" for b in data[i:i + per])
            for i in range(0, len(data), per)]


inc = [
    "; Generated by gfx/scene/make_scene_gfx.py. Do not edit.",
    "IF !DEF(SCENE_GFX_INC)",
    "DEF SCENE_GFX_INC EQU 1",
    "",
    f"DEF SCENE_FIRST_TILE EQU {FIRST_TILE}",
    f"DEF SCENE_TILE_COUNT EQU {len(TS.tiles)}   ; {BG_TILES} background + {len(TS.tiles) - BG_TILES} sprite",
    f"DEF SCENE_PAL_BG EQU {PAL_SCENE}",
    f"DEF SCENE_ATTR_BG EQU ${PAL_SCENE | BANK1:02X}",
    f"DEF SCENE_ATTR_BANK1 EQU ${BANK1:02X}",
]
for i, (name, _) in enumerate(OBJ_PALS):
    inc.append(f"DEF {name} EQU {i}")
inc += [
    "",
    "; sprite tiles",
    f"DEF T_MASCOT_TOP EQU {mascot_top[0]}        ; + 1 blink, + 2 arms up, + 3 both",
    f"DEF T_MASCOT_BOTTOM EQU {mascot_bottom}",
    f"DEF T_EQ_2 EQU {eq_tiles[0]}               ; bar heights 2, 4, 6, 8 px",
    f"DEF T_EQ_FULL EQU {eq_full}            ; 8 px without the light top row",
    f"DEF T_STAR_DOT EQU {star_dot}",
    f"DEF T_STAR_PLUS EQU {star_plus}",
    f"DEF T_BODY EQU {BODY_TILE}              ; skyline body tile (flipped at run time)",
    f"DEF NUM_BODY_CELLS EQU {len(body_cells)}",
    f"DEF NUM_STARS EQU {len(STARS)}",
    "; window map addresses of the skyline body cells",
] + [f"DEF BODY_CELL_{i} EQU ${0x9C00 + (ty + 2) * 32 + tx:04X}" for i, (tx, ty) in enumerate(body_cells)] + [
    "",
    "; screen positions (pixels) of the sprites, not OAM coordinates",
    f"DEF SCENE_BOX_X EQU {BOX_X}",
    f"DEF SCENE_BOX_Y EQU {BOX_Y}",
    f"DEF SCENE_BOX_W EQU {SW}",
    f"DEF SCENE_BOX_H EQU {SH}",
    f"DEF MASCOT_X EQU {MASCOT_X}",
    f"DEF MASCOT_Y EQU {MASCOT_Y}",
    f"DEF EQ_X EQU {EQ_X}",
    f"DEF EQ_Y_LOW EQU {EQ_Y_LOW}",
    f"DEF EQ_Y_HIGH EQU {EQ_Y_HIGH}",
    "",
    "; sky color (BG palette 4 color 2)",
    f"DEF RGB_SKY EQU ${rgb555(SKY):04X}",
    f"DEF RGB_SKY_DEEP EQU ${rgb555(SKY_DEEP):04X}",
    "",
    "ENDC",
]
for x in [mascot_top[i] for i in range(4)]:
    assert x == mascot_top[0] + mascot_top.index(x)
assert eq_tiles == list(range(eq_tiles[0], eq_tiles[0] + 4))

asm = [
    "; Generated by gfx/scene/make_scene_gfx.py. Do not edit.",
    "",
    "; Loaded by SceneInit only (it maps this bank, then restores the song bank).",
    'SECTION "Scene graphics", ROMX',
    "",
    "; OBJ palettes 0-5",
    "SceneOBJPalettes::",
]
for name, cols in OBJ_PALS:
    asm.append(f"    dw {', '.join(f'${rgb555(c):04X}' for c in cols)}  ; {name}")
asm += ["", f"; {len(TS.tiles)} tiles for VRAM bank 1, from tile {FIRST_TILE}", "SceneTiles::"]
asm += db([b for t in TS.tiles for b in encode(t)])
asm.append("SceneTilesEnd::")
asm += ["", "; Box map: window $9C00 rows 2-8, columns 0-8 (9 x 7), then attributes", "SceneBoxMap::"]
asm += db([t for r in box_map for t in r], 9)
asm.append("SceneBoxAttr::")
asm += db([a for r in box_attr for a in r], 9)
asm += [
    "",
    "; Used while a song plays (its bank is mapped): ROM0.",
    'SECTION "Scene tables", ROM0',
    "",
    "; BG palette 4 (the box), RGB555",
    "SceneBGPalette::",
    f"    dw {', '.join(f'${rgb555(c):04X}' for c in BG_PAL)}",
]
asm += ["", "; Emotes (EMOTE_*): left tile, right tile, right attribute flip bits", "SceneEmoteTiles::"]
asm += db([b for e in emote_tiles for b in e], 3)
asm += ["", "; Stars: OAM y, OAM x, twinkle phase, sparkles (1 = plus shape sometimes)", "SceneStars::"]
for i, (x, y, ph) in enumerate(STARS):
    asm.append(f"    db {BOX_Y + y - 1 + 16}, {BOX_X + x - 1 + 8}, {ph}, {int(i in STAR_PLUS)}")

OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_INC.write_text("\n".join(inc) + "\n")
OUT_ASM.write_text("\n".join(asm) + "\n")
if PREVIEW:
    preview(PREVIEW)
print(f"{len(TS.tiles)} scene tiles ({BG_TILES} background, {len(TS.tiles) - BG_TILES} sprite), "
      f"{FIRST_TILE}-{FIRST_TILE + len(TS.tiles) - 1}")
