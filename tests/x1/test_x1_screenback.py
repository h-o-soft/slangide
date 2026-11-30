"""x1 host: the screen when the IDE comes back from a run (whole
again, whatever the program left: the CRTC's R12-R15, the priority, the
turbo's 1FB0H, the text past the IDE's rows, the graphics in both banks) and
at ESC Q (LSX's CRTC table as it was at the IDE's start; the palette not
touched: before, it was the standard one). Before a run nothing is
touched."""
import unittest

from x1.harness_x1 import CALL_SP, CALL_STOP, X1Machine, setup
from x1.test_x1_compiler import crlf
from x1.test_x1_run import X1Run
from x1.test_x1_turbo import TURBO


# A program that leaves what TILSPR and SPRLIB may leave: R12-R15, the
# priority, the turbo's 1FB0H, marks in the text past the IDE's 25 rows and
# in the graphics (bank 0 and, 1FD0H bit 3, bank 1), LSX's table's width.
LEAVES = crlf("""MAIN()
BEGIN
#ASM
 LD BC,$1800
 LD A,12
 OUT (C),A
 INC C
 LD A,4
 OUT (C),A
 DEC C
 LD A,13
 OUT (C),A
 INC C
 LD A,8
 OUT (C),A
 DEC C
 LD A,14
 OUT (C),A
 INC C
 LD A,3
 OUT (C),A
 DEC C
 LD A,15
 OUT (C),A
 INC C
 LD A,7
 OUT (C),A
 LD BC,$1300
 LD A,$FE
 OUT (C),A
 LD BC,$10AA
 OUT (C),C
 LD BC,$11CC
 OUT (C),C
 LD BC,$12F0
 OUT (C),C
 LD BC,$1FB0
 LD A,$80
 OUT (C),A
 LD BC,$3805
 LD A,$80
 OUT (C),A
 LD BC,$1FE0
 LD A,$0F
 OUT (C),A
 LD BC,$37E0
 LD A,'Z'
 OUT (C),A
 LD BC,$27E0
 LD A,3
 OUT (C),A
 LD BC,$4000
 LD A,$5A
 OUT (C),A
 LD BC,$FFFF
 OUT (C),A
 LD BC,$1FD0
 LD A,$30
 OUT (C),A
 LD BC,$8123
 LD A,$A5
 OUT (C),A
 LD BC,$1FD0
 LD A,$20
 OUT (C),A
#END
  WIDTH(40);
END;
""")


def setUpModule():
    setup()


class Back(X1Run):
    """The model as a turbo (LSX's _CTC is the turbo's CTC) or a plain X1."""

    MACHINE = (TURBO, 1, 0, 0)
    GDISK = 0

    def start(self, text=None, name="SOURCE.SL", **kw):
        if kw or text is None:
            X1Machine.start(self, **kw)
            if self.MACHINE:
                self.m.x1_turbo(*self.MACHINE)
            return
        (self.home / name).write_bytes(text)
        X1Machine.start(self)
        if self.MACHINE:
            self.m.x1_turbo(*self.MACHINE)
        self.m.x1_gdisk(self.GDISK)
        if getattr(self, "before", None):                       # (the machine as LSX left it)
            self.before()
        self.m.x1_poke(0xEE97, 24)                              # (LSX's _HEIGHT: a 24-row LSX)
        self.wait_editor()
        self.table = bytes(self.m.x1_peek(0xEEB0 + i) for i in range(16))   # (LSX's, at the start)
        self.load(name)

    def palette(self):
        return tuple(self.m.x1_palette(i) for i in range(3))

    def run_leaves(self):
        """LEAVES run, a key at its screen, the editor again -> the message."""
        self.run_ide(LEAVES)
        self.assertEqual((self.m.x1_peek(0xEE97), self.m.x1_peek(0xEEB1)), (25, 40))   # (WIDTH(40))
        self.assertEqual([self.m.x1_crtc_reg(r) for r in (14, 15)], [3, 7])   # (the cursor)
        self.assertEqual(self.m.x1_crtc_reg(12), 4)              # (as the program left it
        self.assertEqual(self.m.x1_prio(0), 0xFE)                #  until it is back: nothing
        message = self.back()                                   #  before or during the run)
        self.assertEqual([self.m.x1_crtc_reg(r) for r in (12, 13)], [0, 0])   # (at once: the kernel's
                                                                #  S_AGAIN)
        self.wait_editor()
        return message

    def test_whole_again_after_a_run(self):
        self.assertEqual(self.run_leaves(), "Run ended: END")
        self.assertEqual([self.m.x1_crtc_reg(r) for r in range(12, 16)], [0, 0, 0, 0])
        # the program left 40 columns (WIDTH(40)): the IDE is in 80 again, its
        # rows whole (the program's own width is the program's)
        self.assertEqual(self.m.x1_crtc_reg(1), 80)
        self.assertEqual(self.screen()[0].rstrip(), "MAIN()")
        self.assertEqual(self.m.x1_prio(0), 0)
        self.assertEqual((self.m.x1_zmode(0), self.m.x1_zmode(1) >= 2), (0, True))
        self.assertEqual(bytes(self.m.x1_tvram(i) for i in range(0x7D0, 0x800)), b" " * 48)
        self.assertEqual(set(self.m.x1_avram(i) for i in range(0x7D0, 0x800)), {7})
        self.assertEqual((self.m.x1_gram(0, 0x4000), self.m.x1_gram(1, 0x8123)), (0, 0))
        for bank in (0, 1):                                     # (all of both banks)
            self.assertEqual(max(self.m.x1_gram(bank, a) for a in range(0x4000, 0x10000)), 0, bank)
        self.assertEqual(self.m.x1_crt_mode() & 0x18, 0)        # (bank 0 shown and reached)
        self.assertEqual(self.palette(), (0, 0, 0))             # (after the analog mode)
        self.assertEqual((self.m.x1_kanji(5), self.m.x1_tmask()), (0, 0))   #

    def test_esc_q_gives_lsx_its_screen(self):
        self.run_leaves()
        self.assertEqual(self.palette(), (0, 0, 0))             # (back: hidden)
        for i in range(3):                                      # (another before ESC Q: still
            self.m.x1_palette_set(i, 0x55)                      #  that after it)
        writes = self.m.x1_palette_writes()
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual(bytes(self.m.x1_peek(0xEEB0 + i) for i in range(16)), self.table)
        self.assertEqual(self.m.x1_peek(0xEE97), 24)            # (WIDTH wrote 25)
        self.assertEqual(self.table[1], 80)
        self.assertEqual(self.palette(), (0x55, 0x55, 0x55))    # (the graphics not shown by it)
        self.assertEqual(self.m.x1_palette_writes(), writes)
        self.assertEqual(self.m.x1_prio(0), 0)
        self.assertEqual([self.m.x1_crtc_reg(r) for r in range(12, 16)], [0, 0, 0, 0])

    def outs(self, pairs):
        """OUT (port), value for each pair, from a few bytes in free RAM."""
        code = b"".join(bytes((0x01, p & 255, p >> 8, 0x3E, v, 0xED, 0x79)) for p, v in pairs) + b"\xC9"
        self.m.x1_load(0xC100, code, len(code))
        self.assertEqual(self.m.x1_call(0xC100, 0, 0, 0, 0, CALL_SP, CALL_STOP, 100_000), 3)

    def test_esc_q_puts_the_text_registers_back(self):
        # nothing ran, the text's registers not 0 (as LSX or
        # something before the IDE left them): ESC Q makes them 0 (the
        # display's start, the cursor; a turbo's text transparency and Kanji
        # selectors), the graphics' not touched
        self.start(crlf("MAIN() BEGIN END;\n"))
        self.outs([(0x1800, 12), (0x1801, 4), (0x1800, 13), (0x1801, 0x30), (0x1800, 14), (0x1801, 1),
                   (0x1800, 15), (0x1801, 2), (0x1FE0, 0x55), (0x3805, 0x80)])
        writes = (self.m.x1_palette_writes(), self.m.x1_zmode(1), self.m.x1_prio(1))
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual([self.m.x1_crtc_reg(r) for r in range(12, 16)], [0, 0, 0, 0])
        if self.MACHINE:
            self.assertEqual((self.m.x1_tmask(), self.m.x1_kanji(5)), (0, 0))
        self.assertEqual((self.m.x1_palette_writes(), self.m.x1_zmode(1), self.m.x1_prio(1)), writes)

    def test_a_turboz_left_analog(self):
        # LSX left a turboZ's palette analog (1FB0H bit 7), its
        # digital palette showing the graphics: the IDE's start makes it
        # digital (a turbo), so its screen hides them; ESC Q writes neither
        # the palette nor 1FB0H (they stay hidden). A plain X1: 1FB0H not
        # touched
        self.before = lambda: self.outs([(0x1000, 0xAA), (0x1100, 0xCC), (0x1200, 0xF0), (0x1FB0, 0x80)])
        self.start(crlf("MAIN() BEGIN END;\n"))
        if self.MACHINE:
            self.assertEqual(self.m.x1_zmode(0), 0)
            self.assertEqual(self.palette(), (0, 0, 0))
        else:
            self.assertEqual(self.m.x1_zmode(1), 1)                # (the test's own only)
        writes = (self.m.x1_palette_writes(), self.m.x1_zmode(1), self.m.x1_prio(1))
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual((self.m.x1_palette_writes(), self.m.x1_zmode(1), self.m.x1_prio(1)), writes)

    def test_esc_q_without_a_run(self):
        # nothing ran: LSX's table as it was, the palette the IDE's screen's
        # (the graphics hidden: a real X1's graphics hold what was drawn
        # before; before, it was the standard one)
        self.start(crlf("MAIN() BEGIN END;\n"))
        writes = (self.m.x1_palette_writes(), self.m.x1_zmode(1), self.m.x1_prio(1))
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual(bytes(self.m.x1_peek(0xEEB0 + i) for i in range(16)), self.table)
        self.assertEqual(self.palette(), (0, 0, 0))
        self.assertEqual((self.m.x1_palette_writes(), self.m.x1_zmode(1), self.m.x1_prio(1)), writes)   # (not the palette,
                                                                #  nor a turboZ's mode)


class BackWithAGDisk(Back):
    """G: holds LSX's RAM disk (in the graphics): never cleared;
    ESC Q leaves the palette as it is (as without one)."""

    GDISK = 1

    def test_whole_again_after_a_run(self):
        self.assertEqual(self.run_leaves(), "Run ended: END")
        self.assertEqual([self.m.x1_crtc_reg(r) for r in range(12, 16)], [0, 0, 0, 0])
        self.assertEqual(self.m.x1_prio(0), 0)
        self.assertEqual((self.m.x1_gram(0, 0x4000), self.m.x1_gram(0, 0xFFFF), self.m.x1_gram(1, 0x8123)),
                         (0x5A, 0x5A, 0xA5))                    # (as the program left them)
        self.assertEqual(self.palette(), (0, 0, 0))             # (hidden)

    def test_esc_q_leaves_a_palette_set(self):
        self.start(crlf("MAIN() BEGIN END;\n"))
        for i in range(3):                                      #
            self.m.x1_palette_set(i, 0x55)
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual(self.palette(), (0x55, 0x55, 0x55))


class BackOnAnX1(Back):
    """Not a turbo: 1FB0H never written, bank 1 not touched."""

    MACHINE = None

    def test_whole_again_after_a_run(self):
        self.assertEqual(self.run_leaves(), "Run ended: END")
        self.assertEqual(self.m.x1_zmode(1), 1)                 # (the program's own only)
        self.assertEqual([self.m.x1_crtc_reg(r) for r in range(12, 16)], [0, 0, 0, 0])
        self.assertEqual(self.m.x1_prio(0), 0)
        self.assertEqual(max(self.m.x1_gram(0, a) for a in range(0x4000, 0x10000)), 0)

    def test_esc_q_gives_lsx_its_screen(self):
        super().test_esc_q_gives_lsx_its_screen()
        self.assertEqual(self.m.x1_zmode(1), 1)


if __name__ == "__main__":
    unittest.main()
