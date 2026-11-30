"""x1 host: after the machine (X1turboZIII). The graphics hidden on
the IDE's screen (the palette), the compiler's lines and a word on screen
while it works and while the IDE comes back, E:'s swap file kept by the
filer."""
import unittest
from pathlib import Path

from x1.harness_x1 import CALL_SP, CALL_STOP, DOWN, EMM_512K, NONE, X1Machine, setup
from x1.test_x1_compiler import COMPILE_STEPS, crlf
from x1.test_x1_run import X1Run

HELLO = crlf('MAIN()\nBEGIN\n  PRINT("HELLO", /);\nEND;\n')
HIDDEN = (0, 0, 0)
SHOWN = (0xAA, 0xCC, 0xF0)
LINE = (Path(__file__).resolve().parents[2] / "samples-x1" / "LINE.SL").read_bytes()


def setUpModule():
    setup()


class Palette(X1Machine):

    def palette(self):
        return tuple(self.m.x1_palette(i) for i in range(3))

    def test_hidden_from_the_start(self):
        self.start()
        for i in range(3):                                      # (written, not as found)
            self.m.x1_palette_set(i, 0x55)
        self.to_key_wait()
        self.assertEqual(self.palette(), HIDDEN)

    def test_an_error_on_the_way_out(self):
        # K_ABORT (no EMM) writes nothing either
        self.emm(0)
        self.start()
        self.run_to_lsx()
        self.assertIn("no EMM", self.console())
        self.assertEqual(self.m.x1_palette_writes(), 3)         # (S_INIT's only)
        self.assertEqual(self.palette(), HIDDEN)


class Run(X1Run):

    def palette(self):
        return tuple(self.m.x1_palette(i) for i in range(3))

    def text(self):
        """The text VRAM's 25 rows as they are now."""
        return [bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)).decode("latin-1").rstrip()
                for r in range(25)]

    def to(self, name, steps=COMPILE_STEPS):
        self.m.x1_break_at(self.ksym[name] if isinstance(name, str) else name)
        try:
            self.assertEqual(self.m.x1_run(steps), 3, f"not at {name} (PC {self.m.x1_reg(0):04X})")
        finally:
            self.m.x1_break_at(65536)

    def test_hidden_carried_to_the_program(self):
        # the program starts with the IDE's palette (nothing written
        # from ESC R to 0100H)
        self.start(HELLO)
        self.assertEqual(self.palette(), HIDDEN)
        writes = self.m.x1_palette_writes()
        self.cmd("R")
        self.to(0x0100)
        self.assertEqual(self.m.x1_palette_writes(), writes)
        self.assertEqual(self.palette(), HIDDEN)
        self.to_gate()                                          # (the program's screen till a key:
        self.assertEqual(self.m.x1_palette_writes(), writes)    #  as it ran)
        self.assertEqual(self.palette(), HIDDEN)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.palette(), HIDDEN)

    def test_kept_back_in_lsx(self):
        # (not the standard palette any more):
        # ESC Q leaves the palette hidden, as the IDE's screen has it (a real
        # X1's graphics hold what was drawn; the rest of ESC Q:
        # tests/x1/test_x1_screenback.py)
        self.start(HELLO)
        self.assertEqual(self.palette(), HIDDEN)
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual(self.palette(), HIDDEN)

    def test_the_line_sample_shows_its_graphics(self):
        # samples-x1/LINE.SL: GRDISP(1) shows them while it runs (the line
        # seen); back in the IDE they are hidden again
        self.start(LINE)
        self.cmd("R")
        screen = self.to_gate()
        self.assertTrue(any("LINE" in r for r in screen))
        self.assertEqual(self.palette(), SHOWN)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.palette(), HIDDEN)

    def test_compiling_said_then_the_compilers_lines(self):
        self.start(HELLO)
        self.cmd("R")
        self.to("K_RUNCOMP_COMPILER")                          # (its parts not read yet)
        self.assertEqual(self.text()[23], "Compiling...")
        self.to("K_TEXTCOPY")                                  # (just after its title)
        self.assertIn("SLANG compiler", self.text())
        self.assertNotIn("Compiled.", self.text())
        self.to("K_RUNIMAGE")
        screen = self.text()
        self.assertIn("SLANG compiler", screen)
        self.assertIn("Compiled.", screen)

    def test_a_key_while_the_ide_is_checked(self):
        # the key that ends the program's screen pressed while the parts are
        # checked: the IDE's screen at once, the check goes on, its result as
        # without (nothing read again)
        self.start(HELLO)
        self.cmd("R")
        self.to("K_CHECKPARTS", COMPILE_STEPS * 2)
        self.m.x1_key(DOWN, ord(" "))
        self.to("K_BACKSCREEN")
        self.assertEqual(self.m.x1_peek(self.ksym["K_RETBACK"]), 0)
        self.to("K_RETURN_CHECKED")                            # (the check done after it)
        self.assertIn("Back to the IDE...", self.text())
        self.assertEqual(self.palette(), HIDDEN)
        self.assertEqual(self.m.x1_peek(self.ksym["K_PARTSBAD"]), 0)
        self.m.x1_key(NONE, 0)
        self.wait_editor()
        self.assertEqual(self.screen()[23].rstrip(), "Run ended: END")

    def test_twice_once_each(self):
        # a key during the check, then a key after it, in
        # one session: each run's IDE screen comes back once
        for during in (True, False):
            with self.subTest(during=during):
                if during:
                    self.start(HELLO)
                self.cmd("R")
                if during:
                    self.to("K_CHECKPARTS", COMPILE_STEPS * 2)
                    self.m.x1_key(DOWN, ord(" "))
                else:
                    self.to_gate()
                    self.m.x1_key(DOWN, ord(" "))
                self.to("K_BACKSCREEN")
                self.assertEqual(self.m.x1_peek(self.ksym["K_RETBACK"]), 0)   # (new this run)
                crtc = self.m.x1_crtc_count()
                self.m.x1_run(1)
                self.to("K_RETURN_UP")
                self.assertEqual(self.m.x1_peek(self.ksym["K_RETBACK"]), 1)
                self.assertEqual(self.m.x1_crtc_count() - crtc, 14)    # (one repaint: R0-R13)
                self.m.x1_key(NONE, 0)
                self.wait_editor()
                self.assertEqual(self.screen()[23].rstrip(), "Run ended: END")

    def test_a_part_damaged_after_the_key_is_found(self):
        # the key pressed as the check begins, then the
        # compiler's first page damaged (checked after the editor's: not yet):
        # found, said, read again
        self.start(HELLO)
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_COMP0"]
        at = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.cmd("R")
        self.to("K_CHECKPARTS", COMPILE_STEPS * 2)
        self.m.x1_key(DOWN, ord(" "))
        self.to("K_BACKSCREEN")
        for i in range(8):
            self.m.x1_emm_poke(at + i, 0xFF)
        self.to("K_RETURN_CHECKED")
        self.assertEqual(self.m.x1_peek(self.ksym["K_PARTSBAD"]), 0xFF)
        self.m.x1_key(NONE, 0)
        self.to("D_LOAD")
        self.assertIn("Reading SLANGIDE.DAT again...", self.text())
        self.wait_editor()
        self.assertEqual(self.screen()[23].rstrip(), "Run ended: END")


class OutWithTheScreenBack(X1Run):
    """LSX warm boots while SLANGIDE.DAT is read
    again (the IDE's screen back: the graphics hidden), and again on the way
    out (K_RETURN_LSX straight to K_ABORT_RESTORE): LSX gets them shown."""

    def setUp(self):
        super().setUp()
        self.emm(EMM_512K, edisk=True)

    def test_shown_after_two_warm_boots(self):
        self.start(HELLO)
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_COMP0"]
        at = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS * 2), 3)
        self.m.x1_break_at(65536)
        for i in range(8):                                      # (found by the check: read again)
            self.m.x1_emm_poke(at + i, 0xFF)
        self.to_gate()
        self.m.x1_key(DOWN, ord(" "))
        self.m.x1_run(300_000)
        self.m.x1_key(NONE, 0)                                  # (let go: then the reading)
        self.m.x1_break_at(self.ksym["D_LOAD"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertEqual(tuple(self.m.x1_palette(i) for i in range(3)), HIDDEN)
        writes = self.m.x1_palette_writes()
        self.m.x1_bdos_wboot(0x06, 1, 1000)                     # (each call from now: K_BDOSCALL's 06H)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS * 2), 1)
        self.assertGreaterEqual(self.m.x1_peek(self.ksym["K_LSXSEEN"]), 2)
        self.assertEqual(self.m.x1_palette_writes(), writes)    # (as it was)
        self.assertEqual(tuple(self.m.x1_palette(i) for i in range(3)), HIDDEN)


class WarmBootInTheEditor(X1Run):
    """LSX warm boots while the editor saves (a
    disk it cannot write): LSX gets its page 0 and its key interrupt back
    (K_WBOOT); the palette as it was."""

    def test_while_saving(self):
        self.start(HELLO)
        page0 = bytes(self.m.x1_peek(a) for a in range(8))
        self.assertEqual(self.m.x1_peek(1) | self.m.x1_peek(2) << 8, self.ksym["K_WBOOT"])
        self.ed_type("X")
        self.m.x1_bdos_wboot(0x10, 1, 1000)                     # (the save's close)
        writes = self.m.x1_palette_writes()
        self.cmd("S")
        self.run_to_lsx()
        self.assertEqual(self.m.x1_palette_writes(), writes)
        self.assertEqual(tuple(self.m.x1_palette(i) for i in range(3)), HIDDEN)
        self.assertEqual(self.m.x1_sub_vec(), 0xC8)
        self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8))[3:], page0[3:])
        self.assertEqual(self.m.x1_peek(1) | self.m.x1_peek(2) << 8,
                         self.page0[1] | self.page0[2] << 8)    # (LSX's warm boot again)


class WarmBootMakingTheSwapFile(X1Machine):
    """LSX warm boots on the first write
    of the swap file the IDE is making, or just after its 16H (before the
    IDE took it as its own): the file goes, and the IDE starts again."""

    def test_just_after_it_is_made(self):
        self.emm(EMM_512K, edisk=True)
        self.start()
        self.m.x1_break_at(self.ksym["SW_SETUP_MAKE"])
        self.assertEqual(self.m.x1_run(20_000_000), 3)
        self.m.x1_break_at(self.ksym["K_BDOSCALL_KEY"])         # (the 16H done: its type-ahead
        self.assertEqual(self.m.x1_run(1_000_000), 3)           #  emptied next)
        self.m.x1_break_at(65536)
        self.assertIsNotNone(self.efile("SLANGIDE.SWP"))
        self.assertEqual(self.m.x1_peek(self.ksym["SW_OWN"]), 0)
        self.m.x1_bdos_wboot(0x06, 1, 1)
        self.run_to_lsx()
        self.assertIsNone(self.efile("SLANGIDE.SWP"))
        self.start()
        self.to_key_wait()

    def test_starts_again(self):
        self.emm(EMM_512K, edisk=True)
        self.start()
        self.m.x1_bdos_wboot(0x26, 1, 1)                        # (the first write: once)
        self.run_to_lsx()
        self.assertIsNone(self.efile("SLANGIDE.SWP"))
        self.assertEqual(self.m.x1_palette_writes(), 3)         # (S_INIT's only)
        self.start()                                            # (E: as it is: no FORMAT E:)
        self.to_key_wait()
        self.assertIsNotNone(self.efile("SLANGIDE.SWP"))


class Tab(X1Run):
    """The X1's TAB key puts a TAB in the text (shown as its mark,
    one column, as a TAB in a file was)."""

    def test_a_tab_typed(self):
        self.start(crlf("A\n"))
        self.press(0x09)                                        # (the sub CPU's ASCII for TAB)
        self.ed_type("B")
        self.assertEqual(self.status()["col"], 3)               # (one column each)
        self.assertEqual(self.save(), b"\tBA\r\n")

class SwapFileKept(X1Run):
    """E: formatted: the filer keeps SLANGIDE.SWP on E: (any folder
    of E:, as the kernel does); another drive's is a file as any other."""

    def setUp(self):
        super().setUp()
        self.emm(EMM_512K, edisk=True)

    def folder(self, path):
        self.cmd("L")
        self.ed_keys(":")
        self.answer(path)
        self.wait_editor()

    def test_e_roots_kept(self):
        self.start(HELLO)
        for key in ("D", "R"):
            with self.subTest(key=key):
                self.folder("E:/")
                self.assertTrue(any("SLANGIDE.SWP" in row for row in self.screen()))
                self.ed_keys(key)                               # (the only entry: selected)
                if key == "R":
                    self.answer("OTHER.SWP")                    # (the name asked first)
                self.assertIn("Used by the IDE: not that one.", self.message())
                self.ed_keys("BREAK")
                self.wait_editor()
        self.assertIsNotNone(self.efile("SLANGIDE.SWP"))

    def test_the_same_name_in_another_folder(self):
        work = self.disk / "A" / "WORK"
        work.mkdir()
        (work / "SLANGIDE.SWP").write_bytes(b"not the IDE's")
        self.start(HELLO)
        self.folder("A:/WORK")
        self.ed_keys("DOWN")                                    # (".." first)
        self.ed_keys("D")
        self.ed_keys("Y")
        self.wait_editor()
        self.assertFalse((work / "SLANGIDE.SWP").exists())

    def test_a_warm_boot_in_its_folders_list(self):
        # LSX warm boots as the filer lists E:
        # (its search found the swap file): back in LSX, the swap file kept
        # (the SWP form keeps it for the next start)
        self.start(HELLO)
        self.cmd("L")                                           # (the IDE's folder listed)
        self.ed_keys(":")
        for _ in range(40):
            self.ed_keys("DELETE")
        self.ed_type("E:/")
        self.wait_editor()
        self.m.x1_bdos_wboot(0x12, 1, 1)                        # (E:'s list's next entry)
        self.m.x1_key(DOWN, 13)
        self.run_to_lsx()
        self.assertIsNotNone(self.efile("SLANGIDE.SWP"))

    def test_copied_over_refused(self):
        # a copy whose destination is E:'s
        # SLANGIDE.SWP (the filer's destination check)
        work = self.disk / "A" / "WORK"
        work.mkdir()
        (work / "ONLY.TXT").write_bytes(b"only")
        self.start(HELLO)
        self.folder("A:/WORK")
        self.ed_keys("DOWN")                                    # (".." first)
        self.ed_keys("C")
        self.answer("E:/SLANGIDE.SWP")
        self.assertIn("Used by the IDE: not that one.", self.message())

    def test_the_filers_check(self):
        # E_PROTFILE itself (the model's E: has
        # no folders): any folder of E:, not another drive or name
        self.start(HELLO)
        for path, kept in (("E:/SLANGIDE.SWP", True), ("e:/slangide.swp", True),
                           ("E:/WORK/SLANGIDE.SWP", True), ("A:/SLANGIDE.SWP", False),
                           ("E:/OTHER.SWP", False), ("E:/WORK/SLANGIDE.SWPX", False)):
            with self.subTest(path=path):
                data = path.encode() + b"\0"
                self.m.x1_load(0x2F00, data, len(data))         # (K_XFER: free while the editor waits)
                self.assertEqual(self.m.x1_call(self.esym["E_PROTFILE"], 0, 0, 0, 0x2F00,
                                                CALL_SP, CALL_STOP, 200_000), 3)
                self.assertEqual(bool(self.m.x1_called_reg(2) & 0x40), kept)   # (Z: kept)



if __name__ == "__main__":
    unittest.main()
