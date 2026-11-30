"""x1 host: the storage in the EMM: the
EMM used as it is, behind the IDE's header."""
import unittest

from x1.harness_x1 import DOWN, EMM_512K, HEADER, NONE, X1Machine, setup


def setUpModule():
    setup()


class Storage(X1Machine):

    def base(self, page):
        """The EMM address of a page: 7 in each 64K, from 600H of it (n: its
        place in EM_PAGES)."""
        pages = [self.lay[n] for n in ("PG_DEMO", "PG_DATA", "PG_COMP0", "PG_COMP1")] + \
                [self.lay["PG_TEXT"] + i for i in range(8)]
        n = pages.index(page)
        return (n // 7) * 0x10000 + 0x600 + (n % 7) * 0x2000

    def setUp(self):
        super().setUp()
        self.to_key_wait()
        self.page = self.lay["PG_DATA"]
        self.win = self.lay["WIN_BASE"]

    def test_window_addresses(self):
        # T1-1: the four corners of the window are four different cells
        a, cf, *_ = self.call("K_SMAP", af=self.page << 8, de=1)
        self.assertEqual(cf, 0)
        for i, offset in enumerate((0x0000, 0x0FFF, 0x1000, 0x1FFF)):
            self.m.x1_poke(self.win + offset, 0x11 * (i + 1))
        self.call("K_SFLUSH")
        for i, offset in enumerate((0x0000, 0x0FFF, 0x1000, 0x1FFF)):
            self.assertEqual(self.m.x1_emm_peek(self.base(self.page) + offset), 0x11 * (i + 1))
            self.assertEqual(self.call("K_SPEEK", af=self.page << 8, hl=offset)[0], 0x11 * (i + 1))

    def test_window_and_direct(self):
        # T1-2: read, then write, the same page keeps the change; direct
        # reads and writes of the window's page go to the window
        before = self.m.x1_emm_peek(self.base(self.page) + 6)                 # (the demo's)
        self.call("K_SMAP", af=self.page << 8, de=0)
        self.m.x1_poke(self.win + 5, 0x55)
        self.call("K_SMAP", af=self.page << 8, de=1)
        self.call("K_SPOKE", af=self.page << 8, hl=6, de=0x66)
        self.assertEqual(self.m.x1_peek(self.win + 6), 0x66)
        self.assertEqual(self.call("K_SPEEK", af=self.page << 8, hl=5)[0], 0x55)
        self.assertEqual(self.m.x1_emm_peek(self.base(self.page) + 6), before)  # not yet
        other = self.lay["PG_TEXT"]
        self.call("K_SMAP", af=other << 8, de=0)                               # the first goes back
        self.assertEqual(self.emm_bytes(self.base(self.page) + 5, 2), b"\x55\x66")
        self.call("K_SPOKEW", af=self.page << 8, hl=0x1FFE, de=0xBEEF)         # not the window's
        self.assertEqual(self.emm_bytes(self.base(self.page) + 0x1FFE, 2), b"\xEF\xBE")
        self.assertEqual(self.call("K_SPEEKW", af=self.page << 8, hl=0x1FFE)[3], 0xBEEF)

    def test_blocks_and_the_port_after_bdos(self):
        # the model's BDOS moves the EMM port (as LSX's E: does); the
        # next write starts exactly where the kernel's note says the port is
        data = bytes(range(256)) * 2
        self.m.x1_load(0xC100, data, len(data))
        self.call("K_SWRITE", af=self.page << 8, hl=0x0100, de=0xC100, bc=0x100)
        self.call("K_BDOSCALL", bc=0x0019)
        self.call("K_SWRITE", af=self.page << 8, hl=0x0200, de=0xC200, bc=0x100)
        self.assertEqual(self.emm_bytes(self.base(self.page) + 0x0100, 0x200), data)
        self.assertEqual(self.m.x1_emm_peek(0x0abcde), 0)                      # not where the port was moved

    def test_refused(self):
        self.assertEqual(self.call("K_SREAD", af=self.page << 8, hl=0x1F00, de=0xC100, bc=0x101)[:2], (0xFD, 1))
        self.assertEqual(self.call("K_SWRITE", af=self.page << 8, hl=0, de=0xC100, bc=0)[:2], (0xFD, 1))
        self.assertEqual(self.call("K_SREAD", af=self.lay["PG_USCREEN"] << 8, hl=0, de=0xC100, bc=1)[:2], (0xFF, 1))
        self.assertEqual(self.call("K_SMAP", af=self.lay["PG_USCREEN"] << 8)[1], 1)
        # K_SPEEK's A is the error, not the last byte read
        self.call("K_SPOKE", af=self.page << 8, hl=3, de=0x77)
        self.assertEqual(self.call("K_SPEEK", af=self.page << 8, hl=3)[:2], (0x77, 0))
        self.assertEqual(self.call("K_SPEEK", af=self.page << 8, hl=0x2000)[:2], (0xFD, 1))
        self.assertEqual(self.call("K_SPEEK", af=self.lay["PG_USCREEN"] << 8, hl=0)[:2], (0xFF, 1))

    def test_the_empty_windows_mark_is_not_a_page(self):
        # page 0FFH with no page in the window
        self.call("K_SFLUSH")
        self.m.x1_poke(self.ksym["WIN_PAGE"], 0xFF)
        self.m.x1_poke(self.win, 0x77)
        self.assertEqual(self.call("K_SMAP", af=0xFF00, de=1)[1], 1)
        self.assertEqual(self.m.x1_peek(self.ksym["WIN_DIRTY"]), 0)
        self.assertEqual(self.call("K_PAGEFILL", af=0x1100, de=0xFF)[1], 1)
        self.assertEqual(self.m.x1_peek(self.win), 0x77)

    def test_pagefill(self):
        self.call("K_PAGEFILL", af=0xA700, de=self.page)
        self.assertEqual(set(self.emm_bytes(self.base(self.page), 0x2000)), {0xA7})
        self.call("K_SMAP", af=self.page << 8, de=0)
        self.call("K_PAGEFILL", af=0x3C00, de=self.page)                      # the window's page
        self.call("K_SFLUSH")
        self.assertEqual(set(self.emm_bytes(self.base(self.page), 0x2000)), {0x3C})

    def test_bdos_keeps_its_results_and_drops_keys(self):
        # the keys LSX took during a call are thrown away; the call's
        # own registers come back
        self.m.x1_typeahead(b"abc")
        a, cf, bc, de, hl = self.call("K_BDOSCALL", bc=0x0019)
        self.assertEqual(self.m.x1_typeahead_left(), 0)
        self.assertEqual((a, hl & 0xFF), (0, 0))
        self.assertEqual(self.m.x1_called_reg(8), 0)                                  # interrupts off again


class Measure(X1Machine):

    def test_sizes(self):
        n = self.ksym["EM_NPAGES"]                          # 7 pages in each 64K, from 600H
        need = n // 7 * 0x10000 + 0x600 + n % 7 * 0x2000
        for size, ok in ((EMM_512K, True), (need + 0x8000, True), (need, True), (need - 512, False), (0, False)):
            with self.subTest(size=size):
                self.emm(size, header=True)
                pattern = bytes((i * 7) & 255 for i in range(size))
                for i in range(8, min(size, 0x2000)):
                    self.m.x1_emm_poke(i, pattern[i])
                self.start()
                if ok:
                    self.to_key_wait()                  # (the pages from 600H on: SLANGIDE.DAT's now)
                    self.assertEqual(self.emm_bytes(8, 0x600 - 8), pattern[8:0x600])
                else:
                    self.run_to_lsx()
                    self.assertIn("no EMM" if size == 0 else "too small", self.console())


class Ask(X1Machine):

    def text(self):
        return "\n".join(bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)).decode("latin-1").rstrip()
                         for r in range(24))

    def test_no_header_asks(self):
        self.emm(EMM_512K, fill=0x5A)                   # someone's data (it may survive power off)
        self.start()
        self.key(ord("n"))
        self.run_to_lsx()
        self.assertIn("left as it was", self.console())
        self.assertEqual(set(self.emm_bytes(0, 0x4000)), {0x5A})
        self.start()
        self.to_key_wait()
        self.assertIn("what is in it now will be lost", self.text())
        self.key(ord("Y"))
        self.to_key_wait()
        self.assertEqual(self.emm_bytes(0, 8), HEADER)
        self.key(ord("Q"))
        self.run_to_lsx()
        self.start()                                    # the second time: no question
        self.to_key_wait()
        self.assertNotIn("Go on?", self.text())

    def at_the_load(self):
        """Run to the DAT's load (after the storage is ready) -> the screen."""
        self.m.x1_break_at(self.ksym["D_LOAD"])
        self.assertEqual(self.m.x1_run(100_000_000), 3)
        self.m.x1_break_at(65536)
        return self.text()

    def test_said_before_the_load(self):
        # the EMM taken: a line on the screen before the DAT's long load, as
        # the SWP and the hard disk's forms (the second start was blank)
        self.emm(EMM_512K, header=True)                 # the IDE's already: no question
        self.start()
        shown = self.at_the_load()
        self.assertEqual(shown.split("\n")[0], "Using the EMM...")
        self.to_key_wait()
        for fill, poke, asked in ((0x5A, None, "Go on?"), (0, 0x200, "Erase it for the IDE?")):
            with self.subTest(asked=asked):
                self.emm(EMM_512K, fill=fill, header=poke is not None)
                if poke is not None:
                    self.m.x1_emm_poke(poke, 0xEB)
                self.start()
                self.to_key_wait()
                self.m.x1_key(DOWN, ord("Y"))           # (key() runs on past the load)
                rows = self.at_the_load().split("\n")
                self.m.x1_key(NONE, 0)
                self.assertIn(asked, rows[0])
                self.assertEqual(rows[1], "Using the EMM...")
                self.to_key_wait()
        self.emm(EMM_512K, fill=0x5A)                   # no: not said
        self.start()
        self.to_key_wait()
        self.key(ord("n"))
        self.run_to_lsx()
        self.assertNotIn("Using", self.text())

    def test_the_header_with_more_than_0_after_it_asks(self):
        # the IDE's mark, but not 0 up to 5FFH: asked
        for at in (8, 0x0FF, 0x100, 0x5FF):
            with self.subTest(at=hex(at)):
                self.emm(EMM_512K, fill=0x5A)
                for i in range(0x600):
                    self.m.x1_emm_poke(i, HEADER[i] if i < 8 else 0)
                self.m.x1_emm_poke(at, 1)
                before = self.emm_bytes(0, 0x4000)
                self.start()
                self.key(ord("n"))
                self.run_to_lsx()
                self.assertIn("left as it was", self.console())
                self.assertEqual(self.emm_bytes(0, 0x4000), before)

    def test_e_formatted_over_the_ides_emm(self):
        # the IDE's header is still at 0, E: was formatted over it
        # (boot sector at 0200H), the RAM disk not seen through 1BH: asked
        self.m.x1_emm_poke(0x200, 0xEB)
        self.start()
        self.to_key_wait()
        self.assertIn("RAM disk (E:)", self.text())
        self.key(ord("n"))
        self.run_to_lsx()
        self.assertEqual(self.m.x1_emm_peek(0x200), 0xEB)

    def test_e_formatted_over_the_ides_emm_further_on(self):
        # E: moved 64K on (LSX's EMM n), formatted over the IDE's EMM
        self.m.x1_emm_poke(0x10200, 0xEB)
        self.start()
        self.to_key_wait()
        self.assertIn("RAM disk (E:)", self.text())
        self.key(ord("n"))
        self.run_to_lsx()
        self.assertEqual(self.m.x1_emm_peek(0x10200), 0xEB)

    def test_old_form_marks_with_the_ides_header(self):
        # the IDE's header kept, an old-form RAM disk (0FEH at 0400H)
        for address, mark in ((0x400, 0xFE), (0x10400, 0xFE), (0x10000, 0xEB)):
            with self.subTest(address=hex(address)):
                self.emm(EMM_512K, header=True)
                self.m.x1_emm_poke(address, mark)
                self.start()
                self.to_key_wait()
                self.assertIn("RAM disk (E:)", self.text())
                self.key(ord("n"))
                self.run_to_lsx()
                self.assertEqual(self.m.x1_emm_peek(address), mark)

    def test_text_is_never_where_marks_are(self):
        # the IDE's pages are never at 0-5FFH of a 64K, so text full
        # of 0EBH and 0FEH is not taken for a RAM disk
        for page in (self.lay["PG_TEXT"] + i for i in range(8)):
            n = [self.lay[x] for x in ("PG_DEMO", "PG_DATA", "PG_COMP0", "PG_COMP1")].__len__() + page - self.lay["PG_TEXT"]
            base = (n // 7) * 0x10000 + 0x600 + (n % 7) * 0x2000
            for i in range(0, 0x2000, 2):
                self.m.x1_emm_poke(base + i, 0xEB)
                self.m.x1_emm_poke(base + i + 1, 0xFE)
        self.start()
        self.to_key_wait()
        self.assertNotIn("RAM disk", self.text())

    def test_a_disk_in_the_last_part_of_the_emm(self):
        # an EMM whose last 64K is there in part; E: there
        pages = self.ksym["EM_NPAGES"]
        last = pages // 7 * 0x10000
        self.emm(last + 0x600 + pages % 7 * 0x2000, header=True)
        self.m.x1_emm_poke(last + 0x200, 0xEB)
        self.start()
        self.to_key_wait()
        self.assertIn("RAM disk (E:)", self.text())

    def test_the_disk_found_further_on_is_the_one_erased(self):
        # E: at 10200H, Y: that disk's first sectors go, and the next
        # start does not ask again
        self.m.x1_emm_poke(0x10200, 0xEB)
        self.m.x1_emm_poke(0x10201, 0x3C)
        self.start()
        self.to_key_wait()
        self.key(ord("y"))
        self.to_key_wait()
        self.key(ord("q"))
        self.run_to_lsx()
        self.assertEqual(set(self.emm_bytes(0x10000, 0x600)), {0})
        self.assertEqual(self.emm_bytes(0, 8), HEADER)
        self.start()
        self.to_key_wait()
        self.assertNotIn("RAM disk", self.text())

    def test_a_ram_disk_is_named_and_erased_at_the_end(self):
        # LSX's E: starts at EMM 0200H with its boot sector (CSCP)
        for address, mark in ((0x200, 0xEB), (0x000, 0xEB), (0x400, 0xFE)):
            with self.subTest(address=address):
                self.emm(EMM_512K, fill=0)
                self.m.x1_emm_poke(address, mark)
                self.m.x1_emm_poke(0x201, 0x3C)
                self.start()
                self.to_key_wait()
                self.assertIn("RAM disk (E:)", self.text())
                self.key(ord("y"))
                self.to_key_wait()
                flushes = self.m.x1_bdos_count(0x5F)                    # (the home folder's)
                self.key(ord("q"))
                self.run_to_lsx()
                self.assertEqual(set(self.emm_bytes(8, 0x600 - 8)), {0})  # the disk's first sectors gone
                self.assertEqual(self.emm_bytes(0, 8), HEADER)           # the IDE's from now on
                self.assertEqual(self.m.x1_bdos_count(0x5F), flushes + 1)


if __name__ == "__main__":
    unittest.main()
