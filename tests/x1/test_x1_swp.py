"""x1 host: the storage as E:SLANGIDE.SWP when E: holds LSX's RAM disk
."""
import unittest

from x1.harness_x1 import EMM_512K, X1Machine, build, setup

SWP = "SLANGIDE.SWP"
PAGES = NEED = None         # the storage's pages (src/x1/kernel/EMM.ASM EM_PAGES), the file's size


def setUpModule():
    global PAGES, NEED
    PAGES = setup()["kernel"]["EM_NPAGES"]
    NEED = 512 + PAGES * 0x2000


class Swp(X1Machine):

    def setUp(self):
        super().setUp()
        self.emm(EMM_512K, edisk=True)
        self.keep = bytes((i * 31) & 255 for i in range(3000))
        self.m.x1_efile_put(b"KEEP.TXT", self.keep, len(self.keep))
        self.free0 = self.m.x1_efree()

    def started(self):
        self.start()
        self.to_key_wait()

    def quit(self):
        self.key(ord("Q"))
        self.run_to_lsx()

    def test_pages_in_the_file(self):
        self.started()
        swp = self.efile(SWP)
        self.assertEqual(len(swp), NEED)
        self.assertEqual(swp[:8], b"SLIDSWP1")
        self.assertEqual(swp[12:16], bytes([PAGES, 0, 0, 0]))
        page = self.lay["PG_DATA"]                  # n = 1 in EM_PAGES
        self.call("K_PAGEFILL", af=0x5A00, de=page)
        swp = self.efile(SWP)
        self.assertEqual(set(swp[512 + 0x2000:512 + 0x4000]), {0x5A})   # through the file
        self.assertNotIn(0x5A, swp[512:512 + 0x2000])                   # page 0 untouched
        free = self.m.x1_efree()
        self.quit()
        self.assertEqual(len(self.efile(SWP)), NEED)                     # kept at the end
        self.assertEqual(self.m.x1_bdos_count(0x13), 0)
        self.assertEqual(self.efile("KEEP.TXT"), self.keep)
        self.assertEqual(self.m.x1_efree(), free)

    def test_files_on_e(self):
        # E:'s root as any folder: made, renamed, deleted,
        # listed; the swap file still refused
        self.started()
        page = self.lay["PG_DATA"]
        def name(at, text):
            self.m.x1_load(at, text.encode() + b"\0", len(text) + 1)
        name(0xC100, "E:/N.TXT")
        handle, cf, *_ = self.call("K_FOPEN", bc=0x0600, hl=0xC100)      # FA_CREATE_NEW_W
        self.assertEqual(cf, 0)
        self.call("K_PAGEFILL", af=0x4100, de=page)
        self.assertEqual(self.call("K_FWRITE", af=handle << 8, de=page, hl=0, bc=5)[1], 0)
        self.assertEqual(self.call("K_FCLOSE", af=handle << 8)[1], 0)
        name(0xC140, "E:/M.TXT")
        self.assertEqual(self.call("K_FRENAME", hl=0xC100, de=0xC140)[:2], (0, 0))
        self.assertEqual(self.efile("M.TXT"), b"AAAAA")
        name(0xC100, "E:/" + SWP)
        self.assertEqual(self.call("K_FRENAME", hl=0xC100, de=0xC140)[1], 1)
        name(0xC100, "E:/")
        self.assertEqual(self.call("K_OPENDIR", hl=0xC100, bc=0x1000)[1], 0)
        names = []
        while True:
            a, cf, *_ = self.call("K_READDIR", af=0xFE00, de=page, hl=0x0200)
            self.assertEqual(cf, 0)
            if a == 0:
                break
            names.append(bytes(self.call("K_SPEEK", af=page << 8, hl=0x0201 + i)[0]
                               for i in range(12)).split(b"\0")[0])
        self.assertEqual(set(names), {b"KEEP.TXT", b"M.TXT", SWP.encode()})
        self.assertEqual(self.call("K_FUNLINK", hl=0xC140)[:2], (0, 0))
        self.assertIsNone(self.efile("M.TXT"))

    def test_made_8k_at_a_time_and_said(self):
        # the swap file's sectors 16 at a time (one
        # 26H each, was one each), a line on the screen before it is made
        self.start()
        self.m.x1_break_at(self.ksym["SW_WRITE"])
        self.assertEqual(self.m.x1_run(20_000_000), 3)
        self.m.x1_break_at(65536)
        shown = "\n".join(bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)).decode("latin-1")
                          for r in range(25))
        self.assertIn("Making E:SLANGIDE.SWP", shown)
        before = self.m.x1_bdos_count(0x26)
        self.to_key_wait()
        writes = self.m.x1_bdos_count(0x26) - before
        self.assertEqual(writes, (PAGES * 16 + 1 + 15) // 16)
        self.assertEqual(len(self.efile(SWP)), NEED)
        self.quit()

    def test_a_later_block_not_written(self):
        # the second 8K block of the swap file fails:
        # the start stops, the file made this time is gone, E:'s other
        # files are as they were
        self.start()
        self.m.x1_break_at(self.ksym["SW_SETUP_MAKE"])
        self.assertEqual(self.m.x1_run(5_000_000), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_fail(0x26, 2, 1)
        self.run_to_lsx()
        self.m.x1_bdos_fail(0x26, 1, 0)
        self.assertIn("not enough room on E:", self.console())
        self.assertIsNone(self.efile(SWP))
        self.assertEqual(self.efile("KEEP.TXT"), self.keep)
        # A = 0, but fewer bytes than asked (HL = 0)
        self.emm(EMM_512K, edisk=True)
        self.m.x1_efile_put(b"KEEP.TXT", self.keep, len(self.keep))
        free = self.m.x1_efree()
        self.start()
        self.m.x1_break_at(self.ksym["SW_SETUP_MAKE"])
        self.assertEqual(self.m.x1_run(5_000_000), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_fail_a(0)
        self.m.x1_bdos_fail(0x26, 2, 1)
        self.run_to_lsx()
        self.assertIn("not enough room on E:", self.console())
        self.assertIsNone(self.efile(SWP))
        self.assertEqual(self.efile("KEEP.TXT"), self.keep)
        self.assertEqual(self.m.x1_efree(), free)

    def shown_at_ready(self):
        """Run to SW_SETUP_READY (the storage ready): the screen's text."""
        self.m.x1_break_at(self.ksym["SW_SETUP_READY"])
        self.assertEqual(self.m.x1_run(50_000_000), 3)
        self.m.x1_break_at(65536)
        return "\n".join(bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)).decode("latin-1")
                         for r in range(25))

    def header_at(self):
        """Where the SWP's header is in the EMM (its bytes 16-18)."""
        return int.from_bytes(self.efile(SWP)[16:19], "little")

    def emm_put(self, address, data):
        for i, b in enumerate(data):
            self.m.x1_emm_poke(address + i, b)

    def emm_find(self, data):
        """The EMM address (at 512 bytes) where `data` starts."""
        for at in range(0, 0x80000, 512):
            if self.emm_bytes(at, len(data)) == data:
                return at
        self.fail("not in the EMM")

    def table_crc_right(self, at):
        self.emm_put(at + 184, build.crc16(self.emm_bytes(at + 16, 168)).to_bytes(2, "little"))

    def test_used_again_and_after_a_crash(self):
        # the file kept, its header's table used again: nothing made, removed
        # or searched; the pages as they were; an IPL reset the same
        self.started()
        text = self.lay["PG_TEXT"] + 3
        self.call("K_PAGEFILL", af=0x3300, de=text)
        pt = [self.m.x1_peek(self.ksym["EM_PT"] + i) for i in range(3 * 55)]
        head = self.efile(SWP)[:190]
        self.assertEqual(self.emm_bytes(self.header_at(), 16), head[:16])
        self.assertEqual(head[184:186], build.crc16(head[16:184]).to_bytes(2, "little"))
        self.quit()
        for n in (1, 2):
            with self.subTest(n=n):
                self.start()
                self.m.x1_prof(1)
                self.assertIn("Using E:SLANGIDE.SWP...", self.shown_at_ready())
                self.to_key_wait()
                self.assertEqual([self.m.x1_bdos_count(f) for f in (0x13, 0x16, 0x26)], [0, 0, 1])
                self.assertEqual(self.m.x1_prof_at(self.ksym["SW_FIND"]), 0)
                self.assertEqual([self.m.x1_peek(self.ksym["EM_PT"] + i) for i in range(3 * 55)], pt)
                self.assertEqual(set(self.emm_bytes(self.page_at(text), 0x2000)), {0x33})
                swp = self.efile(SWP)
                self.assertEqual(swp[:186], head[:186])                     # (the same nonce)
                self.assertEqual(int.from_bytes(swp[186:190], "big"), n)    # (the count through LSX)
                self.assertEqual(self.m.x1_peek(self.ksym["SW_DONE"]), 0xC9)           # (RET: kept)
                self.assertEqual([self.m.x1_peek(self.ksym["F_SWAPNAME"] + i) for i in range(3)],
                                 [0x3E, 1, 0])                                      # (always refused)
                self.assertEqual(self.m.x1_peek(self.ksym["SW_OWN"]), 0)     # HI_SWP 0: records
        self.quit()
        self.assertEqual(len(self.efile(SWP)), NEED)

    def page_at(self, page):
        pt = self.ksym["EM_PT"] + 3 * page
        return self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16

    def test_not_used_again(self):
        # the table's CRC wrong; the header the table names is not this
        # file's (a copy elsewhere): made again, the other file
        # with the header's copy untouched
        self.started()
        self.quit()
        self.emm_put(self.header_at() + 30, b"\x77")
        self.start()
        self.assertNotIn("Using", self.shown_at_ready())
        self.to_key_wait()
        self.assertEqual(self.m.x1_bdos_count(0x13), 1)
        self.assertEqual(len(self.efile(SWP)), NEED)
        self.quit()
        copy = self.efile(SWP)[:16] + b"COPY" * 252
        self.m.x1_efile_put(b"COPY.DAT", copy, len(copy))
        at = self.header_at()
        elsewhere = self.emm_find(copy[:24])
        self.emm_put(at + 16, elsewhere.to_bytes(3, "little"))
        self.table_crc_right(at)
        self.start()
        self.assertNotIn("Using", self.shown_at_ready())
        self.to_key_wait()
        self.assertEqual(self.efile("COPY.DAT"), copy)
        self.assertEqual(self.m.x1_bdos_count(0x13), 1)

    def test_an_older_count_where_the_table_says(self):
        # the table names a header whose count is not the one
        # read through LSX (an older copy restored elsewhere): made again, the
        # other place untouched
        self.started()
        self.quit()
        self.m.x1_efile_put(b"COPY.DAT", b"C" * 1024, 1024)
        elsewhere = self.emm_find(b"C" * 16)
        at = self.header_at()
        self.emm_put(at + 16, elsewhere.to_bytes(3, "little"))
        self.table_crc_right(at)
        head = bytearray(self.emm_bytes(at, 190))
        head[189] += 1                                   # (the count there one more)
        self.emm_put(elsewhere, head)
        copy = self.efile("COPY.DAT")
        self.start()
        self.assertNotIn("Using", self.shown_at_ready())
        self.to_key_wait()
        self.assertEqual(self.efile("COPY.DAT"), copy)
        self.assertEqual(self.m.x1_bdos_count(0x13), 1)

    def test_the_old_header_the_same_where_the_table_says(self):
        # all 190 bytes the same at the place the table names
        # (the file moved, its old header left whole): the count written
        # through LSX does not show there, so not used; that place untouched
        self.started()
        self.quit()
        self.m.x1_efile_put(b"COPY.DAT", b"D" * 1024, 1024)
        elsewhere = self.emm_find(b"D" * 16)
        at = self.header_at()
        self.emm_put(at + 16, elsewhere.to_bytes(3, "little"))
        self.table_crc_right(at)
        self.emm_put(elsewhere, self.emm_bytes(at, 190))
        copy = self.efile("COPY.DAT")
        self.start()
        self.assertNotIn("Using", self.shown_at_ready())
        self.assertEqual(self.m.x1_bdos_count(0x26), 1 + (PAGES * 16 + 1 + 15) // 16)   # (the count, then made)
        self.to_key_wait()
        self.assertEqual(self.efile("COPY.DAT"), copy)
        self.assertEqual(self.m.x1_bdos_count(0x13), 1)

    def test_a_file_short_of_its_size(self):
        # the exact size, not in sectors
        self.started()
        self.quit()
        swp = self.efile(SWP)
        self.m.x1_efile_put(b"SLANGIDE.SWP", swp[:-1], len(swp) - 1)
        self.start()
        self.assertNotIn("Using", self.shown_at_ready())
        self.to_key_wait()
        self.assertEqual(len(self.efile(SWP)), NEED)

    def test_the_count_not_written_or_not_closed(self):
        # the count's 26H, or the close after it, fails: left as
        # it is (not removed), used the next time
        for function, a in ((0x26, 0xFF), (0x26, 0), (0x10, 0xFF)):     # (A = 0: HL 0, a short write)
            with self.subTest(function=hex(function), a=a):
                self.emm(EMM_512K, edisk=True)
                self.started()
                self.quit()
                before = self.efile(SWP)
                self.start()
                self.m.x1_bdos_fail_a(a)
                self.m.x1_bdos_fail(function, 1, 1)
                self.run_to_lsx()
                self.assertIn("SLANGIDE: E:SLANGIDE.SWP could not be read; it was left as it was.",
                              self.console())
                self.assertEqual(self.m.x1_bdos_count(0x13), 0)
                self.assertEqual(self.efile(SWP)[512:], before[512:])
                self.m.x1_bdos_fail_a(0xFF)
                self.start()
                self.assertIn("Using E:SLANGIDE.SWP...", self.shown_at_ready())

    def test_the_count_flushed_before_the_look(self):
        # the count's 26H, then a 5FH (LSX's buffer written
        # out), then the look at the EMM (SW_REUSE_LOOK)
        self.started()
        self.quit()
        self.start()
        self.m.x1_break_at(self.ksym["SW_REUSE"])
        self.assertEqual(self.m.x1_run(50_000_000), 3)
        counts = [self.m.x1_bdos_count(f) for f in (0x26, 0x5F)]
        for label, done in (("SW_REUSE_FLUSH", [1, 0]), ("SW_REUSE_LOOK", [1, 1])):   # (the 26H first)
            self.m.x1_break_at(self.ksym[label])
            self.assertEqual(self.m.x1_run(50_000_000), 3)
            self.assertEqual([self.m.x1_bdos_count(f) - c for f, c in zip((0x26, 0x5F), counts)], done, label)
        self.m.x1_break_at(65536)

    def test_the_reuse_flush_fails(self):
        # the 5FH between the count's 26H and the look at the
        # EMM fails: left as it is (not removed), used the next time
        self.started()
        self.quit()
        before = self.efile(SWP)
        self.start()
        self.m.x1_break_at(self.ksym["SW_REUSE"])
        self.assertEqual(self.m.x1_run(50_000_000), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_fail(0x5F, 1, 1)
        self.run_to_lsx()
        self.assertIn("SLANGIDE: E:SLANGIDE.SWP could not be read; it was left as it was.", self.console())
        self.assertEqual(self.m.x1_bdos_count(0x13), 0)
        self.assertEqual(self.efile(SWP)[512:], before[512:])
        self.start()
        self.assertIn("Using E:SLANGIDE.SWP...", self.shown_at_ready())

    def test_the_second_read_fails(self):
        # the header's table not read: left as it is, used next time
        self.started()
        self.quit()
        before = self.efile(SWP)
        self.start()
        self.m.x1_bdos_fail(0x27, 2, 1)
        self.run_to_lsx()
        self.assertIn("SLANGIDE: E:SLANGIDE.SWP could not be read; it was left as it was.", self.console())
        self.assertEqual(self.efile(SWP), before)
        self.assertEqual(self.m.x1_bdos_count(0x13), 0)
        self.start()
        self.assertIn("Using E:SLANGIDE.SWP...", self.shown_at_ready())
        self.to_key_wait()

    def test_a_start_that_fails_after_it_keeps_it(self):
        # ready before D_LOAD: a start that stops later (no SLANGIDE.DAT)
        # leaves the file with its text; the next start uses it again
        self.started()
        self.call("K_PAGEFILL", af=0x4400, de=self.lay["PG_TEXT"] + 3)
        self.quit()
        before = self.efile(SWP)
        dat = self.home / "SLANGIDE.DAT"
        kept = dat.read_bytes()
        dat.unlink()
        self.start()
        self.run_to_lsx()
        self.assertIn("SLANGIDE.DAT", self.console())
        self.assertEqual(self.m.x1_bdos_count(0x13), 0)
        self.assertEqual(self.efile(SWP)[512:], before[512:])
        dat.write_bytes(kept)
        self.start()
        self.assertIn("Using E:SLANGIDE.SWP...", self.shown_at_ready())
        self.to_key_wait()
        self.assertEqual(set(self.emm_bytes(self.page_at(self.lay["PG_TEXT"] + 3), 0x2000)), {0x44})

    def test_the_emms_form_keeps_the_heads(self):
        # no E:: SW_DONE and F_SWAPNAME as they are (only the SWP form's start
        # puts RET and LD A,1 / NOP there)
        self.emm(EMM_512K, header=True)
        self.started()
        self.assertEqual(self.m.x1_peek(self.ksym["SW_DONE"]), 0x3A)
        self.assertEqual(self.m.x1_peek(self.ksym["F_SWAPNAME"]), 0x3A)

    def test_an_old_header_in_free_clusters(self):
        # a header left by an earlier file: this start's nonce is
        # greater, and it is not written
        old = b"SLIDSWP1" + bytes((0, 0, 0x50, 0)) + bytes((PAGES, 0, 0, 0)) + bytes(1008)
        self.m.x1_efile_put(b"OLDHEAD.BIN", old, len(old))
        self.started()
        self.assertGreater(int.from_bytes(self.efile(SWP)[8:12], "big"), 0x5000)
        self.assertEqual(self.efile("OLDHEAD.BIN"), old)

    def test_e_from_another_place(self):
        # EMM n: E: starts 64K further
        self.emm(EMM_512K, edisk=True, ebase=0x10200)
        self.m.x1_efile_put(b"KEEP.TXT", self.keep, len(self.keep))
        self.started()
        self.call("K_PAGEFILL", af=0x3300, de=self.lay["PG_TEXT"] + 7)
        swp = self.efile(SWP)
        self.assertEqual(set(swp[512 + 11 * 0x2000:512 + 12 * 0x2000]), {0x33})   # (PG_TEXT+7: the 12th)
        self.quit()

    def test_split_page(self):
        # a hole of one cluster inside the file's pages: refused
        for i in range(6):
            self.m.x1_efile_put(f"F{i}.TXT".encode(), b"x" * 1024, 1024)
        self.m.x1_edelete(b"F1.TXT")                    # holes: the file takes them first
        self.m.x1_edelete(b"F4.TXT")
        before = {n: self.efile(n) for n in ("KEEP.TXT", "F0.TXT", "F2.TXT", "F3.TXT", "F5.TXT")}
        free = self.m.x1_efree()
        self.start()
        self.run_to_lsx()
        self.assertIn("not in a row", self.console())
        self.assertIsNone(self.efile(SWP))
        self.assertEqual({n: self.efile(n) for n in before}, before)
        self.assertEqual(self.m.x1_efree(), free)

    def test_no_room(self):
        big = 512 * 1024 - 0x4A00 - 3 * 1024 - NEED + 8 * 1024          # leaves too little
        self.m.x1_efile_put(b"BIG.DAT", b"\xAA" * big, big)
        free = self.m.x1_efree()
        self.start()
        self.run_to_lsx()
        self.assertIn("not enough room on E:", self.console())
        self.assertIsNone(self.efile(SWP))
        self.assertEqual(self.m.x1_efree(), free)

    def test_a_file_that_cannot_be_opened_is_not_touched(self):
        # 0FH fails, but the name is there: nothing deleted or made
        mine = b"someone's" * 50
        self.m.x1_efile_put(SWP.encode(), mine, len(mine))
        self.start()
        self.m.x1_bdos_fail(0x0F, 1, 1)
        self.run_to_lsx()
        self.assertIn("is not the IDE's", self.console())
        self.assertEqual(self.efile(SWP), mine)
        self.assertEqual(self.m.x1_bdos_count(0x13), 0)

    def test_close_flush_and_delete_failures(self):
        # the file is used only when closed and flushed; at the end it
        # stays ours until it is gone, and a left-over file is said
        for function in (0x10, 0x5F):                  # the first of each after 16H
            with self.subTest(function=hex(function)):
                self.emm(EMM_512K, edisk=True)
                self.start()
                self.m.x1_break_at(self.ksym["SW_SETUP_MAKE"])
                self.assertEqual(self.m.x1_run(5_000_000), 3)
                self.m.x1_break_at(65536)
                self.m.x1_bdos_fail(function, 1, 1)
                self.run_to_lsx()
                self.assertIn("not enough room", self.console())
                self.assertIsNone(self.efile(SWP))
        self.emm(EMM_512K, edisk=True)
        self.started()                                  # (made: nothing removed at the end)
        self.quit()
        self.assertEqual(self.m.x1_bdos_count(0x13), 0)
        self.assertIsNotNone(self.efile(SWP))

    def test_its_own_old_file_makes_the_room(self):
        # after an IPL reset the old file is there (not to be used
        # again: its table's CRC) and E: is full: it goes first, and that is
        # room enough (counted in clusters)
        self.started()
        self.emm_put(self.header_at() + 30, b"\x77")
        self.start()                                     # "IPL reset": the old SWP stays
        free = self.m.x1_efree()
        self.m.x1_efile_put(b"FULL.DAT", b"f" * (free * 1024), free * 1024)
        self.assertEqual(self.m.x1_efree(), 0)
        self.to_key_wait()
        self.quit()

    def test_the_live_swap_file_cannot_be_opened(self):
        # K_FOPEN refuses E:SLANGIDE.SWP while it is in use, with E:
        # written (E: as the current drive: the IDE's folder is a folder, and
        # the model's E: has none)
        for cmdline, name in (("", b"E:SLANGIDE.SWP"), ("", b"e:slangide.swp")):
            with self.subTest(name=name, cmdline=cmdline):
                self.start(cmdline=cmdline)
                self.to_key_wait()
                for mode in (0x01, 0x0E, 0x06):
                    self.m.x1_load(0xC100, name + b"\0", len(name) + 1)
                    self.assertEqual(self.call("K_FOPEN", bc=mode << 8, hl=0xC100)[:2], (0xFE, 1))
                self.assertEqual(len(self.efile(SWP)), NEED)
                self.quit()

    def test_open_and_search_both_fail(self):
        # 0FH and 11H both fail on a file that is there:
        # opened once more before 16H, and left as it was
        mine = b"someone's" * 50
        self.m.x1_efile_put(SWP.encode(), mine, len(mine))
        self.start()
        self.m.x1_bdos_fail(0x0F, 1, 1)
        self.m.x1_break_at(self.ksym["SW_SETUP_FREE_NAME"])
        self.assertEqual(self.m.x1_run(5_000_000), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_fail(0x11, 1, 1)
        self.run_to_lsx()
        self.assertIn("is not the IDE's", self.console())
        self.assertEqual(self.efile(SWP), mine)
        self.assertEqual(self.m.x1_bdos_count(0x13) + self.m.x1_bdos_count(0x16), 0)

    def test_the_header_read_fails(self):
        # 27H of the header fails and leaves HL = 16 and
        # K_XFER as it was (here: the IDE's mark in it): not taken as the
        # IDE's, someone's file left as it was
        mine = b"someone's" * 50
        self.m.x1_efile_put(SWP.encode(), mine, len(mine))
        self.start()
        self.m.x1_break_at(self.ksym["SW_READHEAD"])
        self.assertEqual(self.m.x1_run(5_000_000), 3)
        self.m.x1_break_at(65536)
        head = b"SLIDSWP1" + bytes([0, 0, 0, 1, PAGES, 0, 0, 0])
        self.m.x1_load(self.lay["K_XFER"], head, len(head))
        self.m.x1_bdos_fail_keep_hl(1)
        self.m.x1_bdos_fail(0x27, 1, 1)
        self.run_to_lsx()
        self.assertIn("is not the IDE's", self.console())
        self.assertEqual(self.efile(SWP), mine)

    def test_a_header_like_the_ides_is_not_enough(self):
        # the EMM's mark, or the swap file's mark with
        # other fields: not the IDE's, left as it was
        for head in (b"SLSWHEAD" + bytes(8), b"SLIDSWP1" + bytes([0, 0, 0, 1, self.lay["PG_MAX"] + 1, 0, 0, 0]),
                     b"SLIDSWP1" + bytes([0, 0, 0, 1, 0, 0, 0, 0]),
                     b"SLIDSWP1" + bytes([0, 0, 0, 1, PAGES, 0, 1, 0])):
            with self.subTest(head=head):
                mine = head + bytes(NEED - len(head))
                self.m.x1_efile_put(SWP.encode(), mine, len(mine))
                self.start()
                self.run_to_lsx()
                self.assertIn("is not the IDE's", self.console())
                self.assertEqual(self.efile(SWP), mine)

    def test_an_earlier_versions_file(self):
        # an earlier IDE's SLANGIDE.SWP (12 pages) left by a
        # reset: the IDE's (it goes, a new one is made); E:'s other files stay
        old = b"SLIDSWP1" + bytes([0, 0, 0, 5, 12, 0, 0, 0])
        old += bytes(512 + 12 * 0x2000 - len(old))
        self.m.x1_efile_put(SWP.encode(), old, len(old))
        self.started()
        self.assertEqual(len(self.efile(SWP)), NEED)
        self.assertEqual(self.efile("KEEP.TXT"), self.keep)
        self.quit()

    def test_a_file_of_that_name_that_is_not_ours(self):
        mine = b"my own SLANGIDE.SWP" * 10
        self.m.x1_efile_put(SWP.encode(), mine, len(mine))
        self.start()
        self.run_to_lsx()
        self.assertIn("is not the IDE's", self.console())
        self.assertEqual(self.efile(SWP), mine)


# LSX-Dodgers 1.64's folder calls (the model's: docs/x1.md): the same tests
class Swp164(Swp):
    lsx_version = 0x0164


if __name__ == "__main__":
    unittest.main()
