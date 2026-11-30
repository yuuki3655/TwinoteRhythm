#!/usr/bin/env python3
"""Draw the Ikazuchi scene's art (original pixel art): box.png (storm clouds
over a castle keep on its stone wall, a moat, a torii on the far bank and
a festival rope of lanterns tied to the castle) and sprites.png (Raijin's
drum: a taiko head with a mitsudomoe, a paper lantern, two raindrops and a
lightning bolt).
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
# (2) by section and flashes it for lightning; 3 is the lit windows.
PANEL, NAVY, SKY, LIGHT = (12, 14, 34), (38, 46, 102), (72, 64, 132), (255, 200, 96)
BG_PAL = [PANEL, NAVY, SKY, LIGHT]


def save(img, palette, name):
    flat = [c for rgb in palette for c in rgb]
    img.putpalette(flat + [0] * (768 - len(flat)))
    img.save(HERE / name)


# --- box: 72 x 56, scene area x 4-67, y 3-52 inside a navy frame -----------------
# Laid out on the 8x8 tile grid so that tiles repeat: the clouds' lobes have
# a period of 16 px, the castle is symmetric about the tile edge x = 48 (its
# left half flipped is its right half), the stone wall's joints and the
# moat's ripples have a period of 8 px. The box shares 40 scene tiles with
# the sprites.
W, H = 72, 56
X0, Y0, X1, Y1 = 4, 3, 67, 52
MID = 48                                      # the castle's axis
WALL_TOP, MOAT_Y = 40, 48                     # the stone wall, the moat

# The storm clouds: a solid band whose underside hangs in 16 px lobes,
# with a few ragged wisps below it.
LOBE = [2, 3, 4, 5, 5, 5, 4, 3, 2, 2, 1, 1, 1, 1, 1, 2]


def cloud(x, y):
    bottom = 8 + LOBE[x % 16]
    if y < bottom:
        return True
    wisp = (x + 6) % 16                       # a wisp under every lobe's gap
    return y == bottom + 1 and 3 <= wisp <= 9 and (wisp + y) % 3 != 0


# The castle keep: three storeys, each a hipped roof whose eaves turn up at
# the tips, over a body with lit windows; shachihoko (the roof's fish) at
# the ends of the top ridge. (roof top y, ridge, eave, body half-widths,
# body rows)
TIERS = [(17, 2, 7, 4, 3), (24, 5, 11, 8, 4), (32, 8, 15, 12, 4)]


def keep(dx, y):
    """None outside the keep, else the color (1 navy, 3 window)."""
    if y == 16 and dx == 2:                   # shachihoko
        return 1
    for top, ridge, eave, body, rows in TIERS:
        ly = y - top
        if ly == 0:
            return 1 if dx <= ridge else None
        if ly == 1:
            return 1 if dx <= (ridge + eave) // 2 or dx == eave else None   # tip up
        if ly == 2:
            return 1 if dx <= eave else None
        if ly == 3:
            return 1 if dx <= eave - 2 else None
        if 4 <= ly < 4 + rows:
            if dx > body:
                return None
            if ly in (5, 6) and dx % 3 == 1 and dx < body:
                return 3                      # windows
            return 1
    return None


def wall_hw(y):
    """The stone wall's half-width: it flares out at the foot."""
    t = (y - WALL_TOP) / (MOAT_Y - 1 - WALL_TOP)
    return 12 + round(7 * t ** 1.8)


def wall(dx, y):
    if dx > wall_hw(y):
        return None
    # stone joints (panel color): courses of 3 rows, the stones staggered;
    # the joints under a course are dashes, so the stones read as blocks
    course, row = divmod(y - WALL_TOP, 3)
    seam = (dx + 4 * course) % 8
    if row == 2 and 1 <= seam <= 5 or row < 2 and seam == 0 and course > 0:
        return 0
    return 1


# The festival rope: from the left of the picture to the middle storey's
# eave tip, sagging; the lanterns (sprites) hang from it.
ROPE_X0, ROPE_Y0, ROPE_X1, ROPE_Y1, ROPE_SAG = 4, 17, 37, 25, 5


def rope_y(x):
    t = (x - ROPE_X0) / (ROPE_X1 - ROPE_X0)
    return round(ROPE_Y0 + (ROPE_Y1 - ROPE_Y0) * t + ROPE_SAG * 4 * t * (1 - t))


# A torii on the far bank, symmetric about the tile edge x = 16: the top
# beam (kasagi) with upturned ends, the tie beam (nuki), two pillars.
TORII_MID = 16


def torii(x, y):
    dx = x - TORII_MID if x >= TORII_MID else TORII_MID - 1 - x
    if y == 32:
        return dx == 7
    if y == 33:
        return dx <= 7
    if y == 34:
        return dx <= 6
    if y == 35:
        return dx == 0 or dx in (4, 5)
    if y == 36:
        return dx <= 6
    return 37 <= y < MOAT_Y and dx in (4, 5)


def box_pixel(x, y):
    if not (X0 - 1 <= x <= X1 + 1 and Y0 - 1 <= y <= Y1 + 1):
        return 0
    if x in (X0 - 1, X1 + 1) or y in (Y0 - 1, Y1 + 1):
        return 1                              # frame
    if y >= MOAT_Y:                           # the moat: sky in the water
        if y == MOAT_Y or y == Y1:
            return 1
        return 1 if (x + 3 * (y - MOAT_Y)) % 8 < 2 else 2
    if cloud(x, y):
        return 1
    if torii(x, y):
        return 1
    dx = x - MID if x >= MID else MID - 1 - x
    if y >= WALL_TOP:
        c = wall(dx, y)
        if c is not None:
            return c
        return 1 if y == MOAT_Y - 1 else 2    # the far bank
    c = keep(dx, y)
    if c is not None:
        return c
    if ROPE_X0 <= x <= ROPE_X1 and y == rope_y(x):
        return 1
    return 2


box = Image.new("P", (W, H))
box.putdata([box_pixel(x, y) for y in range(H) for x in range(W)])
save(box, BG_PAL, "box.png")

# --- sprites: 16 px wide sheet, 8x8 tiles row by row ------------------------------
# tiles: 0-3 drum (top left, top right, bottom left, bottom right),
# 4 lantern, 5 raindrop, 6 small raindrop, 7 bolt top, 8 bolt middle,
# 9 bolt bottom.
# palette groups: 0 rain, 1 lantern, 2 lightning, 3 drum (the script loads a
# bright drum palette, 4, from the scene file)
OBJ_PAL = [
    (0, 0, 0), (120, 140, 200), (176, 196, 240), (232, 240, 255),     # 0 rain
    (0, 0, 0), (72, 16, 24), (232, 48, 32), (255, 208, 96),           # 1 lantern
    (0, 0, 0), (168, 136, 255), (255, 248, 160), (255, 255, 255),     # 2 lightning
    (0, 0, 0), (56, 16, 24), (160, 32, 32), (232, 176, 64),           # 3 drum
]


def drum():
    """16x16: a taiko head (rim 1, skin 2) with a mitsudomoe (3): three
    commas, each a round head near the middle with a tail that sweeps
    clockwise round the outside and thins."""
    c = 7.5
    g = [["2"] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            r = math.hypot(x - c, y - c)
            if r > 7.6:
                g[y][x] = "."
            elif r > 6.6:
                g[y][x] = "1"
    for k in range(3):
        hk = math.radians(k * 120 - 90)
        hx, hy = c + 2.4 * math.cos(hk), c + 2.4 * math.sin(hk)
        for y in range(16):
            for x in range(16):
                if math.hypot(x - hx, y - hy) <= 1.35:
                    g[y][x] = "3"
        for i in range(201):                   # the tail: radius 3.5 -> 5.5 over 130 degrees
            t = i / 200
            a = hk + math.radians(130) * t
            rr = 3.5 + 2.0 * t
            for w in ([0, -1] if 130 * t < 45 else [0]):
                x = round(c + (rr + w) * math.cos(a))
                y = round(c + (rr + w) * math.sin(a))
                if g[y][x] == "2":
                    g[y][x] = "3"
    return ["".join(row) for row in g]


LANTERN = ["...11...",
           "..1221..",
           ".223322.",
           ".233332.",
           ".223322.",
           "..1221..",
           "...11...",
           "........"]
RAIN = ["......1.",
        "......2.",
        ".....2..",
        ".....3..",
        "....3...",
        "........",
        "........",
        "........"]
RAIN_SMALL = ["........",
              "........",
              ".....1..",
              ".....2..",
              "....3...",
              "........",
              "........",
              "........"]
# the bolt, 8 x 24: a zigzag core (3) in a yellow (2) and violet (1) glow;
# the core crosses the tile edges at the same x so the tiles join.
BOLT = ["...13...",
        "...32...",
        "..132...",
        "..32....",
        ".132....",
        ".32.....",
        ".1333...",
        "..1233..",
        "....32..",
        "....321.",
        "...32.1.",
        "...32...",
        "..132...",
        "..32....",
        ".1332...",
        "..1233..",
        "....32..",
        "....32..",
        "...32...",
        "...32...",
        "..32....",
        "..3.....",
        ".2......",
        "........"]


def put(img, ox, oy, rows, group):
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in "123":
                img.putpixel((ox + x, oy + y), group * 4 + int(ch))


sheet = Image.new("P", (16, 40))
put(sheet, 0, 0, drum(), 3)                   # tiles 0-3
put(sheet, 0, 16, LANTERN, 1)                 # tile 4
put(sheet, 8, 16, RAIN, 0)                    # tile 5
put(sheet, 0, 24, RAIN_SMALL, 0)              # tile 6
put(sheet, 8, 24, BOLT[0:8], 2)               # tile 7
put(sheet, 0, 32, BOLT[8:16], 2)              # tile 8
put(sheet, 8, 32, BOLT[16:24], 2)             # tile 9
save(sheet, OBJ_PAL, "sprites.png")

if "--preview" in sys.argv:                    # the box with sprites, 4x
    out = pathlib.Path(sys.argv[sys.argv.index("--preview") + 1])
    rgb = Image.new("RGB", (W, H))
    pix = rgb.load()
    for y in range(H):
        for x in range(W):
            pix[x, y] = BG_PAL[box.getpixel((x, y))]

    def blit(tx, ty, w, h, dx, dy):
        for y in range(h):
            for x in range(w):
                i = sheet.getpixel((tx + x, ty + y))
                if i % 4:
                    pix[dx + x, dy + y] = OBJ_PAL[i]
    blit(0, 0, 16, 16, 6, 2)                   # drum
    for lx in (9, 17, 25):                     # lanterns
        blit(0, 16, 8, 8, lx - 3, rope_y(lx) + 1)
    for i, (px, py) in enumerate([(30, 30), (44, 12), (14, 38), (58, 20), (8, 26), (40, 42)]):
        blit(8 if i % 2 == 0 else 0, 16 if i % 2 == 0 else 24, 8, 8, px, py)
    blit(8, 24, 8, 8, 20, 11)                  # bolt
    blit(0, 32, 8, 8, 20, 19)
    blit(8, 32, 8, 8, 20, 27)
    rgb.resize((W * 4, H * 4), Image.NEAREST).save(out)
