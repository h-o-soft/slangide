"""x1: the runtime reads LSX-Dodgers' work area through LSXWORK (SLANG-compiler
7ca81a4): the cursor (+8EH), WIDTH's CRTC table and rows (+B0H, +97H), the
CTC (+8CH) and its IM 2 table (+C0H). A COM takes LSXWORK from the page of
(0001H) as it starts; a program run in the IDE has EE00H (lib/x1_ide.asm's
SLANGINIT: (0001H) is the IDE's gate then). The model's work area moved to
F400H (1.61a's; x1_lsx_page, the page EEH 0 then) shows a COM uses it there
and nothing at the fixed EExxH of 1.62c-1.64. The keys held: test_x1_keys
(Held)."""
import unittest

from x1.harness_x1 import TPA_TOP, setup
from x1.test_x1_compiler import RUN_STEPS, crlf, slangc_com
from x1.test_x1_run import X1Run
from x1.test_x1_turbo import TURBO

# 40 columns, then 80 (or 40 again), a LOCATE and a PRINT in each, the last
# with a new line: LSX's table and rows as the last WIDTH left them, its
# cursor at the start of the row below the last PRINT
SCREEN = ('MAIN()\nBEGIN\n  WIDTH(40);\n  LOCATE(3, 5);\n  PRINT("A40");\n'
          '  WIDTH({last});\n  LOCATE(10, 7);\n  PRINT("B{last}", /);\nEND;\n')

# PSG_INIT(1) (the driver on CTC channel 1, its entry in LSX's IM 2 table)
# and a tune; no PSG_END (the entry stays the program's), or with it
MUSIC = """#ASM
SOUNDDATA:
 DB 0
 DW STRK1,STRK2,STRK2
STRK1:
 DB 217,%10,209,24,14,200,0,14,209,24,28,28,14,200,0,14
 DB 254
STRK2:
 DB 217,%10,212,36,14,38,14,40,14,43,14,40,28,36,56,40
 DB 254
#END
"""
PSG = ('CONST MUS = SOUNDDATA;\nMAIN()\nBEGIN\n  PSG_INIT(1);\n  PSG_PLAY(MUS);\n{end}'
       '  PRINT("PSG", /);\nEND;\n' + MUSIC)
LSX_CTC1 = 0xDF79              # (x1_turbo: LSX's handler of its CTC's entries, at +C0H; +C2H 0)


def setUpModule():
    setup()


class Com(X1Run):
    """A COM (ours, written with ESC W, and slangc's) from LSX, its work area
    on page -> the text screen back in LSX."""

    def coms(self, source):
        source = crlf(source)
        (self.home / "SOURCE.COM").unlink(missing_ok=True)     # (no question to overwrite it)
        self.assertIn("Wrote SOURCE.COM", self.compile(source, "W"))
        return {"ours": (self.home / "SOURCE.COM").read_bytes(), "slangc": slangc_com(source)}

    def run_on(self, com, page, ctc=0):
        self.m.x1_init(TPA_TOP, 1)
        self.m.x1_vram_fill(0x20, 0x07)
        self.m.x1_disk(str(self.disk).encode())
        if ctc:
            self.m.x1_turbo(ctc, 1, 0, 0)
        self.m.x1_lsx_page(page)
        self.m.x1_load(0x0100, com, len(com))
        self.m.x1_cmdline(b"")
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1, f"not back in LSX (PC {self.m.x1_reg(0):04X})")
        self.assertEqual(self.m.x1_lsx_work(), page << 8)
        if page != 0xEE:
            self.assertEqual([a for a in range(0xEE00, 0xEF00) if self.m.x1_peek(a)], [])   # (nothing there)
        return self.vram()

    def word(self, at):
        return self.m.x1_peek(at) | self.m.x1_peek(at + 1) << 8

    def test_the_screen_lsx_is_left(self):
        for last in (80, 40):
            for name, com in self.coms(SCREEN.format(last=last)).items():
                for page in (0xEE, 0xF4):
                    with self.subTest(last=last, com=name, page=hex(page)):
                        self.run_on(com, page)
                        work = page << 8
                        self.assertEqual(self.m.x1_peek(work + 0xB1), last)       # LSX's table: R1
                        self.assertEqual(self.m.x1_crtc_reg(1), last)             # (the CRTC's)
                        self.assertEqual(self.m.x1_peek(work + 0x97), 25)         # its rows
                        self.assertEqual(self.word(work + 0x8E), 8 * last)        # its cursor: row 8
                        text = "".join(chr(self.m.x1_tvram(a)) for a in range(7 * last + 10, 7 * last + 13))
                        self.assertEqual(text, f"B{last}")

    def test_psg_init_on_lsxs_ctc(self):
        # PSG_INIT(1) takes LSX's _CTC (+8CH: the turbo's), puts CTC channel 1
        # to its time constant (the last OUT: 0) and its entry at +C2H; with
        # PSG_END, the channel reset (3) and the entry LSX's again
        for end, (ctc1, entry_kept) in (("", (0, False)), ("  PSG_END();\n", (3, True))):
            for name, com in self.coms(PSG.format(end=end)).items():
                for page in (0xEE, 0xF4):
                    with self.subTest(end=bool(end), com=name, page=hex(page)):
                        screen = self.run_on(com, page, ctc=TURBO)
                        self.assertIn("PSG", screen)
                        work = page << 8
                        self.assertEqual(self.m.x1_ctc1(), ctc1)
                        self.assertEqual(self.word(work + 0xC0), LSX_CTC1)      # (channel 0's: LSX's)
                        if entry_kept:
                            self.assertEqual(self.word(work + 0xC2), 0)
                        else:
                            self.assertTrue(0x0100 < self.word(work + 0xC2) < TPA_TOP)   # (the COM's)
                        self.assertNotEqual(self.m.x1_psg(7), 0xFF)              # (the driver's set up)

    def test_psg_init_without_a_ctc(self):
        # no CTC (LSX's _CTC 0): PSG_INIT(1) as PSG_INIT(0), channel 1 not touched
        for name, com in self.coms(PSG.format(end="")).items():
            with self.subTest(com=name):
                self.assertIn("PSG", self.run_on(com, 0xF4))
                self.assertEqual(self.m.x1_ctc1(), 0xFFFF)
                self.assertEqual(self.word(0xF4C2), 0)


class InTheIde(X1Run):
    """A program run in the IDE (EXTEND R): LSXWORK EE00H."""

    def test_psg_init_on_lsxs_ctc(self):
        # as a COM's, at EEC2H; the gate stops the channel and gives LSX its
        # entry back after (test_x1_run's test_ctc_channel_1_stopped)
        self.start(crlf(PSG.format(end="")))
        self.m.x1_turbo(TURBO, 1, 0, 0)
        before = self.m.x1_peek(0xEEC2) | self.m.x1_peek(0xEEC3) << 8
        self.cmd("R")
        self.m.x1_break_at(self.lay["RT_RETURN"])
        try:
            self.assertEqual(self.m.x1_run(RUN_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_ctc1(), 0)
        entry = self.m.x1_peek(0xEEC2) | self.m.x1_peek(0xEEC3) << 8
        self.assertTrue(0x0100 < entry < self.lay["RT_BASE"], hex(entry))
        self.assertTrue(any("PSG" in r for r in self.to_gate()))
        self.assertEqual(self.m.x1_peek(0xEEC2) | self.m.x1_peek(0xEEC3) << 8, before)
        self.assertEqual(self.m.x1_ctc1(), 3)
        self.assertEqual(self.back(), "Run ended: END")

    def test_locate_and_print_at_lsxs_cursor(self):
        # LOCATE and PRINT move LSX's cursor (EE8EH), WIDTH its table (EEB1H)
        self.start(crlf(SCREEN.format(last=40)))
        self.cmd("R")
        screen = self.to_gate()
        self.assertEqual(self.m.x1_peek(0xEEB1), 40)
        self.assertEqual(self.m.x1_peek(0xEE8E) | self.m.x1_peek(0xEE8F) << 8, 8 * 40)
        self.assertIn("B40", screen[3])                     # (row 7 of 40 columns: 80's row 3)
        self.assertEqual(self.back(), "Run ended: END")


if __name__ == "__main__":
    unittest.main()
