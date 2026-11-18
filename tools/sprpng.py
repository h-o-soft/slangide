#!/usr/bin/env python3
"""Sprite patterns (.SPR, 8-bit, 16 x 16, 256 bytes each) to and from PNG.
Standard library only.

  python3 tools/sprpng.py export SPR.SPR 0 OUT.png [--scale 8]
  python3 tools/sprpng.py import SPR.SPR 0 IN.png [--snap [N]]

Colours are the Next's default sprite palette: byte RRRGGGBB, shown as
R = RRR * 255 / 7, G = GGG * 255 / 7, B = (BB with its low bit repeated:
00, 011, 101, 111) * 255 / 7. E3H, the sprites' transparent colour, is a
pixel with alpha 0 in the PNG.

import writes pattern N of the .SPR in place (the file must already hold
it). The PNG is 16 x 16, or 16k x 16k with each k x k block one colour.
A pixel whose alpha is 0 becomes E3H. Any other pixel must be one of the
256 palette colours exactly: otherwise import stops and changes nothing
(it does not pick a near colour, and adds no colour).

--snap N (N 1-8, 2 if left out) lets a colour within N of a palette colour
in every channel (a paint program's colour profile often moves them by 1)
stand for that colour, and prints each such colour and how many dots. The
palette's steps are 36 or more apart, so the colour it stands for is never
in doubt. Colours further away still stop the import.
"""

import argparse
from pathlib import Path
import struct
import sys
import zlib

SIZE = 16
TRANSPARENT = 0xE3
SIGNATURE = b"\x89PNG\r\n\x1a\n"


class PngError(Exception):
    pass


def rgb(index):
    blue = index & 3
    return ((index >> 5) * 255 // 7, ((index >> 2) & 7) * 255 // 7,
            ((blue << 1) | (blue != 0)) * 255 // 7)


COLOURS = {rgb(i): i for i in range(256)}


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def write_png(path, pattern, scale):
    """RGBA, 8 bits; E3H pixels have alpha 0."""
    side = SIZE * scale
    rows = []
    for y in range(side):
        row = bytearray(b"\x00")
        for x in range(side):
            index = pattern[(y // scale) * SIZE + x // scale]
            row += bytes(rgb(index)) + (b"\x00" if index == TRANSPARENT else b"\xff")
        rows.append(bytes(row))
    Path(path).write_bytes(SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 6, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def unfilter(data, width, height, bpp):
    stride = width * bpp
    out, prev, pos = [], bytearray(stride), 0
    for _ in range(height):
        kind, line = data[pos], bytearray(data[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if kind == 1:
                line[i] = (line[i] + a) & 255
            elif kind == 2:
                line[i] = (line[i] + b) & 255
            elif kind == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
            elif kind != 0:
                raise PngError(f"unknown PNG filter {kind}")
        out.append(bytes(line))
        prev = line
    return out


def read_png(path):
    """Width, height and rows of (r, g, b, a). 8-bit RGB, RGBA, grey,
    grey+alpha or indexed (with tRNS); not interlaced."""
    data = Path(path).read_bytes()
    if not data.startswith(SIGNATURE):
        raise PngError("not a PNG")
    pos, idat, palette, trns, header, ended = 8, b"", None, b"", None, False
    while pos < len(data):
        if pos + 12 > len(data):
            raise PngError("broken PNG (a chunk is cut short)")
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        if pos + 12 + length > len(data):
            raise PngError(f"broken PNG ({kind!r} is cut short)")
        body = data[pos + 8:pos + 8 + length]
        crc, = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])
        if crc != zlib.crc32(kind + body) & 0xFFFFFFFF:
            raise PngError(f"broken PNG (the CRC of {kind!r} is wrong)")
        pos += 12 + length
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            ended = True
            break
    if not ended:
        raise PngError("broken PNG (no IEND: the file is cut short)")
    if header is None:
        raise PngError("no IHDR")
    width, height, depth, colour, _comp, _filt, interlace = header
    if depth != 8 or interlace:
        raise PngError("only 8 bits per channel, not interlaced")
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(colour)
    if bpp is None:
        raise PngError(f"PNG colour type {colour}")
    # tRNS for grey and RGB: the one sample value (16 bits each) that is clear.
    clear = None
    if trns and colour == 0 and len(trns) >= 2:
        clear = (trns[1],)
    elif trns and colour == 2 and len(trns) >= 6:
        clear = (trns[1], trns[3], trns[5])
    rows = []
    for line in unfilter(zlib.decompress(idat), width, height, bpp):
        pixels = []
        for x in range(width):
            p = line[x * bpp:(x + 1) * bpp]
            if colour == 0:
                pixels.append((p[0], p[0], p[0], 0 if clear == (p[0],) else 255))
            elif colour == 2:
                pixels.append((p[0], p[1], p[2], 0 if clear == tuple(p) else 255))
            elif colour == 3:
                if palette is None or p[0] >= len(palette):
                    raise PngError("indexed PNG without its colour")
                pixels.append(palette[p[0]] + ((trns[p[0]] if p[0] < len(trns) else 255),))
            elif colour == 4:
                pixels.append((p[0], p[0], p[0], p[1]))
            else:
                pixels.append(tuple(p))
        rows.append(pixels)
    return width, height, rows


SNAP_MAX = 8


def nearest(r, g, b, snap):
    """The palette index within `snap` of (r, g, b) in every channel, or None."""
    for (pr, pg, pb), index in COLOURS.items():
        if abs(pr - r) <= snap and abs(pg - g) <= snap and abs(pb - b) <= snap:
            return index
    return None


def png_to_pattern(path, snap=0, snapped=None):
    """The 256 bytes of a pattern. With snap, colours near a palette colour
    count as it; each is added to `snapped` as {(r, g, b): (index, dots)}."""
    width, height, rows = read_png(path)
    if width != height or width % SIZE:
        raise PngError(f"{width} x {height}: the PNG must be 16 x 16 (or 32 x 32, 48 x 48, ...)")
    scale = width // SIZE
    pattern, bad = bytearray(), []
    for y in range(SIZE):
        for x in range(SIZE):
            block = {rows[y * scale + j][x * scale + i] for j in range(scale) for i in range(scale)}
            block = {(0, 0, 0, 0) if p[3] == 0 else p for p in block}
            if len(block) != 1:
                raise PngError(f"dot ({x}, {y}): the {scale} x {scale} block is not one colour")
            r, g, b, a = block.pop()
            if a == 0:
                pattern.append(TRANSPARENT)
            elif a == 255 and (r, g, b) in COLOURS:
                pattern.append(COLOURS[(r, g, b)])
            elif a == 255 and snap and nearest(r, g, b, snap) is not None:
                index = nearest(r, g, b, snap)
                pattern.append(index)
                if snapped is not None:
                    snapped[(r, g, b)] = (index, snapped.get((r, g, b), (index, 0))[1] + 1)
            else:
                bad.append(f"({x}, {y}) #{r:02X}{g:02X}{b:02X}" + ("" if a == 255 else f" alpha {a}"))
    if bad:
        raise PngError(f"{len(bad)} dots are not palette colours: " + ", ".join(bad[:8])
                       + (" ..." if len(bad) > 8 else "")
                       + ("" if snap else f" (--snap N lets colours within N count as the nearest, N 1-{SNAP_MAX})"))
    return bytes(pattern)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("export", "import"))
    parser.add_argument("spr")
    parser.add_argument("pattern", type=int)
    parser.add_argument("png")
    parser.add_argument("--scale", type=int, default=1)
    parser.add_argument("--snap", type=int, nargs="?", const=2, default=None,
                        help=f"import: let colours within N (1-{SNAP_MAX}, 2 if left out) of a palette colour count as it")
    args = parser.parse_args(argv)
    spr = Path(args.spr)
    data = bytearray(spr.read_bytes())
    start = args.pattern * 256
    if args.pattern < 0 or start + 256 > len(data):
        sys.exit(f"sprpng: {spr} has no pattern {args.pattern}")
    if args.action == "export":
        if args.scale < 1:
            sys.exit("sprpng: --scale is 1 or more")
        write_png(args.png, data[start:start + 256], args.scale)
        print(f"Wrote {args.png}")
        return
    if args.snap is not None and not 1 <= args.snap <= SNAP_MAX:
        sys.exit(f"sprpng: --snap is 1 to {SNAP_MAX}")
    snapped = {}
    try:
        pattern = png_to_pattern(args.png, args.snap or 0, snapped)
    except (PngError, OSError, zlib.error, struct.error, IndexError) as error:
        sys.exit(f"sprpng: {args.png}: {error}")
    for (r, g, b), (index, dots) in sorted(snapped.items(), key=lambda item: -item[1][1]):
        pr, pg, pb = rgb(index)
        print(f"Snapped ({r},{g},{b}) -> ({pr},{pg},{pb}) {index:02X}H: {dots} dots")
    data[start:start + 256] = pattern
    spr.write_bytes(bytes(data))
    print(f"Wrote pattern {args.pattern} of {spr}")


if __name__ == "__main__":
    main()
