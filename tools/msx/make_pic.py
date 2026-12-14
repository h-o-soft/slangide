#!/usr/bin/env python3
"""A trial picture for SCREEN 5 (256 x 212, 16 colours), as the file BASIC's
BSAVE "PIC.SC5",&H0,&H69FF,S writes: FEH, the start, the end and the run
address (0000H, 69FFH, 0000H), then 6A00H bytes of VRAM (two dots a byte, the
left one in the high 4 bits). The colours are the MSX2's palette as it is at
the start (the file has no palette).

The sample MSX2PIC.SL shows it with VDP_BLOAD; the tests load it too. Any
other picture saved that way can take its place (the file only).

    python3 tools/msx/make_pic.py PIC.SC5
"""
import math
import sys

WIDTH, HEIGHT = 256, 212


def colour(x, y):
    """The picture: 15 colour bars on the top, rings around the middle, a
    checked floor at the bottom, a white frame."""
    if x in (0, WIDTH - 1) or y in (0, HEIGHT - 1):
        return 15
    if y < 32:
        return 1 + x * 15 // WIDTH                       # bars 1..15
    if y >= HEIGHT - 40:
        return 14 if (x // 16 + (y - (HEIGHT - 40)) // 8) % 2 else 4
    r = math.hypot(x - 128, (y - 112) * 1.2)
    if r < 72:
        return [8, 9, 11, 10, 3, 2, 7, 5, 6][int(r) // 8]
    return 1


def sc5():
    """The file's bytes."""
    data = bytearray()
    for y in range(HEIGHT):
        for x in range(0, WIDTH, 2):
            data.append(colour(x, y) << 4 | colour(x + 1, y))
    end = len(data) - 1                                  # 69FFH
    return bytes([0xFE, 0, 0, end & 0xFF, end >> 8, 0, 0]) + bytes(data)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    with open(sys.argv[1], "wb") as out:
        out.write(sc5())
