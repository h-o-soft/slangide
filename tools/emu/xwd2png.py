#!/usr/bin/env python3
"""Convert a 24/32-bpp XWD screen dump to PNG (stdlib only). xwd2png.py in.xwd out.png [x y w h]"""
import struct
import sys
import zlib


def main(argv):
    data = open(argv[1], "rb").read()
    fields = struct.unpack(">25I", data[:100])
    header_size, version, fmt, depth, width, height = fields[:6]
    byte_order, bpp, bytes_per_line, ncolors = fields[7], fields[11], fields[12], fields[19]
    pixels = data[header_size + ncolors * 12:]
    x0, y0, w, h = (map(int, argv[3:7]) if len(argv) >= 7 else (0, 0, width, height))
    rows = []
    for y in range(y0, y0 + h):
        row = bytearray(b"\x00")
        base = y * bytes_per_line
        for x in range(x0, x0 + w):
            p = pixels[base + x * (bpp // 8): base + x * (bpp // 8) + 4]
            v = int.from_bytes(p, "little" if byte_order == 0 else "big")
            row += bytes(((v >> 16) & 255, (v >> 8) & 255, v & 255))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    open(argv[2], "wb").write(png)
    print(f"{width}x{height} depth {depth} bpp {bpp} -> {w}x{h}")


if __name__ == "__main__":
    main(sys.argv)
