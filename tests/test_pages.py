"""B tests: the page map (the demo component's P), before the user's pages
are decided. The model is a 1MB machine: 8K pages 0-95, 0-17 NextZXOS's,
IDE_BANK allocates from the top.
"""
import unittest

from harness import USER_PAGES, Machine, setup
from test_kernel import RunMachine
from test_editor import STEPS, Editor


def setUpModule():
    setup()


class PageMap(Machine):
    def test_map(self):
        self.boot()
        self.press("P")
        self.wait_key()
        rows = self.screen()
        # PB1, PB2: 30-55 are the user's, the IDE's pages lie above them
        self.assertEqual(rows[0], "8K pages of ZX memory (IDE_BANK): total 96, available 15")
        self.assertEqual(rows[1], "The IDE's pages: 59-95, 37")
        self.assertTrue(rows[2].startswith("Layer 2 16K banks (NextReg 12H/13H): "))
        self.assertEqual(rows[4], "  0 " + "#" * 18 + "." * 12 + "U" * 26 + "." * 3 + "I" * 5)
        self.assertEqual(rows[5], " 64 " + "I" * 32)
        self.assertEqual(rows[6], "Last refusal code: 36. Available after the map: 15")
        # every page reserved for the map was freed again
        self.assertEqual(self.m.nx_allocated(), 37 + USER_PAGES)

    def test_a_failed_query_shows_its_code(self):
        # the error code survives printing its prefix
        self.boot()
        self.m.nx_fail_hook(0x94, 1, 0)                     # the next IDE_BANK fails
        self.press("P")
        self.wait_key()
        rows = self.screen()
        self.assertEqual(rows[0], "8K pages of ZX memory (IDE_BANK): total  code 6")
        self.assertEqual(rows[1], "Done. Press a key.")


    def test_quit_frees_the_users_pages(self):
        # PB3
        self.boot()
        self.press("Q")
        self.assertEqual(self.m.nx_run(1_000_000, 1), 2, "soft reset expected")
        self.assertEqual(self.m.nx_allocated(), 0)


class StartRefused(Machine):
    """PB4, PB5, PB7: no start without the user's pages; nothing is kept."""

    def refused(self):
        self.assertEqual(self.m.nx_run(20_000_000, 1), 1, "HALT after the failure message")
        self.assertIn(b"pages 30-55", self.m.nx_output())

    def test_a_users_page_in_use(self):
        self.m.nx_take_page(40)
        self.refused()
        self.assertEqual(self.m.nx_allocated(), 1, "only the page taken before")

    def test_no_room_for_the_ide(self):
        self.m.nx_fault(0, 3)                               # the third allocation fails
        self.refused()
        self.assertEqual(self.m.nx_allocated(), 0)

    def test_the_ide_would_come_below_56(self):
        # with 92-95 in use, the IDE would get 29 (Layer 2's)
        for page in (92, 93, 94, 95):
            self.m.nx_take_page(page)
        self.refused()
        self.assertEqual(self.m.nx_allocated(), 4, "only the pages taken before")


class UserPages(RunMachine):
    def test_a_program_writes_the_users_pages(self):
        # PB6: nothing of the IDE is reloaded; the pages keep what was written
        self.run_program("USERPG")
        info = self.runinfo()
        self.assertEqual((info[self.lay["RI_REASON"]], info[self.lay["RI_FLAGS"]]), (0, 0))
        self.assert_ide_state()
        self.assertEqual(self.m.nx_phys(self.lay["PG_USER_FIRST"], 0), 0x5A)
        self.assertEqual(self.m.nx_phys(self.lay["PG_USER_LAST"], 0), 0x5A)


WIDE = (b"CONST __RAM2MB = 1;\r\n"
        b"MAIN()\r\nBEGIN\r\n"
        b"  ZXN_SET_BANK_8K(2, 185); MEM[$4000] = $5A;\r\n"
        b"  ZXN_SET_BANK_8K(2, 56); MEM[$4000] = $A5;\r\n"
        b"  ZXN_SET_BANK_8K(2, 10);\r\n"
        b"END;\r\n")


class Wide(Editor):
    """CONST __RAM2MB reserves 56-185 for each run (a 2MB Next)."""

    def test_a_2mb_next(self):
        # PB8: reserved for the run, written, given back
        self.m.nx_ram_2mb()
        self.start(WIDE)
        frees = self.m.nx_free_calls()
        self.run_text()
        self.assertIn("Run ended: END", self.screen()[23])
        self.assertEqual((self.m.nx_phys(185, 0), self.m.nx_phys(56, 0)), (0x5A, 0xA5))
        self.assertEqual(self.m.nx_free_calls() - frees, 130)
        self.assertEqual(self.m.nx_allocated(), 37 + USER_PAGES)
        # the map shows them as the user's (free between runs)
        self.cmd("T")
        self.wait_key()
        self.press("P")
        self.wait_key()
        rows = self.screen()
        self.assertEqual(rows[4], "  0 " + "#" * 18 + "." * 12 + "U" * 34)
        self.assertEqual(rows[5], " 64 " + "U" * 64)
        self.assertEqual(rows[6], "128 " + "U" * 58 + "." + "I" * 5)   # the model's IDE: 187-223

    def refused(self, code):
        self.cmd("R")
        self.wait_key(STEPS)                                    # the compiler's screen
        text = self.text()
        self.assertIn(f"The run was refused (step P, code {code}).", text)
        self.assertIn("Needs a 2MB Next, pages 56-185 free (CONST __RAM2MB).", text)

    def test_a_1mb_next(self):
        # PB9: page 59 is the IDE's; nothing is kept
        self.start(WIDE)
        self.refused(36)
        self.assertEqual(self.m.nx_allocated(), 37 + USER_PAGES)

    def test_a_page_in_use(self):
        # PB10
        self.m.nx_ram_2mb()
        self.m.nx_take_page(100)
        self.start(WIDE)
        self.refused(36)
        self.assertEqual(self.m.nx_allocated(), 37 + USER_PAGES + 1)

    def test_without_the_const(self):
        # PB11: after a __RAM2MB run, a program without the
        # CONST (and one with 0) reserves nothing on the same machine
        self.m.nx_ram_2mb()
        (self.root / "NOWIDE.SL").write_bytes(WIDE.replace(b"CONST __RAM2MB = 1;", b""))
        (self.root / "ZERO.SL").write_bytes(WIDE.replace(b"__RAM2MB = 1", b"__RAM2MB = 0"))
        self.start(WIDE)
        frees = self.m.nx_free_calls()
        self.run_text()
        self.assertEqual(self.m.nx_free_calls() - frees, 130)
        for name in ("NOWIDE.SL", "ZERO.SL"):
            self.load(name)
            frees = self.m.nx_free_calls()
            self.run_text()
            self.assertIn("Run ended: END", self.screen()[23])
            self.assertEqual(self.m.nx_free_calls(), frees, name)

    def test_a_refusal_after_reserving_gives_them_back(self):
        # PB12: the autosave fails after the reservation
        self.m.nx_ram_2mb()
        self.start(WIDE)
        self.cmd("R")
        self.assertEqual(self.run_to(self.k("K_AUTOSAVE"), STEPS), 3)
        self.m.nx_fail_hook(0x9A, 1, 0)                     # its F_OPEN fails
        self.wait_key(STEPS)
        self.assertIn("The run was refused (step A", self.text())
        self.assertEqual(self.m.nx_allocated(), 37 + USER_PAGES)
        self.press(" ")
        self.wait_editor(STEPS)
        self.run_text()                                     # again: it runs
        self.assertIn("Run ended: END", self.screen()[23])
        self.assertEqual(self.m.nx_allocated(), 37 + USER_PAGES)


if __name__ == "__main__":
    unittest.main()
