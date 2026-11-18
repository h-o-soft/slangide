"""The editor's drawing (docs/editor.md). The rows are drawn from a reader that
walks the gap buffer a piece at a time; each screen is checked against a
reference drawing in Python, the way the editor drew before (a character a
time): every cell's character and attribute. Then the next-line scan
(E_NEXTLINE, rewritten on the reader) against a reference, and the speed.
"""
from pathlib import Path
import unittest

from harness import KEYS, setup
from test_editor import Editor

CATCH = Path(__file__).resolve().parent.parent / "samples/CATCH.SL"
E_DATA = 0xB000
E_GS, E_TOP, E_HS = E_DATA + 0x06, E_DATA + 0x0A, E_DATA + 0x14
ATTR, INV, STATUS = 0x0E, 0x10, 0x0A
MARK, CTRL, EOF, ERR = 0x0C, 0x06, 0x0A, 0x04     # yellow, magenta, cyan, red
TAB_MARK, EOL_MARK = 9, 13                        # the font's marks
ROWS, COLS = 22, 80


def setUpModule():
    setup()


def reference(text, top, cursor, hs):
    """22 rows of (character, attribute) as the editor draws text from TOP:
    a TAB is its mark (yellow), other control characters ? (magenta); CR, LF
    and CR LF end a line, shown as the line end's mark (yellow), the text's
    end as [EOF] (cyan); the cell whose text position is the cursor is
    inverse (also at a line end). Columns left of HS are not shown."""
    rows, p, n = [], top, len(text)
    for _ in range(ROWS):
        row = [(32, ATTR)] * COLS
        if p is not None:
            q = p
            while q < n and text[q] not in (13, 10):
                q += 1
            for col in range(hs, hs + COLS):
                if p + col < q:
                    c = text[p + col]
                    row[col - hs] = (TAB_MARK, MARK) if c == 9 else (ord("?"), CTRL) if c < 32 else (c, ATTR)
            end = [(EOL_MARK, MARK)] if q < n else [(ord(c), EOF) for c in "[EOF]"]
            for i, cell in enumerate(end):
                if hs <= q - p + i < hs + COLS:
                    row[q - p + i - hs] = cell
            if p <= cursor <= q and hs <= cursor - p < hs + COLS:
                row[cursor - p - hs] = (row[cursor - p - hs][0], INV)
            if q >= n:
                p = None
            else:
                p = q + 2 if text[q] == 13 and q + 1 < n and text[q + 1] == 10 else q + 1
        rows.append(row)
    return rows


def next_line(text, p):
    """E_NEXTLINE: the next line's start and CF (no next line: the end)."""
    n = len(text)
    while p < n and text[p] not in (13, 10):
        p += 1
    if p >= n:
        return n, 1
    return (p + 2 if text[p] == 13 and p + 1 < n and text[p + 1] == 10 else p + 1), 0


def aligned_text(nl=b"\r\n"):
    """About 20K: a first line "A" so that, with CR LF, a CR is the last byte
    of the first 8K page and its LF the first of the second; 42-byte lines,
    one of them across 16384 in the middle; a TAB, a NUL and 80H-FFH."""
    lines = [b"A"] + [b"L%04d " % i + bytes(range(0x61, 0x61 + 34)) for i in range(470)]
    lines[100] = b"T\tAB\0C" + bytes(range(0x80, 0x9E)) + b"\x7fend"     # 40 bytes too
    return nl.join(lines) + nl


class Base(Editor):
    def word(self, address):
        return self.m.nx_peek(address) + 256 * self.m.nx_peek(address + 1)


class Screens(Base):
    def cells(self):
        return [[(self.m.nx_phys(10, 0x800 + 2 * (y * COLS + x)), self.m.nx_phys(10, 0x801 + 2 * (y * COLS + x)))
                 for x in range(COLS)] for y in range(24)]

    def check(self, text, what=""):
        self.wait_editor()
        top, cursor, hs = self.word(E_TOP), self.word(E_GS), self.word(E_HS)
        screen = self.cells()
        want = reference(text, top, cursor, hs)
        for y in range(ROWS):
            if screen[y] != want[y]:
                self.fail(f"{what}: row {y} (top {top}, cursor {cursor}, hs {hs})\n"
                          f" got  {screen[y]}\n want {want[y]}")
        # the status and message rows: whole rows, cut at the end
        self.assertEqual({a for _, a in screen[22]}, {STATUS}, what)
        self.assertEqual(len({a for _, a in screen[23]}), 1, what)
        return cursor

    def sweep_down(self, text, lines):
        for i in range(lines):
            self.ed_keys("DOWN")
            self.check(text, f"down {i}")

    def sweep_right(self, text, keys):
        for i in range(keys):
            self.ed_keys("RIGHT")
            self.check(text, f"right {i}")

    def go(self, line):
        self.cmd("G")
        self.answer(str(line))

    def test_page_boundaries_and_the_gap(self):
        text = aligned_text()
        self.assertEqual(text[8191:8193], b"\r\n")
        self.start(text)
        self.check(text, "loaded")
        # down through all of it: the lines after the gap (buffer positions
        # moved up by the gap) and before it, every page boundary on screen
        self.sweep_down(text, 472)
        # the cursor inside the lines across 8192 and 16384 (the gap there)
        for at in (8191, 16384):
            line = text[:at].count(b"\n") + 1
            self.go(line)
            self.sweep_right(text, 50)
        # and back up from the end, the gap behind
        self.go(472)
        for i in range(30):
            self.ed_keys("UP")
            self.check(text, f"up {i}")

    def test_line_end_styles(self):
        for nl in (b"\r", b"\n"):
            with self.subTest(nl=nl):
                text = aligned_text(nl)[:9000]
                self.start(text)
                self.check(text, "loaded")
                self.go(190)
                self.sweep_down(text, 40)
                self.sweep_right(text, 45)

    def test_long_lines_and_the_text_end(self):
        long = bytes(0x41 + i % 26 for i in range(200))
        text = b"short\r\n" + long + b"\r\n\r\n" + long[:81] + b"\r\nlast"      # no line end at the end
        self.start(text)
        self.ed_keys("DOWN")
        self.ed_keys("EDIT")                                    # to the end of the long line
        self.check(text, "long line end")
        self.assertEqual(self.word(E_HS) % 16, 0)
        self.assertGreater(self.word(E_HS), 0)
        for key in ("LEFT", "UP", "DOWN", "DOWN", "DOWN", "EDIT", "DOWN", "EDIT"):
            self.ed_keys(key)
            self.check(text, key)
        self.ed_keys("RIGHT")                                   # nowhere to go: the end
        self.check(text, "end")
        self.assertEqual(self.word(E_GS), len(text))
        self.ed_type("Z")
        self.ed_keys("ENTER")
        text += b"Z\r\n"
        self.assertEqual(self.check(text, "after the last line end"), len(text))

    def test_empty(self):
        self.start(b"")
        self.check(b"", "empty")
        self.ed_type("ab")
        self.check(b"ab", "typed")

    def test_message_colours(self):
        """A message that starts with E_ERR is red, as a whole row; others
        white."""
        self.start(b"ONE\r\nTWO\r\n")
        self.cmd("F")
        self.answer("XYZ")
        self.check(b"ONE\r\nTWO\r\n", "not found")
        self.assertEqual(self.screen()[23], "Not found.")
        self.assertEqual({a for _, a in self.cells()[23]}, {ERR})
        self.cmd("F")
        self.answer("TWO")
        self.wait_editor()
        self.assertEqual(self.screen()[23], "Found.")
        self.assertEqual({a for _, a in self.cells()[23]}, {ATTR})

    def test_full(self):
        """65,535 bytes: no gap at all (E_GS = E_GE)."""
        body = b"".join(b"// %05d " % i + b"y" * 30 + b"\r\n" for i in range(2000))[:65534]
        self.start(body, "FULL.SL")
        self.ed_keys("a")
        text = b"a" + body
        self.assertEqual(self.status()["len"], 65535)
        self.check(text, "full")
        for _ in range(3):
            self.ed_keys("PGDN")
            self.check(text, "full, page down")


class NextLine(Base):
    """E_NEXTLINE from every position against next_line, with the gap in
    the middle of a line; BC and DE kept."""

    def test_every_position(self):
        text = aligned_text()[:12000] + b"x\ry\nz"
        self.start(text)
        self.cmd("G")
        self.answer("150")
        for _ in range(10):
            self.ed_keys("RIGHT")                               # the gap inside line 150
        self.wait_editor()
        self.assertEqual(self.word(E_GS), 3 + 42 * 148 + 10)
        address = self.syms["EDITOR"]["E_NEXTLINE"]
        stack = self.lay["K_DATA"] - 0x180
        stop = self.lay["K_DATA"] - 0x100
        for p in list(range(0, 400)) + list(range(6000, 6500)) + list(range(8100, 8300)) + \
                list(range(len(text) - 300, len(text) + 1)):
            result = self.m.nx_call(address, 0, 0x1234, 0x5678, p, stack, stop, 2_000_000)
            self.assertEqual(result, 3, p)
            got = (self.m.nx_reg(5), self.m.nx_reg(2) & 1, self.m.nx_reg(3), self.m.nx_reg(4))
            self.assertEqual(got, next_line(text, p) + (0x1234, 0x5678), p)


class Speed(Base):
    """T-states (28MHz) per key: the redraw no longer depends on how much of
    the line is text (the old drawing was about 1.4M T a key)."""

    def key_cycles(self, key):
        self.wait_editor()
        start = self.m.nx_cycles()
        self.ed_keys(key)
        self.wait_editor()
        return self.m.nx_cycles() - start

    def test_redraw(self):
        text = CATCH.read_bytes()
        self.start(text)
        for key in ("DOWN", "RIGHT", "a", "DELETE", "ENTER", "DELETE"):
            self.assertLess(self.key_cycles(key), 300_000, key)
        for _ in range(25):
            self.ed_keys("DOWN")
        self.assertLess(self.key_cycles("DOWN"), 300_000, "scroll")
        self.assertLess(self.key_cycles("PGDN"), 700_000, "page down")

    def test_redraw_long_lines(self):
        """22 rows of 200 characters: the rest of each line is only scanned
        (the old drawing took 5.8M T)."""
        long = b"".join(b"X" * 200 + b"\r\n" for _ in range(40))
        self.start(long, "LONG.SL")
        self.assertEqual(self.status()["len"], len(long))
        self.assertIn("LONG.SL", self.screen()[22])
        self.assertLess(self.key_cycles("a"), 700_000, "long lines")
        self.assertEqual(self.status()["len"], len(long) + 1)

    def test_repeat_as_fe(self):
        """A held key: the first repeat after about 0.5 s, then every 60 ms
        (FE on LSX-Dodgers: 25 frames, then every 3)."""
        text = CATCH.read_bytes()
        self.start(text)
        self.wait_editor()
        row, bit = KEYS["6"]
        self.m.nx_keys(row, 0xFF ^ (1 << bit))
        self.m.nx_key_add(0, 0xFE)                              # CAPS 6: down
        taken = []
        for _ in range(12):
            self.assertEqual(self.run_editor_to(self.syms["EDITOR"]["E_KEY_GOT"]), 3)
            taken.append(self.m.nx_cycles())
            self.m.nx_run(1, 1)
        self.m.nx_keys(8, 0)
        gaps = [b - a for a, b in zip(taken, taken[1:])]
        self.assertAlmostEqual(gaps[0] / 28e6, 0.5, delta=0.05)
        for gap in gaps[1:]:
            self.assertAlmostEqual(gap / 28e6, 0.060, delta=0.006)


if __name__ == "__main__":
    unittest.main()
