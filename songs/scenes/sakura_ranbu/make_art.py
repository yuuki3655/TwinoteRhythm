#!/usr/bin/env python3
"""Draw the Sakura Ranbu scene's art (original pixel art): box.png (a
crimson night sky, a five-storied pagoda on a hill, distant mountains and
a cherry tree in bloom) and sprites.png (the moon and two petals).
tools/scenegfx.py converts them during the build; this script only needs to
run again after editing the drawings below.

Usage: python3 make_art.py [--preview PNG]   (needs Pillow)
"""
import math
import pathlib
import sys

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent

# BG palette 4: panel and frame as every scene; the script changes the sky
# (2) by section, and the blossoms (3) in the break.
PANEL, NAVY, SKY, BLOSSOM = (12, 14, 34), (38, 46, 102), (184, 24, 56), (248, 150, 184)
BG_PAL = [PANEL, NAVY, SKY, BLOSSOM]


def save(img, palette, name):
    flat = [c for rgb in palette for c in rgb]
    img.putpalette(flat + [0] * (768 - len(flat)))
    img.save(HERE / name)


# --- box: 72 x 56, scene area x 4-67, y 3-52 inside a navy frame -----------------
# The picture is laid out on the 8x8 tile grid so that tiles repeat: the
# blossom texture and the canopy's edges have a period of 8 px, every
# storey of the pagoda is one tile row, and the pagoda is symmetric about
# a tile edge (its right half is its left half flipped). The box has 40
# scene tiles to share with the sprites.
W, H = 72, 56
X0, Y0, X1, Y1 = 4, 3, 67, 52
GROUND = 47                                   # ground from this row down

# Blossom texture (8x8, repeats): 3 blossom, 2 a speck of sky, 1 a twig.
TEXTURE = ["33323333",
           "33331233",
           "23333333",
           "13333332",
           "33233313",
           "33313333",
           "33333323",
           "32333333"]
CANOPY_RIGHT = 32                             # canopy: x < 32 + scallop
CANOPY_BOTTOM = 20                            # canopy: y < 20 + scallop
SCALLOP = [0, 2, 3, 3, 2, 0, -1, -1]          # one 8 px lobe


def canopy(x, y):
    """Lobes along the right edge and the bottom; one lobe reaches further
    right in tile row 0, and the bottom rises after x = 24."""
    right = (40 if y < 8 else CANOPY_RIGHT) + SCALLOP[y % 8]
    bottom = (CANOPY_BOTTOM if x < 24 else 13) + SCALLOP[x % 8]
    return x < right and y < bottom


# The trunk (leaning right, wider at the root) and two branches that go
# up into the canopy.
def trunk(x, y):
    if y >= GROUND:
        return False
    if y >= 17:
        c = 9 + (GROUND - y) // 6
        w = 4 if y >= 38 else 3
        if c <= x < c + w:
            return True
        return y >= GROUND - 3 and abs(x - c - 1) <= 4 - (GROUND - y)   # roots
    for (bx, by), (ex, ey) in [((15, 24), (27, 12))]:
        if ey <= y <= by:
            t = (y - by) / (ey - by)
            if abs(x - (bx + (ex - bx) * t)) < 1.2:
                return True
    return False


# The pagoda, centred on the tile edge x = 56: the spire in tile row 0,
# a storey per tile row 1-5 (the roof's eaves turned up at the tips, then
# the body), narrower for the top two storeys.
PAGODA_MID = 56


def pagoda(x, y):
    dx = x - PAGODA_MID if x >= PAGODA_MID else PAGODA_MID - 1 - x   # 0 at the centre pair
    if y < 8:                                 # spire (sorin) with rings
        return y >= 3 and (dx == 0 or (dx == 1 and y in (4, 6)))
    if y >= GROUND:
        return True
    row, ly = divmod(y, 8)
    eave = 6 if row <= 2 else 8
    body = 2 if row <= 2 else 3
    if ly == 0:
        return dx <= eave - 4                 # roof
    if ly == 1:
        return dx <= eave - 2
    if ly == 2:
        return dx <= eave - 1 or (dx == eave)       # eaves, tips turned up
    if ly == 3:
        return dx <= eave - 2
    if ly == 5:
        return dx <= body and dx != 1         # a window on each side
    return dx <= body                         # the storey's body


def box_pixel(x, y):
    if not (X0 - 1 <= x <= X1 + 1 and Y0 - 1 <= y <= Y1 + 1):
        return 0
    if x in (X0 - 1, X1 + 1) or y in (Y0 - 1, Y1 + 1):
        return 1                              # frame
    if y >= GROUND:                           # ground, with fallen petals
        return 3 if (x % 8, y % 8) in ((2, 0), (6, 2), (3, 4), (7, 6)) and y < Y1 - 1 else 1
    if canopy(x, y):
        return int(TEXTURE[y % 8][x % 8])
    if trunk(x, y) or (x >= 40 and pagoda(x, y)):
        return 1
    return 2


box = Image.new("P", (W, H))
box.putdata([box_pixel(x, y) for y in range(H) for x in range(W)])
save(box, BG_PAL, "box.png")

# --- sprites: 16 px wide sheet, 8x8 tiles row by row ------------------------------
# palette groups: 0 moon, 1 petals, 2 petals (deeper pink)
OBJ_PAL = [
    (0, 0, 0), (232, 200, 136), (255, 240, 200), (255, 255, 244),     # 0 moon
    (0, 0, 0), (232, 96, 144), (255, 176, 208), (255, 236, 244),      # 1 petal
    (0, 0, 0), (224, 104, 152), (255, 160, 200), (255, 224, 236),     # 2 petal
]
MOON = [
    "................",
    "......2222......",
    "....22333322....",
    "...2333333332...",
    "..233333333332..",
    "..233313333332..",
    ".23333111333332.",
    ".23333311333332.",
    ".23333333333332.",
    ".23333333331132.",
    ".23333333311332.",
    "..233333333332..",
    "..223333333322..",
    "...2223333222...",
    ".....222222.....",
    "................",
]
PETALS = [
    ["........",
     "...12...",
     "..1232..",
     "..1332..",
     "...32...",
     "...2....",
     "........",
     "........"],
    ["........",
     "........",
     "...21...",
     "..2331..",
     "...32...",
     "........",
     "........",
     "........"],
]


def put(img, ox, oy, rows, group):
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in "123":
                img.putpixel((ox + x, oy + y), group * 4 + int(ch))


sheet = Image.new("P", (16, 24))
put(sheet, 0, 0, MOON, 0)                      # tiles 0-3 (rows of 2)
put(sheet, 0, 16, PETALS[0], 1)                # tile 4
# tile 5: in palette 2, so that scenegfx exports it (up to the highest one used);
# the scene draws both petals in either pink
put(sheet, 8, 16, PETALS[1], 2)
save(sheet, OBJ_PAL, "sprites.png")

if "--preview" in sys.argv:                    # the box with the moon and petals, 4x
    out = pathlib.Path(sys.argv[sys.argv.index("--preview") + 1])
    rgb = box.convert("RGB")
    rgb.putpalette = None
    pix = rgb.load()
    for y in range(H):
        for x in range(W):
            pix[x, y] = BG_PAL[box.getpixel((x, y))]

    def blit(tx, ty, w, h, dx, dy, group=None):
        for y in range(h):
            for x in range(w):
                i = sheet.getpixel((tx + x, ty + y))
                if i % 4:
                    g = i // 4 if group is None else group
                    pix[dx + x, dy + y] = OBJ_PAL[g * 4 + i % 4]
    blit(0, 0, 16, 16, 37, 5)                  # moon
    for i, (px, py) in enumerate([(30, 24), (44, 9), (20, 34), (58, 30), (8, 40), (40, 40)]):
        blit(8 * (i % 2), 16, 8, 8, px, py, 1 + i % 2)
    rgb.resize((W * 4, H * 4), Image.NEAREST).save(out)
