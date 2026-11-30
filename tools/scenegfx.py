#!/usr/bin/env python3
"""Convert a song scene's PNG art into data its scene file INCBINs.

Usage: scenegfx.py SRC_DIR OUT_DIR

Every *.png in SRC_DIR must be an **indexed** PNG (palette mode): the palette
index of a pixel is its color, so the art decides the color order. Two kinds:

  box*.png     the scene box background, 72 x 56 px, indices 0-3 (BG
               palette 4: keep 0 = panel color and 1 = frame color to blend
               in with the panel). Writes, for box.png:
                 box.2bpp  unique tiles (X/Y-flipped copies are reused)
                 box.map   9 x 7 scene tile numbers (from 0)
                 box.attr  9 x 7 attributes (flip bits only)
                 box.pal   4 colors (RGB555, little-endian)
  other *.png  a sprite sheet: width and height multiples of 8, cut into
               8x8 tiles row by row (empty ones too, so the numbering
               follows the layout). Index 4p + c is color c of OBJ palette
               p (p = 0-5); c = 0 is transparent. A tile's visible pixels
               all use one palette. Writes, for walk.png:
                 walk.2bpp  every tile
                 walk.pal   palettes 0 .. highest used (4 colors each)

Also writes OUT_DIR/gfx.inc with SCENEGFX_<NAME>_TILES (and _PALS for
sprite sheets) for every image. Standard library only; see
docs/custom-scenes.md.
"""
import pathlib
import struct
import sys
import zlib

BOX_W, BOX_H = 72, 56
SCENE_TILES = 40
OBJ_PALS = 6


class GfxError(Exception):
    pass


# --- PNG (indexed, non-interlaced) -------------------------------------------

def read_indexed_png(path: pathlib.Path):
    """-> (width, height, rows of palette indices, palette [(r, g, b)])."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise GfxError(f"{path}: not a PNG file")
    pos, idat, palette, ihdr = 8, b"", None, None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if ihdr is None:
        raise GfxError(f"{path}: no IHDR chunk")
    width, height, depth, color_type, _, _, interlace = ihdr
    if color_type != 3 or palette is None:
        raise GfxError(f"{path}: must be an indexed (palette) PNG")
    if interlace:
        raise GfxError(f"{path}: interlaced PNGs are not supported")
    if depth not in (1, 2, 4, 8):
        raise GfxError(f"{path}: unsupported bit depth {depth}")
    stride = (width * depth + 7) // 8
    raw = zlib.decompress(idat)
    rows, prev = [], bytearray(stride)
    for y in range(height):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - 1] if i else 0
            b, c = prev[i], prev[i - 1] if i else 0
            if f == 1:
                line[i] = (line[i] + a) & 0xFF
            elif f == 2:
                line[i] = (line[i] + b) & 0xFF
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 0xFF
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
                line[i] = (line[i] + pred) & 0xFF
            elif f != 0:
                raise GfxError(f"{path}: bad filter {f}")
        prev = line
        per = 8 // depth
        rows.append([(line[x // per] >> (8 - depth * (x % per + 1))) & ((1 << depth) - 1)
                     for x in range(width)])
    return width, height, rows, palette


# --- Game Boy formats ----------------------------------------------------------

def rgb555(rgb) -> bytes:
    r, g, b = (v >> 3 for v in rgb)
    return struct.pack("<H", r | g << 5 | b << 10)


def tile_2bpp(tile) -> bytes:
    """tile: 8 rows of 8 colors 0-3."""
    out = bytearray()
    for row in tile:
        lo = hi = 0
        for x, c in enumerate(row):
            lo |= (c & 1) << (7 - x)
            hi |= (c >> 1 & 1) << (7 - x)
        out += bytes((lo, hi))
    return bytes(out)


def cut(rows, tx, ty):
    return tuple(tuple(rows[ty * 8 + y][tx * 8:tx * 8 + 8]) for y in range(8))


def xflip(t):
    return tuple(tuple(reversed(r)) for r in t)


def yflip(t):
    return tuple(reversed(t))


def palette_bytes(palette, first, count, path):
    out = b""
    for i in range(first, first + count):
        rgb = palette[i] if i < len(palette) else (0, 0, 0)
        out += rgb555(rgb)
    return out


# --- converters -----------------------------------------------------------------

def convert_box(path, out_dir):
    w, h, rows, palette = read_indexed_png(path)
    if (w, h) != (BOX_W, BOX_H):
        raise GfxError(f"{path}: the box is {BOX_W}x{BOX_H} px, not {w}x{h}")
    if max(max(r) for r in rows) > 3:
        raise GfxError(f"{path}: the box uses palette indices 0-3 only")
    tiles, index, tmap, attr = [], {}, [], []
    for ty in range(BOX_H // 8):
        for tx in range(BOX_W // 8):
            t = cut(rows, tx, ty)
            for flips, v in ((0, t), (0x20, xflip(t)), (0x40, yflip(t)), (0x60, xflip(yflip(t)))):
                if v in index:
                    tmap.append(index[v])
                    attr.append(flips)
                    break
            else:
                index[t] = len(tiles)
                tiles.append(t)
                tmap.append(index[t])
                attr.append(0)
    if len(tiles) > SCENE_TILES:
        raise GfxError(f"{path}: {len(tiles)} unique tiles; the scene has {SCENE_TILES}")
    stem = path.stem
    (out_dir / f"{stem}.2bpp").write_bytes(b"".join(tile_2bpp(t) for t in tiles))
    (out_dir / f"{stem}.map").write_bytes(bytes(tmap))
    (out_dir / f"{stem}.attr").write_bytes(bytes(attr))
    (out_dir / f"{stem}.pal").write_bytes(palette_bytes(palette, 0, 4, path))
    return {"TILES": len(tiles)}


def convert_sprites(path, out_dir):
    w, h, rows, palette = read_indexed_png(path)
    if w % 8 or h % 8:
        raise GfxError(f"{path}: width and height must be multiples of 8, not {w}x{h}")
    data, top = b"", -1
    for ty in range(h // 8):
        for tx in range(w // 8):
            t = cut(rows, tx, ty)
            pals = {c // 4 for r in t for c in r if c % 4}
            if len(pals) > 1:
                raise GfxError(f"{path}: tile ({tx}, {ty}) mixes OBJ palettes {sorted(pals)}")
            if pals:
                p = pals.pop()
                if p >= OBJ_PALS:
                    raise GfxError(f"{path}: tile ({tx}, {ty}) uses palette {p}; there are {OBJ_PALS}")
                top = max(top, p)
            data += tile_2bpp(tuple(tuple(c % 4 for c in r) for r in t))
    tiles = (w // 8) * (h // 8)
    if tiles > SCENE_TILES:
        raise GfxError(f"{path}: {tiles} tiles; the scene has {SCENE_TILES} (stream larger sheets)")
    stem = path.stem
    (out_dir / f"{stem}.2bpp").write_bytes(data)
    (out_dir / f"{stem}.pal").write_bytes(palette_bytes(palette, 0, 4 * (top + 1), path))
    return {"TILES": tiles, "PALS": top + 1}


def ident(stem):
    return "".join(c if c.isalnum() else "_" for c in stem).upper()


def main(argv):
    if len(argv) != 3:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    src, out = pathlib.Path(argv[1]), pathlib.Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    lines = [f"; Generated by tools/scenegfx.py from {src.as_posix()}. Do not edit.",
             "IF !DEF(SCENEGFX_INC)", "DEF SCENEGFX_INC EQU 1"]
    try:
        for png in sorted(src.glob("*.png")):
            conv = convert_box if png.stem.startswith("box") else convert_sprites
            for k, v in conv(png, out).items():
                lines.append(f"DEF SCENEGFX_{ident(png.stem)}_{k} EQU {v}")
    except GfxError as e:
        print(f"scenegfx: {e}", file=sys.stderr)
        return 1
    lines.append("ENDC")
    (out / "gfx.inc").write_text("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
