"""tools/sprpng.py: sprite patterns to PNG and back."""
import contextlib
import io
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import sprpng  # noqa: E402

SPR = ROOT / "samples/SPR.SPR"


def png(path, width, rows, colour, palette=None, trns=None, filters=(0,)):
    """A PNG of colour type `colour` from rows of channel tuples, each row
    filtered with the next filter in `filters` (to exercise the decoder)."""
    bpp = len(rows[0][0])
    raw, prev = b"", bytes(width * bpp)
    for y, row in enumerate(rows):
        line = bytes(c for p in row for c in p)
        kind = filters[y % len(filters)]
        out = bytearray()
        for i, v in enumerate(line):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if kind == 0:
                f = v
            elif kind == 1:
                f = v - a
            elif kind == 2:
                f = v - b
            elif kind == 3:
                f = v - (a + b) // 2
            else:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                f = v - (a if pa <= pb and pa <= pc else b if pb <= pc else c)
            out.append(f & 255)
        raw += bytes([kind]) + bytes(out)
        prev = line
    data = sprpng.chunk(b"IHDR", struct.pack(">IIBBBBB", width, len(rows), 8, colour, 0, 0, 0))
    if palette:
        data += sprpng.chunk(b"PLTE", b"".join(bytes(c) for c in palette))
    if trns:
        data += sprpng.chunk(b"tRNS", bytes(trns))
    data += sprpng.chunk(b"IDAT", zlib.compress(raw)) + sprpng.chunk(b"IEND", b"")
    Path(path).write_bytes(sprpng.SIGNATURE + data)


class SprPng(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="sprpng-"))
        self.addCleanup(shutil.rmtree, self.temp)
        self.spr = self.temp / "SPR.SPR"
        shutil.copy(SPR, self.spr)
        self.possum = SPR.read_bytes()[:256]

    def run_tool(self, *args):
        return sprpng.main([str(a) for a in args])

    def blank(self, n=0):
        data = bytearray(self.spr.read_bytes())
        data[n * 256:(n + 1) * 256] = bytes(256)
        self.spr.write_bytes(bytes(data))

    def stops(self, image, pattern):
        self.stops_with(image, pattern)

    def stops_with(self, image, pattern, *options):
        before = self.spr.read_bytes()
        with self.assertRaises(SystemExit) as stop:
            self.run_tool("import", self.spr, 0, image, *options)
        self.assertRegex(str(stop.exception), pattern)
        self.assertEqual(self.spr.read_bytes(), before)        # nothing written

    def test_palette_is_256_colours(self):
        self.assertEqual(len(sprpng.COLOURS), 256)
        self.assertEqual(sprpng.rgb(0xE3), (255, 0, 255))
        self.assertEqual(sprpng.rgb(0x01), (0, 0, 109))
        self.assertEqual(sprpng.rgb(0xFF), (255, 255, 255))

    def test_round_trip(self):
        for scale in (1, 8):
            with self.subTest(scale=scale):
                out = self.temp / f"p{scale}.png"
                self.run_tool("export", SPR, 0, out, "--scale", scale)
                width, height, rows = sprpng.read_png(out)
                self.assertEqual((width, height), (16 * scale, 16 * scale))
                self.assertEqual(rows[0][0][3], 0)             # E3H: alpha 0
                self.blank()
                self.run_tool("import", self.spr, 0, out)
                self.assertEqual(self.spr.read_bytes(), SPR.read_bytes())

    def test_other_patterns(self):
        # The possum into pattern 7 (now clear): only pattern 7 changes.
        out = self.temp / "p0.png"
        self.run_tool("export", SPR, 0, out)
        before = self.spr.read_bytes()
        self.run_tool("import", self.spr, 7, out)
        data = self.spr.read_bytes()
        self.assertEqual(data[7 * 256:8 * 256], self.possum)
        self.assertEqual(data[:7 * 256] + data[8 * 256:], before[:7 * 256] + before[8 * 256:])

    def test_png_kinds(self):
        # Indexed with tRNS, RGB (opaque magenta is E3H too), grey, grey+alpha;
        # every filter type.
        colours = [sprpng.rgb(i) for i in (0xAC, 0x01, 0xFB, 0xE3)]
        want = bytes([0xAC, 0x01, 0xFB, 0xE3][(x + y) % 4] for y in range(16) for x in range(16))
        indexed = [[((x + y) % 4,) for x in range(16)] for y in range(16)]
        png(self.temp / "i.png", 16, indexed, 3, palette=colours, trns=[255, 255, 255, 0],
            filters=(0, 1, 2, 3, 4))
        rgb = [[colours[(x + y) % 4] for x in range(16)] for y in range(16)]
        png(self.temp / "c.png", 16, rgb, 2, filters=(4, 3, 2, 1, 0))
        for name in ("i.png", "c.png"):
            with self.subTest(name=name):
                self.blank()
                self.run_tool("import", self.spr, 0, self.temp / name)
                self.assertEqual(self.spr.read_bytes()[:256], want)
        grey = [[(0 if x < 8 else 255,) for x in range(16)] for y in range(16)]
        png(self.temp / "g.png", 16, grey, 0, filters=(1,))
        self.run_tool("import", self.spr, 0, self.temp / "g.png")
        self.assertEqual(self.spr.read_bytes()[:16], bytes([0] * 8 + [0xFF] * 8))
        clear = [[(255, 0) for x in range(16)] for y in range(16)]
        png(self.temp / "ga.png", 16, clear, 4)
        self.run_tool("import", self.spr, 0, self.temp / "ga.png")
        self.assertEqual(self.spr.read_bytes()[:256], bytes([0xE3]) * 256)

    def rgba(self, change, scale=1):
        """The possum as RGBA rows (scaled), with change(rows) applied."""
        rows = [[sprpng.rgb(v) + ((0,) if v == 0xE3 else (255,))
                 for v in self.possum[(y // scale) * 16:(y // scale) * 16 + 16] for _ in range(scale)]
                for y in range(16 * scale)]
        change(rows)
        path = self.temp / "edited.png"
        png(path, 16 * scale, rows, 6)
        return path

    def test_stops_off_palette_and_half_alpha(self):
        def off(rows):
            rows[3][4] = (180, 109, 0, 255)                     # near ACH, not on it
            rows[5][6] = (182, 109, 0, 128)                     # half clear
        self.stops(self.rgba(off), r"2 dots are not palette colours: \(4, 3\) #B46D00, \(6, 5\) #B66D00 alpha 128")

    def test_snap(self):
        # A paint program's colour profile moved every colour by 1.
        def moved(rows):
            for row in rows:
                for x, (r, g, b, a) in enumerate(row):
                    if a:
                        row[x] = (max(r - 1, 0), g, min(b + 1, 255) if b < 255 else b - 1, a)
        image = self.rgba(moved)
        self.stops(image, r"not palette colours: .*--snap N")      # not without --snap
        self.blank()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.run_tool("import", self.spr, 0, image, "--snap")
        self.assertEqual(self.spr.read_bytes()[:256], self.possum)
        dots = {v: self.possum.count(v) for v in set(self.possum) if v != 0xE3}
        self.assertIn(0xAC, dots)
        self.assertIn(f"Snapped (181,109,1) -> (182,109,0) ACH: {dots[0xAC]} dots", output.getvalue())
        self.assertEqual(output.getvalue().count("Snapped"), len(dots))

    def test_snap_still_stops_far_colours(self):
        def far(rows):
            rows[0][0] = (179, 109, 0, 255)                 # 3 from ACH
        image = self.rgba(far)
        self.stops_with(image, r"1 dots are not palette colours: \(0, 0\) #B36D00$", "--snap")
        self.run_tool("import", self.spr, 0, image, "--snap", "3")
        self.assertEqual(self.spr.read_bytes()[0], 0xAC)
        for n in ("9", "0", "-1"):
            with self.assertRaisesRegex(SystemExit, "--snap is 1 to 8"):
                self.run_tool("import", self.spr, 0, image, "--snap", n)

    def test_stops_mixed_block(self):
        def mix(rows):
            rows[17][9] = (255, 255, 255, 255)                  # one pixel of block (1, 2)
        self.stops(self.rgba(mix, 8), r"dot \(1, 2\): the 8 x 8 block is not one colour")

    def test_stops_wrong_size_and_not_png(self):
        png(self.temp / "w.png", 16, [[(0, 0, 0)] * 16] * 15, 2)
        self.stops(self.temp / "w.png", r"16 x 15: the PNG must be 16 x 16")
        (self.temp / "x.png").write_bytes(b"GIF89a")
        self.stops(self.temp / "x.png", r"not a PNG")

    def test_trns_for_grey_and_rgb(self):
        # A tRNS chunk marks one grey or RGB value as clear: it becomes E3H.
        rgb = [[(0, 0, 0) if x < 8 else (255, 255, 255) for x in range(16)] for y in range(16)]
        png(self.temp / "c.png", 16, rgb, 2, trns=[0, 0, 0, 0, 0, 0])
        self.run_tool("import", self.spr, 0, self.temp / "c.png")
        self.assertEqual(self.spr.read_bytes()[:16], bytes([0xE3] * 8 + [0xFF] * 8))
        grey = [[(0 if x < 8 else 255,) for x in range(16)] for y in range(16)]
        png(self.temp / "g.png", 16, grey, 0, trns=[0, 255])
        self.run_tool("import", self.spr, 0, self.temp / "g.png")
        self.assertEqual(self.spr.read_bytes()[:16], bytes([0] * 8 + [0xE3] * 8))

    def test_stops_broken_png(self):
        # A palette changed without its CRC, and a file cut short.
        colours = [sprpng.rgb(0x00)]
        png(self.temp / "i.png", 16, [[(0,)] * 16] * 16, 3, palette=colours)
        data = bytearray((self.temp / "i.png").read_bytes())
        at = data.index(b"PLTE") + 4
        data[at:at + 3] = bytes(sprpng.rgb(0xFF))           # white, the CRC still black's
        (self.temp / "bad.png").write_bytes(bytes(data))
        self.stops(self.temp / "bad.png", r"the CRC of b'PLTE' is wrong")
        (self.temp / "cut.png").write_bytes((self.temp / "i.png").read_bytes()[:-20])
        self.stops(self.temp / "cut.png", r"broken PNG")
        (self.temp / "noend.png").write_bytes((self.temp / "i.png").read_bytes()[:-12])
        self.stops(self.temp / "noend.png", r"no IEND")

    def test_pattern_out_of_range(self):
        with self.assertRaisesRegex(SystemExit, "has no pattern 64"):
            self.run_tool("export", SPR, 64, self.temp / "n.png")


if __name__ == "__main__":
    unittest.main()
