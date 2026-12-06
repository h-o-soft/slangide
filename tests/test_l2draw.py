"""Layer 2 drawing (runtime/libzxn_base.asm: L2_CLS, L2_PSET, L2_POINT, L2_LINE,
L2_BOX, L2_BFILL, L2_DRAWBANK).

The functions map the drawing bank's 8K pages at MMU2 (4000H) with interrupts
off, and give MMU2 and the interrupt state back. The model (tests/machine.c)
has the MMU, NextReg 52H/70H/12H and the zxnDMA, but no Layer 2 display: what
was drawn is read from the pages (nx_phys) and checked against a Python model
of the three resolutions (the Next wiki's Layer 2 layout):

- 0: 256 x 192, rows: page = bank*2 + y/32, offset = (y%32)*256 + x
- 1: 320 x 256, columns: page = bank*2 + x/32, offset = (x%32)*256 + y
- 2: 640 x 256, 4 bits: as 1 with the column x/2; even x the high nibble

Every program first fills the user pages 30-55 with a pattern (page p: p*3),
so a write anywhere else in them (past the Layer 2 area, into the page MMU2
had) is seen. Lines are checked against Bresenham as the runtime does it
(the whole line walked, the dots on the screen kept)."""
import unittest

from harness import setup
from test_compiler import CompilerMachine

BANK = 16                       # pages 32-37 (256 x 192) or 32-41
SIZES = {0: (256, 192), 1: (320, 256), 2: (640, 256)}
MMU2_PAGE = 50                  # MMU2 while drawing: given back, never written


def setUpModule():
    setup()


def fill(p):
    return (p * 3) & 255


class Layer2:
    """The user pages 30-55 and drawing as the runtime does it."""

    def __init__(self, mode, bank=BANK):
        self.mode, self.bank = mode, bank
        self.w, self.h = SIZES[mode]
        self.pages = {p: bytearray([fill(p)]) * 8192 for p in range(30, 56)}

    def place(self, x, y):
        if not (0 <= x < self.w and 0 <= y < self.h):
            return None
        if self.mode == 0:
            return self.bank * 2 + y // 32, (y % 32) * 256 + x, 0xFF
        col = x // 2 if self.mode == 2 else x
        mask = 0xFF if self.mode == 1 else (0xF0 if x % 2 == 0 else 0x0F)
        return self.bank * 2 + col // 32, (col % 32) * 256 + y, mask

    def colour(self, c):
        return (c & 15) * 0x11 if self.mode == 2 else c & 255

    def pset(self, x, y, c):
        at = self.place(x, y)
        if at:
            page, off, mask = at
            old = self.pages[page][off]
            self.pages[page][off] = old ^ ((self.colour(c) ^ old) & mask)

    def point(self, x, y):
        at = self.place(x, y)
        if not at:
            return 0
        page, off, mask = at
        v = self.pages[page][off] & mask
        return v >> 4 if mask == 0xF0 else v

    def bfill(self, x1, y1, x2, y2, c):
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        for x in range(max(x1, 0), min(x2, self.w - 1) + 1):
            for y in range(max(y1, 0), min(y2, self.h - 1) + 1):
                self.pset(x, y, c)

    def box(self, x1, y1, x2, y2, c):
        for a in ((x1, y2, x2, y2), (x1, y1, x2, y1), (x1, y1, x1, y2), (x2, y1, x2, y2)):
            self.bfill(*a, c)

    def line(self, x1, y1, x2, y2, c):
        if any(not -4096 <= v <= 4095 for v in (x1, y1, x2, y2)):
            return
        for x, y in bresenham(x1, y1, x2, y2):
            self.pset(x, y, c)

    def cls(self, c):
        for page in range(self.bank * 2, self.bank * 2 + (6 if self.mode == 0 else 10)):
            self.pages[page][:] = bytes([self.colour(c)]) * 8192


def bresenham(x1, y1, x2, y2):
    dx, sx = abs(x2 - x1), 1 if x2 >= x1 else -1
    dy, sy = -abs(y2 - y1), 1 if y2 >= y1 else -1
    err = dx + dy
    while True:
        yield x1, y1
        if x1 == x2 and y1 == y2:
            return
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x1 += sx
        if e2 <= dx:
            err += dx
            y1 += sy


def program(mode, body, bank=BANK, prints="", head=""):
    return f"""VAR I, OLD, V, E1, E2, PT1, PT2, PT3, PT4;
{head}
MAIN()
BEGIN
  FOR I = 30 TO 55 BEGIN ZXN_SET_BANK_8K(2, I); DMA_FILL($4000, I * 3, $2000); END;
  ZXN_SET_BANK_8K(2, 10);
  ZXN_WRITE_REG($70, {mode * 16});
  L2_SETRAM({bank});
  OLD = ZXN_SET_BANK_8K(2, {MMU2_PAGE});
{body}
  V = ZXN_SET_BANK_8K(2, OLD);
  PRINT(V{prints}, /);
END;
"""


IFF = """#ASM
 LD A,I
 LD HL,0
 JP PO,{label}
 INC HL
{label}:
 LD (_V_{var}),HL
#END
"""


class L2Machine(CompilerMachine):
    def run_ok(self, source):
        run = self.compile_run(source)
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertIn("Last run: END", run.screen)
        return run

    def assert_pages(self, model):
        for page, want in model.pages.items():
            got = self.phys_bytes(page, 0, 8192)
            if got != bytes(want):
                at = next(i for i in range(8192) if got[i] != want[i])
                self.fail(f"page {page} offset {at:04X}: {got[at]:02X}, wanted {want[at]:02X}")

    def draw(self, mode, calls, bank=BANK, prints="", head=""):
        """calls: (name, args); the same done on a Layer2 -> (run, model)."""
        model = Layer2(mode, bank)
        body = []
        for name, args in calls:
            body.append(f"  {name}({', '.join(str(a) for a in args)});")
            getattr(model, name[3:].lower())(*args)
        run = self.run_ok(program(mode, "\n".join(body), bank, prints, head))
        self.assertTrue(run.text.startswith(f"{MMU2_PAGE}"), run.text)      # MMU2 given back
        return run, model


def corners(w, h):
    return [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, h // 2), (31, 31), (32, 32),
            (63, 5), (64, 6), (1, 1)]


OUTSIDE = [(-1, 0), (0, -1), (-32768, 5), (5, -32768), (32767, 5), (5, 32767)]


class Pset(L2Machine):
    def test_each_mode(self):
        for mode, (w, h) in SIZES.items():
            with self.subTest(mode=mode):
                calls = [("L2_PSET", (x, y, 0x40 + i)) for i, (x, y) in enumerate(corners(w, h))]
                calls += [("L2_PSET", (x, y, 0x99)) for x, y in OUTSIDE + [(w, 0), (0, h), (w, h)]]
                _, model = self.draw(mode, calls)
                self.assert_pages(model)

    def test_256_192_below_the_screen(self):
        # y 192-255 would be the fourth bank (pages 38, 39): never written
        _, model = self.draw(0, [("L2_PSET", (10, y, 7)) for y in (191, 192, 200, 255, 256)])
        self.assert_pages(model)

    def test_640_256_nibbles(self):
        calls = [("L2_PSET", (x, 3, 0xA5 + x)) for x in range(6)] + [("L2_PSET", (2, 3, 0x1F))]
        _, model = self.draw(2, calls)
        self.assert_pages(model)


class Point(L2Machine):
    def test_values(self):
        for mode, (w, h) in SIZES.items():
            with self.subTest(mode=mode):
                pts = [(0, 0), (w - 1, h - 1), (33, 7), (34, 7), (-1, 0), (w, 0)]
                body = [("L2_PSET", (33, 7, 0x5C)), ("L2_PSET", (34, 7, 0x3B))]
                head = ""
                model = Layer2(mode)
                for name, args in body:
                    model.pset(*args)
                lines = "\n".join(f"  L2_PSET{a};" for _, a in body)
                lines += "\n" + "\n".join(f"  PT{i + 1} = L2_POINT({x}, {y});" for i, (x, y) in enumerate(pts[:4]))
                lines += f"\n  E1 = L2_POINT({pts[4][0]}, {pts[4][1]});\n  E2 = L2_POINT({pts[5][0]}, {pts[5][1]});"
                run = self.run_ok(program(mode, lines, prints=', " ", PT1, " ", PT2, " ", PT3, " ", PT4, " ", E1, " ", E2',
                                          head=head))
                want = [model.point(x, y) for x, y in pts]
                self.assertEqual(run.text, f"{MMU2_PAGE} " + " ".join(str(v) for v in want) + "\r")
                self.assert_pages(model)


class Lines(L2Machine):
    def calls(self, w, h):
        return [("L2_LINE", a) for a in [
            (0, 0, w - 1, h - 1, 1), (w - 1, 0, 0, h - 1, 2), (5, 30, 200, 34, 3), (200, 40, 5, 33, 4),
            (30, 0, 33, h - 1, 5), (40, h - 1, 37, 0, 6), (10, 10, 10, 50, 7), (60, 20, 2, 20, 8),
            (100, 100, 100, 100, 9), (-20, -10, w + 20, h + 30, 10), (-4096, -4096, 4095, 4095, 11),
            (4095, -4096, -4096, 4095, 12), (-4096, 50, 4095, 52, 13), (50, 4095, 52, -4096, 14),
            (-4097, 0, 10, 10, 15), (0, 0, 4096, 10, 16), (10, -4097, 10, 10, 17), (0, 0, 10, 4096, 18)]]

    def test_each_mode(self):
        for mode, (w, h) in SIZES.items():
            with self.subTest(mode=mode):
                _, model = self.draw(mode, self.calls(w, h))
                self.assert_pages(model)

    def test_the_reference(self):
        # the Python Bresenham itself: ends where it should, both directions the same dots
        for a in [(0, 0, 7, 3), (7, 3, 0, 0), (-4096, -4096, 4095, 4095), (3, -5, -2, 9)]:
            dots = list(bresenham(*a))
            self.assertEqual(dots[0], a[:2])
            self.assertEqual(dots[-1], a[2:])
            self.assertEqual(len(dots), max(abs(a[2] - a[0]), abs(a[3] - a[1])) + 1)


class Rects(L2Machine):
    def test_each_mode(self):
        for mode, (w, h) in SIZES.items():
            with self.subTest(mode=mode):
                calls = [("L2_BFILL", (10, 20, 50, 60, 0x21)), ("L2_BFILL", (90, 80, 60, 40, 0x32)),
                         ("L2_BFILL", (-50, -50, 3, 4, 0x43)), ("L2_BFILL", (w - 3, h - 4, w + 50, h + 50, 0x54)),
                         ("L2_BFILL", (w, 0, w + 5, 5, 0x65)), ("L2_BFILL", (0, h, 5, h + 5, 0x76)),
                         ("L2_BFILL", (-32768, -32768, 32767, -1, 0x87)), ("L2_BFILL", (25, 5, 38, 6, 0x98)),
                         ("L2_BOX", (100, 10, 150, 70, 0xA9)), ("L2_BOX", (160, 70, 155, 5, 0xBA)),
                         ("L2_BOX", (-10, -10, w + 10, h + 10, 0xCB)), ("L2_BOX", (30, 30, 30, 30, 0xDC))]
                _, model = self.draw(mode, calls)
                self.assert_pages(model)

    def test_640_256_odd_edges(self):
        calls = [("L2_BFILL", (1, 1, 1, 9, 0x0A)), ("L2_BFILL", (3, 2, 6, 9, 0x0B)),
                 ("L2_BFILL", (8, 2, 11, 9, 0x0C)), ("L2_BOX", (21, 0, 30, 5, 0x0D))]
        _, model = self.draw(2, calls)
        self.assert_pages(model)


class Cls(L2Machine):
    def test_each_mode(self):
        for mode in SIZES:
            with self.subTest(mode=mode):
                before = self.m.nx_dma_runs()
                _, model = self.draw(mode, [("L2_CLS", (0x6D,))])
                self.assert_pages(model)
                self.assertEqual(self.m.nx_dma_runs() - before, 26 + (6 if mode == 0 else 10))   # (26: the pattern)


class Restored(L2Machine):
    def test_interrupts_as_they_were(self):
        calls = ("  L2_CLS(1);\n  L2_PSET(1, 1, 2);\n  V = L2_POINT(1, 1);\n  L2_LINE(0, 0, 9, 9, 3);\n"
                 "  L2_BOX(1, 1, 5, 5, 4);\n  L2_BFILL(2, 2, 3, 3, 5);\n")
        body = ("#ASM\n EI\n#END\n" + calls + IFF.format(label="L2IE", var="E1")
                + "#ASM\n DI\n#END\n" + calls + IFF.format(label="L2ID", var="E2") + "#ASM\n EI\n#END\n")
        run = self.run_ok(program(0, body, prints=', " ", E1, " ", E2'))
        self.assertEqual(run.text, f"{MMU2_PAGE} 1 0\r")

    def test_no_interrupt_while_drawing(self):
        # an interrupt asked for inside the drawing (armed as the program
        # starts) is not taken there: at L2_PUT, and at L2_ARGS (the five
        # arguments copied to the shared place: an interrupt that drew there
        # would change them); one asked for at the program's own code (MAIN,
        # the control) is
        source = program(0, "  L2_LINE(0, 0, 255, 191, 3);\n  L2_BFILL(1, 1, 3, 3, 4);")
        for name, taken in (("L2_PUT", 0), ("L2_ARGS", 0), ("MAIN", 1)):
            with self.subTest(at=name):
                self.power_on()
                seen = {}

                def arm(map_, name=name):
                    self.m.nx_natural_frames(0)         # (only the one asked for)
                    seen["before"] = self.m.nx_frames_raised()
                    self.m.nx_interrupt_at(map_["P"][name][0] if name in map_.get("P", {}) else map_["F"][name][0])

                run = self.compile_run(source, on_launch=arm)
                self.assertIn("Last run: END", run.screen)
                self.assertEqual(self.m.nx_frames_raised() - seen["before"], taken)
                self.m.nx_interrupt_at(65536)
                self.m.nx_natural_frames(1)


    def test_ld_a_i_read_again(self):
        # NMOS Z80: LD A,I that takes an interrupt reads P/V 0 with interrupts
        # on. L2_BEGIN reads again when it sees 0, so the first read missing
        # (nx_lai_misread: only that one) does not leave interrupts off; the
        # control (no misread) and the program with interrupts off (a second
        # 0 is right: they stay off)
        for ei, misreads, want in (("EI", 0, 1), ("EI", 1, 1), ("DI", 1, 0)):
            with self.subTest(ints=ei, misreads=misreads):
                self.power_on()
                model = Layer2(0)
                model.pset(7, 9, 2)
                body = f"#ASM\n {ei}\n#END\n  L2_PSET(7, 9, 2);\n" + IFF.format(label="L2RA", var="E1") \
                    + "#ASM\n EI\n#END\n"
                run = self.compile_run(program(0, body, prints=', " ", E1'),
                                       on_launch=lambda map_, n=misreads: self.m.nx_lai_misread(n))
                self.assertIn("Last run: END", run.screen)
                self.assertEqual(run.text, f"{MMU2_PAGE} {want}\r")
                self.assert_pages(model)


class Refused(L2Machine):
    def test_an_undefined_mode(self):
        # NextReg 70H bits 5-4 = %11: nothing written, L2_POINT 0, MMU2 and
        # interrupts as they were
        model = Layer2(0)
        body = ("  L2_CLS(1);\n  L2_PSET(1, 1, 2);\n  V = L2_POINT(1, 1);\n  L2_LINE(0, 0, 9, 9, 3);\n"
                "  L2_BOX(1, 1, 5, 5, 4);\n  L2_BFILL(2, 2, 3, 3, 5);\n  E2 = V;\n")
        run = self.run_ok(program(3, "#ASM\n EI\n#END\n" + body + IFF.format(label="L2IU", var="E1"),
                                  prints=', " ", E2, " ", E1'))
        self.assertEqual(run.text, f"{MMU2_PAGE} 0 1\r")
        self.assert_pages(model)
        self.assertEqual(self.m.nx_dma_runs(), 26)

    def test_bank_limits(self):
        # 256 x 192: bank 109 (pages 218-223) drawn, 110 not; the others 107, 108
        for mode, last in ((0, 109), (1, 107), (2, 107)):
            with self.subTest(mode=mode):
                body = (f"  L2_DRAWBANK({last});\n  L2_PSET(0, 0, $5A);\n  L2_CLS($11);\n  L2_PSET(0, 1, $5A);\n"
                        f"  L2_DRAWBANK({last + 1});\n  L2_CLS($22);\n  L2_PSET(0, 0, $33);\n")
                self.run_ok(program(mode, body))
                first, pages = last * 2, 6 if mode == 0 else 10
                self.assertEqual(self.m.nx_phys(first, 0), 0x11)              # (the refused ones after: nothing)
                self.assertEqual(self.m.nx_phys(first, 256 if mode == 0 else 1), 0xA1 if mode == 2 else 0x5A)
                self.assertEqual(self.m.nx_phys(first + pages - 1, 8191), 0x11)
                self.assertNotEqual(self.m.nx_phys(first + pages, 0), 0x22)  # (the refused bank's last page)
                self.assert_pages(Layer2(mode))


class DrawBank(L2Machine):
    def test_another_bank(self):
        # bank 20 (pages 40-45) drawn while 16 (32-37) is shown; 0 again: 16
        model = Layer2(0)
        other = Layer2(0, 20)
        other.pages = model.pages
        other.bfill(0, 0, 40, 40, 9)
        other.pset(100, 100, 10)
        model.pset(5, 5, 11)
        body = "  L2_DRAWBANK(20);\n  L2_BFILL(0, 0, 40, 40, 9);\n  L2_PSET(100, 100, 10);\n" \
               "  L2_DRAWBANK(0);\n  L2_PSET(5, 5, 11);\n"
        self.run_ok(program(0, body))
        self.assert_pages(model)


class Linked(L2Machine):
    def test_only_what_is_used(self):
        names = {"L2WORK", "L2_BEGIN", "L2_END", "L2_ADDR", "L2_PUT", "L2_ARGS", "L2_RECT", "L2_CLS",
                 "L2_PSET", "L2_POINT", "L2_BFILL", "L2_BOX", "L2_LINE", "L2_DRAWBANK"}
        plain = self.run_ok('MAIN() BEGIN PRINT("A"); END;\n')
        self.assertFalse(names & set(plain.map.get("P", {})))
        self.power_on()
        pset = self.run_ok('MAIN() BEGIN L2_PSET(0, 0, 1); END;\n')
        self.assertEqual(names & set(pset.map["P"]), {"L2WORK", "L2_BEGIN", "L2_END", "L2_ADDR", "L2_PUT", "L2_PSET"})


class SameAsSlangc(L2Machine):
    def test_points(self):
        source = """VAR I, V, OLD;
MAIN()
BEGIN
  OLD = ZXN_SET_BANK_8K(2, 10);
  ZXN_WRITE_REG($70, $10);
  L2_SETRAM(16);
  L2_CLS(0);
  L2_LINE(0, 0, 319, 255, 7);
  L2_BOX(10, 10, 300, 200, 8);
  L2_BFILL(20, 20, 40, 30, 9);
  FOR I = 0 TO 40 BEGIN V = L2_POINT(I * 7, I * 6); PRINT(V, " "); END;
  PRINT(/);
END;
"""
        self.same_as_slangc(source)


if __name__ == "__main__":
    unittest.main()
