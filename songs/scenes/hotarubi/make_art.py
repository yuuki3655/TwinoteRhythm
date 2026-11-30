#!/usr/bin/env python3
"""Draw the Hotarubi scene's art (original pixel art): box.png (a garden pond
at night: the sky with a few stars, a tree line on the far shore, the water
with the sky's shimmer on it, a stone lantern on the near bank and reeds)
and sprites.png (the moon, its reflection, a firefly and a ripple).
tools/scenegfx.py converts them during the build; this script only needs to
run again after editing the drawings below.

Usage: python3 make_art.py [--preview PNG]   (needs Pillow)
"""
import pathlib
import sys

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent

# BG palette 4: panel and frame as every scene. The script changes the sky
# (2: also its shimmer on the water) and the light (3: the stars and the
# lantern's fire) from dusk to dawn.
PANEL, NAVY, SKY, LIGHT = (12, 14, 34), (38, 46, 102), (150, 96, 150), (255, 216, 120)
BG_PAL = [PANEL, NAVY, SKY, LIGHT]


def save(img, palette, name):
    flat = [c for rgb in palette for c in rgb]
    img.putpalette(flat + [0] * (768 - len(flat)))
    img.save(HERE / name)


# --- box: 72 x 56, scene area x 4-67, y 3-52 inside a navy frame -----------------
# Laid out on the 8x8 tile grid so that tiles repeat (the box has 40 scene
# tiles to share with the sprites): the sky and the water are plain or
# periodic, the water's shimmer is symmetric in every tile, and the lantern
# stands on the tile edge x = 16, so its right half is its left half flipped.
W, H = 72, 56
X0, Y0, X1, Y1 = 4, 3, 67, 52
SHORE = 30                                    # water from this row down
BANK = 48                                     # the near bank from this row down

# Stars: two tiles' worth (a star at the same spot of its tile), kept off the
# frame's tiles and the lantern's.
STAR_TILES = {(3, 1): (2, 3), (5, 1): (5, 5), (7, 1): (2, 3),
              (4, 2): (5, 5), (6, 2): (2, 3)}   # (column, row): spot in the tile


def star(x, y):
    return STAR_TILES.get((x // 8, y // 8)) == (x % 8, y % 8)


# The far shore: a tree line of rounded crowns on a low bank; every other
# tile is the one before it flipped, so it has a 16 px period on one tile.
CROWNS = [1, 2, 3, 3, 4, 4, 3, 2]


def far_shore(x, y):
    i = x % 16
    h = CROWNS[i] if i < 8 else CROWNS[15 - i]
    return 27 - h <= y < SHORE


# Water: the sky's shimmer, symmetric in every tile; the same tile in both
# rows of open water, a last glint under the far shore.
SHIMMER = ["........", "..2222..", "........", "........",
           "2......2", "........", "...22...", "........"]
FAR_GLINT = {30: "........", 31: "...22..."}


def water(x, y):
    row = FAR_GLINT.get(y) or SHIMMER[y % 8]
    return 2 if row[x % 8] == "2" else 0


# The stone lantern (a kasuga-doro), standing on the near bank: (first row,
# last row, half width) of each part, about the tile edge x = 16, so it
# stands against the sky, the far shore and the water; the fire box has a
# lit window.
LANTERN_MID = 16
LANTERN = [
    (13, 13, 0), (14, 15, 1),                 # finial (hoju)
    (16, 16, 2), (17, 17, 4), (18, 18, 6),    # roof (kasa)
    (19, 19, 8), (20, 20, 5),                 # eaves, underside
    (21, 27, 4),                              # fire box (hibukuro)
    (28, 28, 6), (29, 29, 5),                 # platform (chudai)
    (30, 34, 1), (35, 35, 2), (36, 41, 1),    # pillar (sao) with a ring
    (42, 42, 3), (43, 45, 4), (46, 47, 6),    # base (kiso)
]


def lantern(x, y):
    """0 nothing, 1 stone, 3 the lit window."""
    dx = x - LANTERN_MID if x >= LANTERN_MID else LANTERN_MID - 1 - x
    if y == 18 and dx == 8:                   # the eaves' tips turn up
        return 1
    if 22 <= y <= 26 and dx <= 2:
        return 3
    for top, bottom, half in LANTERN:
        if top <= y <= bottom and dx <= half:
            return 1
    return 0


# Reeds in the right-hand corner: (x, top, lean) of each blade; cattails
# (2 px wide heads) on two of them.
REEDS = [(57, 36, 0), (59, 33, 1), (61, 38, 0), (62, 32, -1), (64, 35, 0), (66, 33, 0)]
CATTAILS = {59, 66}


def reeds(x, y):
    for bx, top, lean in REEDS:
        if y < top:
            continue
        px = bx + (lean if y < top + 5 else 0)
        if x == px or (bx in CATTAILS and top <= y < top + 5 and x == px - 1):
            return True
    return False


def tuft(x, y):
    """Grass on the near bank's edge (not next to the lantern's base, whose
    tiles are mirrored)."""
    if 8 <= x <= 23:
        return False
    return (y == BANK - 1 and x % 8 in (0, 4, 5, 6)) or (y == BANK - 2 and x % 8 == 5)


def box_pixel(x, y):
    if not (X0 - 1 <= x <= X1 + 1 and Y0 - 1 <= y <= Y1 + 1):
        return 0
    if x in (X0 - 1, X1 + 1) or y in (Y0 - 1, Y1 + 1):
        return 1                              # frame
    lit = lantern(x, y)
    if lit:
        return lit
    if y >= BANK or reeds(x, y) or tuft(x, y):
        return 1
    if y >= SHORE:
        return water(x, y)
    if far_shore(x, y):
        return 1
    return 3 if star(x, y) else 2


box = Image.new("P", (W, H))
box.putdata([box_pixel(x, y) for y in range(H) for x in range(W)])
save(box, BG_PAL, "box.png")

# --- sprites: 16 px wide sheet, 8x8 tiles row by row ------------------------------
# palette groups: 0 moon, 1 reflection, 2 firefly (bright), 3 firefly (dim),
# 4 ripple
OBJ_PAL = [
    (0, 0, 0), (214, 196, 150), (248, 236, 190), (255, 255, 236),     # 0 moon
    (0, 0, 0), (120, 116, 110), (214, 204, 160), (255, 248, 210),     # 1 reflection
    (0, 0, 0), (120, 190, 60), (210, 250, 110), (255, 255, 210),      # 2 firefly
    (0, 0, 0), (40, 84, 44), (84, 140, 60), (150, 200, 90),           # 3 firefly, dim
    (0, 0, 0), (60, 70, 120), (130, 140, 190), (200, 210, 240),       # 4 ripple
]
MOON = [
    "................",
    "................",
    "................",
    "......2222......",
    ".....233332.....",
    "....23313332....",
    "....23113332....",
    "....23333332....",
    "....23333132....",
    "....22333322....",
    ".....233332.....",
    "......2222......",
    "................",
    "................",
    "................",
    "................",
]
REFLECTION = [  # two tiles: the moon's light broken up by the water
    ["..1221..",
     "........",
     ".123321.",
     "........",
     "...22...",
     "........",
     "..1331..",
     "........"],
    ["...12...",
     "........",
     "..1231..",
     "........",
     ".12221..",
     "........",
     "...31...",
     "........"],
]
FIREFLY = [  # bright: a glow around a light; dim: the light alone
    ["........",
     "........",
     "...1....",
     "..121...",
     ".12321..",
     "..121...",
     "...1....",
     "........"],
    ["........",
     "........",
     "........",
     "...2....",
     "..232...",
     "...2....",
     "........",
     "........"],
]
RIPPLE = [  # small: a whole ring; large: its left half (the right half flipped)
    ["........",
     "........",
     "..1221..",
     ".2....2.",
     "..1221..",
     "........",
     "........",
     "........"],
    ["........",
     "....1222",
     "..22....",
     ".2......",
     "..22....",
     "....1222",
     "........",
     "........"],
]


def put(img, ox, oy, rows, group):
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in "123":
                img.putpixel((ox + x, oy + y), group * 4 + int(ch))


sheet = Image.new("P", (16, 40))
put(sheet, 0, 0, MOON, 0)                      # tiles 0-3 (rows of 2)
put(sheet, 0, 16, REFLECTION[0], 1)            # tile 4
put(sheet, 8, 16, REFLECTION[1], 1)            # tile 5
put(sheet, 0, 24, FIREFLY[0], 2)               # tile 6
put(sheet, 8, 24, FIREFLY[1], 3)               # tile 7
put(sheet, 0, 32, RIPPLE[0], 4)                # tile 8
put(sheet, 8, 32, RIPPLE[1], 4)                # tile 9
save(sheet, OBJ_PAL, "sprites.png")

if "--preview" in sys.argv:                    # the box with some sprites, 4x
    out = pathlib.Path(sys.argv[sys.argv.index("--preview") + 1])
    rgb = Image.new("RGB", (W, H))
    pix = rgb.load()
    for y in range(H):
        for x in range(W):
            pix[x, y] = BG_PAL[box.getpixel((x, y))]

    def blit(tx, ty, w, h, dx, dy, behind=False, flip=False):
        for y in range(h):
            for x in range(w):
                i = sheet.getpixel((tx + (w - 1 - x if flip else x), ty + y))
                if i % 4 and not (behind and box.getpixel((dx + x, dy + y))):
                    pix[dx + x, dy + y] = OBJ_PAL[i]
    blit(0, 0, 16, 16, 36, 0)                  # moon
    for i, (dy, wob) in enumerate([(32, 0), (38, 1)]):
        blit(8 * (i % 2), 16, 8, 8, 40 + wob, dy, behind=True)
    for i, (px, py) in enumerate([(24, 26), (40, 22), (30, 36), (50, 30), (8, 30), (56, 22)]):
        blit(8 * (i % 2), 24, 8, 8, px, py)
    blit(8, 32, 8, 8, 26, 40, behind=True)     # a large ripple
    blit(8, 32, 8, 8, 34, 40, behind=True, flip=True)
    rgb.resize((W * 4, H * 4), Image.NEAREST).save(out)
