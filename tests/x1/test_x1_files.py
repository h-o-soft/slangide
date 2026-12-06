"""x1 host: the home folder and the files through LSX's BDOS."""
import shutil
import unittest

from x1.harness_x1 import X1Machine, setup

FA_READ, FA_CREATE_TRUNC, FA_CREATE_NEW_W = 0x01, 0x0E, 0x06
NAME = 0xC100        # a name for K_FOPEN, put in free memory


def setUpModule():
    setup()


class Home(X1Machine):

    def test_default_folder(self):
        self.to_key_wait()
        self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")

    def test_folder_given(self):
        (self.disk / "B" / "WORK" / "SUB").mkdir(parents=True)
        shutil.copy(self.home / "SLANGIDE.DAT", self.disk / "B" / "WORK" / "SUB")
        for cmdline in ("  B:\\WORK\\SUB", "b:/work/sub/"):
            with self.subTest(cmdline=cmdline):
                self.start(cmdline=cmdline)
                self.to_key_wait()
                self.assertEqual(self.m.x1_cwd(1), b"WORK/SUB")
                self.key(ord("Q"))
                self.run_to_lsx()
                self.assertEqual(self.m.x1_bdos_count(0x0E), 2)     # B:, then A: again at the end

    def test_folder_not_there(self):
        (self.disk / "A" / "AFILE").write_bytes(b"x")
        for cmdline in ("\\NOSUCH", "AFILE", "\\SLANGIDE\\NOSUCH", "Z:\\X", "\\" + "A" * 70):
            with self.subTest(cmdline=cmdline):
                self.start(cmdline=cmdline)
                self.run_to_lsx()
                self.assertIn("folder is not there", self.console())
                self.assertEqual(self.m.x1_wboot_iff(), 1)

    def test_a_drive_lsx_does_not_have(self):
        # F: is not there; LSX keeps A:, where there is an IDE: refused
        self.start(cmdline="F:\\SLANGIDE")
        self.run_to_lsx()
        self.assertIn("folder is not there", self.console())

    def test_a_drive_inside_the_path(self):
        # a drive only at the start of the path
        (self.disk / "B" / "WORK").mkdir()
        shutil.copy(self.home / "SLANGIDE.DAT", self.disk / "B" / "WORK")
        for cmdline in ("\\B:WORK", "SLANGIDE\\B:WORK", "A:\\B:WORK"):
            with self.subTest(cmdline=cmdline):
                self.start(cmdline=cmdline)
                self.run_to_lsx()
                self.assertIn("folder is not there", self.console())

    def test_started_from_inside_a_folder(self):
        # CSCP: LSX was left in a folder (the run before ended
        # there). Right after a COM starts LSX's 5AH to the root does not move,
        # so the kernel climbs with ".." until 11H finds no "." entry
        (self.disk / "A" / "SLANGIDE" / "DEEP" / "ER").mkdir(parents=True)
        for left in (b"SLANGIDE", b"SLANGIDE/DEEP/ER"):
            for cmdline in ("", "\\SLANGIDE", "A:\\SLANGIDE", "SLANGIDE"):   # (always from the root)
                with self.subTest(left=left, cmdline=cmdline):
                    self.start(cmdline=cmdline)
                    self.m.x1_set_cwd(0, left)
                    self.to_key_wait()
                    self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")
                    self.key(ord("Q"))
                    self.run_to_lsx()

    def test_a_failed_5ah_is_not_the_folder(self):
        # 5AH fails (A = 0FFH), or says 0 and does not move
        # (LSX's answer for a folder it did not take): the folder it started in
        # has a good DAT too, but it is not the IDE's folder
        shutil.copy(self.home / "SLANGIDE.DAT", self.disk / "A")
        for answer in (0xFF, 0x00):
            with self.subTest(answer=answer):
                self.start()
                self.m.x1_bdos_fail_a(answer)
                self.m.x1_bdos_fail(0x5A, 1, 1)
                self.run_to_lsx()
                self.assertIn("folder is not there", self.console())

    def test_a_5ah_that_did_not_move_on_the_second_step(self):
        # \\SLANGIDE\\SUB, the second 5AH says 0 and does
        # not move: the IDE would be in SLANGIDE (which has "." and a good
        # DAT); the start cluster of "." is not SUB's
        (self.home / "SUB").mkdir()
        shutil.copy(self.home / "SLANGIDE.DAT", self.home / "SUB")
        self.start(cmdline="\\SLANGIDE\\SUB")
        self.m.x1_bdos_fail_a(0)
        self.m.x1_bdos_fail(0x5A, 5, 1)       # 5AH: \\SLANGIDE\\SUB, .., .., SLANGIDE, SUB
        self.m.x1_break_at(self.ksym["K_HOME_DONE"])
        self.assertEqual(self.m.x1_run(20_000_000), 1)              # never the end of K_HOME
        self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_bdos_count(0x5A), 5)             # (it got to SUB's)
        self.assertIn("folder is not there", self.console())
        self.start(cmdline="\\SLANGIDE\\SUB")                       # (and without the failure)
        self.to_key_wait()
        self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE/SUB")

    def test_a_step_up_that_did_not_move(self):
        # ".." says 0 and does not move: "." is not the
        # parent's cluster
        (self.home / "DEEP").mkdir()
        self.start()
        self.m.x1_set_cwd(0, b"SLANGIDE/DEEP")
        self.m.x1_bdos_fail_a(0)
        self.m.x1_bdos_fail(0x5A, 1, 1)
        self.run_to_lsx()
        self.assertIn("folder is not there", self.console())

    def test_a_failed_search_for_dot_is_not_the_root(self):
        # LSX answers a read error like "not
        # there"; the folder it was left in has a SLANGIDE of its own, with a
        # good DAT. The root only when LSX read the folder (_DBDRV): a failed
        # search, once or twice and then reads again, stops the start. (Stage
        # KS_HOMEHERE's two 11H first, "." and SLANGIDE.DAT in DEEP: not
        # there, the command line left empty; K_HOME's from the third. Its own
        # "." failing: as before, \SLANGIDE, never DEEP's SLANGIDE.)
        (self.disk / "A" / "SLANGIDE" / "DEEP" / "SLANGIDE").mkdir(parents=True)
        shutil.copy(self.home / "SLANGIDE.DAT", self.disk / "A" / "SLANGIDE" / "DEEP" / "SLANGIDE")
        for times in (1, 2):
            with self.subTest(times=times):
                self.start()
                self.m.x1_set_cwd(0, b"SLANGIDE/DEEP")
                self.m.x1_bdos_fail(0x11, 3, times)
                self.run_to_lsx()
                self.assertIn("folder is not there", self.console())
                self.assertNotEqual(self.m.x1_cwd(0), b"SLANGIDE/DEEP/SLANGIDE")
        with self.subTest(failed="KS_HOMEHERE's"):
            self.start()
            self.m.x1_set_cwd(0, b"SLANGIDE/DEEP")
            self.m.x1_bdos_fail(0x11, 1, 1)
            self.to_key_wait()
            self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")

    def test_lookups_that_search_the_root(self):
        # LSX searches the root when it cannot read the
        # current folder's first sector (and that read works: _DBDRV is the
        # drive). Folders of the same name with a good DAT where a wrong turn
        # would end: it starts in \\SLANGIDE, or not at all
        (self.home / "DEEP" / "SLANGIDE").mkdir(parents=True)
        (self.home / "SLANGIDE").mkdir()
        for wrong in (self.home / "DEEP" / "SLANGIDE", self.home / "SLANGIDE"):
            shutil.copy(self.home / "SLANGIDE.DAT", wrong)
        for nth in range(1, 11):                            # (KS_HOMEHERE's two
            for times in (1, 2, 3):                          #  first)
                with self.subTest(nth=nth, times=times):
                    self.start()
                    self.m.x1_set_cwd(0, b"SLANGIDE/DEEP")
                    self.m.x1_bdos_root_fallback(0x11, nth, times)
                    self.m.x1_break_at(self.ksym["K_GETKEY_IDLE"])
                    result = self.m.x1_run(20_000_000)
                    self.m.x1_break_at(65536)
                    if result == 3:
                        self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")
                    else:
                        self.assertEqual(result, 1)
                        # (the DAT's open finds the folder from the root too)
                        self.assertRegex(self.console(), "folder is not there|"
                                         "SLANGIDE.DAT is not in the IDE's folder")

    def test_the_folder_is_not_there_but_one_of_that_name_is(self):
        # no \\SLANGIDE; LSX was left in \\WORK\\SLANGIDE
        # (a good DAT there). The absolute 5AH does not move; one search for
        # "." searches the root instead, wherever it comes in the climb: never
        # started anywhere else. Started there, the folder LSX is
        # in holding the IDE, is the IDE's folder (it was "not there": the
        # default \\SLANGIDE); a search that went to the root: stopped, or
        # still started in WORK/SLANGIDE (that search not one it relied on)
        shutil.rmtree(self.home)
        (self.disk / "A" / "WORK" / "SLANGIDE").mkdir(parents=True)
        (self.disk / "A" / "WORK" / "SLANGIDE" / "SLANGIDE.DAT").write_bytes(setup()["dat"])
        self.start()
        self.m.x1_set_cwd(0, b"WORK/SLANGIDE")
        self.to_key_wait()
        self.assertEqual(self.m.x1_cwd(0), b"WORK/SLANGIDE")
        for nth in range(1, 14):
            with self.subTest(nth=nth):
                self.start()
                self.m.x1_set_cwd(0, b"WORK/SLANGIDE")
                self.m.x1_bdos_root_fallback(0x11, nth, 1)
                self.m.x1_break_at(self.ksym["K_GETKEY_IDLE"])
                result = self.m.x1_run(20_000_000)
                self.m.x1_break_at(65536)
                if result == 3:
                    self.assertEqual(self.m.x1_cwd(0), b"WORK/SLANGIDE")
                else:
                    self.assertEqual(result, 1)
                    self.assertIn("folder is not there", self.console())

    def test_started_in_the_folder_holding_the_ide(self):
        # no folder on the command line, LSX in a folder holding
        # SLANGIDE.DAT: that folder (before: always \\SLANGIDE, whose DAT may be
        # another version's: here a broken one, never read). Deeper, and a
        # folder name with an extension, the same
        (self.home / "SLANGIDE.DAT").write_bytes(b"not a DAT")
        for parts in ("SLNODMA", "WORK/IDE.V2", "A/B/C"):
            with self.subTest(parts=parts):
                folder = self.disk / "A" / parts
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "SLANGIDE.DAT").write_bytes(setup()["dat"])
                self.start()
                self.m.x1_set_cwd(0, parts.encode())
                self.to_key_wait()
                self.assertEqual(self.m.x1_cwd(0), parts.encode())
                self.key(ord("Q"))
                self.run_to_lsx()

    def test_started_in_a_folder_without_the_ide(self):
        # LSX in a folder with no SLANGIDE.DAT, or at the root: as
        # before, \\SLANGIDE
        (self.disk / "A" / "OTHER").mkdir()
        for parts in (b"OTHER", b""):
            with self.subTest(parts=parts):
                self.start()
                self.m.x1_set_cwd(0, parts)
                self.to_key_wait()
                self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")

    def test_a_dat_found_at_the_root_instead(self):
        # LSX in a folder without SLANGIDE.DAT; its search for
        # one there goes to the root (it could not read the folder), where
        # there is one: not taken as the folder's (FCB+0EH: the root's). As
        # before, \\SLANGIDE
        shutil.copy(self.home / "SLANGIDE.DAT", self.disk / "A")
        (self.disk / "A" / "OTHER").mkdir()
        self.start()
        self.m.x1_set_cwd(0, b"OTHER")
        self.m.x1_bdos_root_fallback(0x11, 2, 1)             # (KS_HOMEHERE's: ".", SLANGIDE.DAT)
        self.to_key_wait()
        self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")

    def test_a_damaged_folder_name(self):
        # the folder LSX is in has a name with a space inside
        # (a damaged entry, "IDE OLD"); a folder "IDE" beside it, with a DAT:
        # not taken for it (the name is not a path's part): not started
        for name in ("IDE OLD", "IDE"):
            folder = self.disk / "A" / name
            folder.mkdir()
            (folder / "SLANGIDE.DAT").write_bytes(setup()["dat"])
        self.start()
        self.m.x1_set_cwd(0, b"IDE OLD")
        self.run_to_lsx()
        self.assertIn("folder is not there", self.console())
        self.assertEqual(self.m.x1_cwd(0), b"IDE OLD")

    def test_the_folder_found_is_the_one_started_in(self):
        # after K_HOME, the folder it went to must be the one
        # LSX was in when KS_HOMEHERE made the path (a damaged folder with two
        # entries of one name could take it to the other: the model's disk
        # cannot hold such a folder, so K_HOME's answer is made another just
        # before the check). Not started; untouched, started there
        folder = self.disk / "A" / "SLNODMA"
        folder.mkdir()
        (folder / "SLANGIDE.DAT").write_bytes(setup()["dat"])
        homecl = self.ksym["K_HOMECL"]
        for other in (False, True):
            with self.subTest(other=other):
                self.start()
                self.m.x1_set_cwd(0, b"SLNODMA")
                self.m.x1_break_at(self.ksym["KS_HOMESAME"])
                self.assertEqual(self.m.x1_run(20_000_000), 3)
                self.m.x1_break_at(65536)
                if other:
                    self.m.x1_poke(homecl, (self.m.x1_peek(homecl) + 1) & 255)
                    self.run_to_lsx()
                    self.assertIn("folder is not there", self.console())
                    self.assertEqual(self.m.x1_cwd(0), b"SLNODMA")   #
                else:
                    self.to_key_wait()
                    self.assertEqual(self.m.x1_cwd(0), b"SLNODMA")

    def test_k_home_failing_on_a_path_made_here(self):
        # the path made from LSX's folder (\\WORK\\IDE), K_HOME's
        # last 5AH (IDE, after the climb and WORK) fails: not started, and
        # LSX back in the folder it was started in (one 5AH to the path)
        folder = self.disk / "A" / "WORK" / "IDE"
        folder.mkdir(parents=True)
        (folder / "SLANGIDE.DAT").write_bytes(setup()["dat"])
        self.start()
        self.m.x1_set_cwd(0, b"WORK/IDE")
        self.m.x1_bdos_fail_a(0xFF)
        self.m.x1_bdos_fail(0x5A, 5, 1)                      # (\\WORK\\IDE, .., .., WORK, IDE)
        self.run_to_lsx()
        self.assertIn("folder is not there", self.console())
        self.assertEqual(self.m.x1_cwd(0), b"WORK/IDE")

    def test_a_folder_name_with_a_high_byte(self):
        # a name with a byte from 80H (a kana in an 8.3 name):
        # started in it as when it is typed
        import os
        os.mkdir(bytes(self.disk / "A") + b"/\xb1IDE")
        Path_ = type(self.disk)
        (Path_(os.fsdecode(bytes(self.disk / "A") + b"/\xb1IDE")) / "SLANGIDE.DAT").write_bytes(setup()["dat"])
        for typed in (False, True):
            with self.subTest(typed=typed):
                self.start()
                if typed:
                    self.m.x1_cmdline(b"\\\xb1IDE")
                else:
                    self.m.x1_set_cwd(0, b"\xb1IDE")
                self.to_key_wait()
                self.assertEqual(self.m.x1_cwd(0), b"\xb1IDE")

    def test_the_folders_path_not_found(self):
        # the path of the folder LSX is in not
        # found (a search that could not read, ".." or the parent's entries;
        # a path longer than 48): not started, LSX's folder not moved (no 5AH)
        deep = "/".join(["ABCDEFGH"] * 6)                    # (54 characters as "\\A\\B")
        for parts, call, nth in (("SLNODMA", 0x11, 3), ("SLNODMA", 0x11, 4), ("WORK/IDE", 0x11, 5),
                                 ("WORK/IDE", 0x12, 1), (deep, None, 0)):
            with self.subTest(parts=parts, call=call, nth=nth):
                folder = self.disk / "A" / parts
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "SLANGIDE.DAT").write_bytes(setup()["dat"])
                (folder / "ZZZ").mkdir(exist_ok=True)                # (12H has one to read)
                self.start()
                self.m.x1_set_cwd(0, parts.encode())
                if call:
                    self.m.x1_bdos_fail(call, nth, 1)
                self.run_to_lsx()
                self.assertIn("folder is not there", self.console())
                self.assertEqual(self.m.x1_cwd(0), parts.encode())
                self.assertEqual(self.m.x1_bdos_count(0x5A), 0)

    def test_the_root_is_not_the_ides_folder(self):
        shutil.copy(self.home / "SLANGIDE.DAT", self.disk / "A")
        for cmdline in ("\\", "A:\\", "A:", "/"):
            with self.subTest(cmdline=cmdline):
                self.start(cmdline=cmdline)
                self.run_to_lsx()
                self.assertIn("folder is not there", self.console())

    def test_an_lsx_that_keeps_dbdrv_elsewhere(self):
        # LSX's _DBDRV is not at EEA5H (another LSX):
        # no lookup can say "not there", so the root is never taken
        self.start()
        self.m.x1_lsx_dbdrv(0)
        self.run_to_lsx()
        self.assertIn("folder is not there", self.console())

    def test_fcb_0eh_is_the_folder(self):
        # the model as LSX (CSCP; LSX's LDFCB.TXT +14):
        # FCB+0EH-0FH = N works in the folder of cluster N-1 (1: the root), 0
        # in the current one; a found entry leaves its folder's N there. In
        # \\SLANGIDE with N = 1, a file only in the root is found, the IDE's
        # DAT is not
        (self.disk / "A" / "ONLYROOT.COM").write_bytes(b"x")
        self.start()
        self.m.x1_set_cwd(0, b"SLANGIDE")
        def search(name, n):                                             # LSX's 11H itself
            fcb = bytes([0]) + name + bytes([0, 0xFF, n & 255, n >> 8]) + bytes(21)
            self.m.x1_load(0xC100, fcb, len(fcb))
            self.call("K_BDOSCALL", bc=0x001A, de=0xC200)
            self.assertEqual(self.m.x1_call(0x0005, 0, 0x0011, 0xC100, 0, 0x3F80, 0xC000, 100000), 3)
            return self.m.x1_called_reg(2) >> 8, self.m.x1_peek(0xC100 + 14) | self.m.x1_peek(0xC100 + 15) << 8
        a, n = search(b"ONLYROOTCOM", 1)
        self.assertEqual((a, n), (0, 1))
        self.assertEqual(search(b"SLANGIDEDAT", 1)[0], 0xFF)
        a, n = search(b"SLANGIDEDAT", 0)
        self.assertEqual(a, 0)
        self.assertNotEqual(n, 1)                                        # \\SLANGIDE's cluster + 1
        self.assertEqual(search(b"SLANGIDEDAT", n)[0], 0)                 # that N: the same folder
        self.assertEqual(search(b"ONLYROOTCOM", 0)[0], 0xFF)

    def test_root_5ah_right_after_start_does_not_move(self):
        # the model is like LSX: "\\" is refused until a named folder is found
        self.start()
        self.m.x1_set_cwd(0, b"SLANGIDE")
        self.m.x1_load(0xC100, b"\\\0", 2)
        self.assertEqual(self.call("K_BDOSCALL", bc=0x5A, de=0xC100)[0], 0xFF)
        self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")

    def test_no_default_folder(self):
        shutil.rmtree(self.home)
        self.run_to_lsx()
        self.assertIn("folder is not there", self.console())


class SearchMask(X1Machine):
    def test_11h_shows_what_fcb_0dh_allows(self):
        # CSCP on LSX-Dodgers 1.62c: 11H skips an entry whose
        # attributes are not within FCB+0DH OR E1H; a folder (10H) needs 10H
        (self.home / "SUB").mkdir()
        self.to_key_wait()
        fcb = 0xC100
        for mask, found in ((0x00, False), (0x10, True), (0xFF, True), (0x02, False)):
            with self.subTest(mask=mask):
                data = bytes([1]) + b"SUB        " + bytes([0, mask]) + bytes(23)
                self.m.x1_load(fcb, data, len(data))
                self.call("K_BDOSCALL", bc=0x001A, de=0xC200)
                self.call("K_BDOSCALL", bc=0x0011, de=fcb)
                # (the home folder is A:\SLANGIDE: look from the root)
                a = self.m.x1_called_reg(2) >> 8
                if found:
                    self.assertEqual(a, 0)
                    self.assertEqual(bytes(self.m.x1_peek(0xC200 + i) for i in range(13)),
                                     b"\x01SUB        \x10")
                else:
                    self.assertEqual(a, 0xFF)


class FileCalls(X1Machine):
    """The file calls' helpers (no tests of its own)."""

    def setUp(self):
        super().setUp()
        self.to_key_wait()
        self.page = self.lay["PG_DATA"]

    def name(self, text):
        data = text.encode() + b"\0"
        self.m.x1_load(NAME, data, len(data))

    def fopen(self, text, mode):
        self.name(text)
        a, cf, *_ = self.call("K_FOPEN", bc=mode << 8, hl=NAME)
        return a, cf


class Files(FileCalls):

    def test_write_then_read(self):
        data = bytes((i * 13) & 255 for i in range(0x2000))
        self.m.x1_load(0xC200, data, 0x1000)
        self.call("K_SWRITE", af=self.page << 8, hl=0, de=0xC200, bc=0x1000)
        self.m.x1_load(0xC200, data[0x1000:], 0x1000)
        self.call("K_SWRITE", af=self.page << 8, hl=0x1000, de=0xC200, bc=0x1000)
        handle, cf = self.fopen("out.bin", FA_CREATE_TRUNC)
        self.assertEqual(cf, 0)
        a, cf, bc, *_ = self.call("K_FWRITE", af=handle << 8, de=self.page, hl=0, bc=0x2000)
        self.assertEqual((cf, bc), (0, 0x2000))
        self.assertEqual(self.call("K_FCLOSE", af=handle << 8)[1], 0)
        self.assertEqual((self.home / "OUT.BIN").read_bytes(), data)
        # back into another page, from 1234H on, across 256-byte and page ends
        text = self.lay["PG_TEXT"]
        handle, cf = self.fopen("OUT.BIN", FA_READ)
        self.call("K_FSEEK", af=handle << 8, bc=0, de=0x1234)
        a, cf, bc, *_ = self.call("K_FREAD", af=handle << 8, de=text, hl=0x0100, bc=0x1F00)
        self.assertEqual((cf, bc), (0, 0x2000 - 0x1234))                # the file's end
        got = bytes(self.call("K_SPEEK", af=text << 8, hl=0x0100 + i)[0] for i in range(0, bc, 97))
        self.assertEqual(got, data[0x1234::97][:len(got)])
        self.call("K_FCLOSE", af=handle << 8)

    def test_open_refused(self):
        (self.home / "THERE.TXT").write_bytes(b"x")
        self.assertEqual(self.fopen("NOSUCH.TXT", FA_READ), (0xFF, 1))
        self.assertEqual(self.fopen("THERE.TXT", FA_CREATE_NEW_W), (0x12, 1))
        for bad in ("", ".TXT", "*.TXT", "TOOLONGNAME.TXT", "A.TEXT", "A.B.C", "A B"):
            with self.subTest(name=bad):
                self.assertEqual(self.fopen(bad, FA_READ), (0xFE, 1))
        for path in ("A\\B.TXT", "A/B"):                    # (a folder that is not there)
            with self.subTest(path=path):
                self.assertEqual(self.fopen(path, FA_READ), (0xFF, 1))
        self.assertEqual((self.home / "THERE.TXT").read_bytes(), b"x")

    def test_modes(self):
        # a mode the kernel does not have changes nothing; a file open
        # to read is not written
        (self.home / "KEEP.TXT").write_bytes(b"keep me")
        self.assertEqual(self.fopen("KEEP.TXT", 0x02), (0xFB, 1))
        self.assertEqual(self.m.x1_bdos_count(0x13) + self.m.x1_bdos_count(0x16), 0)
        handle, _ = self.fopen("KEEP.TXT", FA_READ)
        self.assertEqual(self.call("K_FWRITE", af=handle << 8, de=self.page, bc=4)[:2], (0xFB, 1))
        self.call("K_FCLOSE", af=handle << 8)
        self.assertEqual((self.home / "KEEP.TXT").read_bytes(), b"keep me")

    def test_bdos_failures(self):
        # a failed read or write is not the file's end; a failed close
        # keeps the handle (to try again)
        (self.home / "IN.BIN").write_bytes(bytes(1000))
        handle, _ = self.fopen("IN.BIN", FA_READ)
        self.m.x1_bdos_fail(0x27, 2, 1)                       # the second block fails
        a, cf, bc, *_ = self.call("K_FREAD", af=handle << 8, de=self.page, bc=1000)
        self.assertEqual((a, cf, bc), (0xFF, 1, 256))
        self.call("K_FCLOSE", af=handle << 8)
        handle, _ = self.fopen("OUT.BIN", FA_CREATE_TRUNC)
        self.m.x1_bdos_fail(0x26, 1, 1)
        self.assertEqual(self.call("K_FWRITE", af=handle << 8, de=self.page, bc=100)[:3], (0xFF, 1, 0))
        self.m.x1_bdos_fail(0x10, 1, 1)
        self.assertEqual(self.call("K_FCLOSE", af=handle << 8)[:2], (0xFF, 1))
        self.assertEqual(self.call("K_FCLOSE", af=handle << 8)[1], 0)   # the same handle, closed now
        self.assertEqual(self.call("K_FCLOSE", af=handle << 8)[:2], (0xFF, 1))

    def test_truncate(self):
        # an existing file made empty by 16H alone; a failed 16H
        # leaves it as it was
        (self.home / "OLD.TXT").write_bytes(b"old contents")
        self.m.x1_bdos_fail(0x16, 1, 1)
        self.assertEqual(self.fopen("OLD.TXT", FA_CREATE_TRUNC), (0xFF, 1))
        self.assertEqual((self.home / "OLD.TXT").read_bytes(), b"old contents")
        self.assertEqual(self.m.x1_bdos_count(0x13), 0)
        handle, cf = self.fopen("OLD.TXT", FA_CREATE_TRUNC)
        self.assertEqual(cf, 0)
        self.call("K_FCLOSE", af=handle << 8)
        self.assertEqual((self.home / "OLD.TXT").read_bytes(), b"")

    def test_lsx_keeps_what_11h_found(self):
        # the model as LSX (slang): 13H of the name 11H just found
        # marks only LSX's copy until 5FH
        (self.home / "GONE.TXT").write_bytes(b"x")
        fcb = bytes([0]) + b"GONE    TXT" + bytes(25)
        self.m.x1_load(0xC100, fcb, len(fcb))
        self.call("K_BDOSCALL", bc=0x001A, de=0xC200)
        self.assertEqual(self.call("K_BDOSCALL", bc=0x0011, de=0xC100)[0], 0)
        self.call("K_BDOSCALL", bc=0x0013, de=0xC100)
        self.assertTrue((self.home / "GONE.TXT").exists())
        self.call("K_BDOSCALL", bc=0xFF5F, de=0xFF00)
        self.call("K_BDOSCALL", bc=0x0013, de=0xC100)
        self.assertFalse((self.home / "GONE.TXT").exists())

    def test_create_new_when_open_fails(self):
        # 0FH fails, but the name is there: refused, not made again
        # (LSX did not read the folder: refused at once)
        (self.home / "THERE.TXT").write_bytes(b"keep")
        self.m.x1_bdos_fail(0x0F, 1, 1)
        self.assertEqual(self.fopen("THERE.TXT", FA_CREATE_NEW_W), (0xFF, 1))
        self.assertEqual((self.home / "THERE.TXT").read_bytes(), b"keep")
        self.assertEqual(self.m.x1_bdos_count(0x16), 0)

    def test_create_new_when_open_and_search_fail(self):
        # LSX answers a read error like
        # "not there", and 16H empties a file that is there: the name must be
        # seen free (LSX read the folder: _DBDRV). Every 0FH and 11H failing,
        # or the 11H only: refused, the file kept, 16H never called
        (self.home / "THERE.TXT").write_bytes(b"keep")
        for fails, names in (((0x0F, 0x11), ("THERE.TXT", "NEW.TXT")), ((0x11,), ("NEW.TXT",))):
            with self.subTest(fails=fails):
                for function in fails:
                    self.m.x1_bdos_fail(function, 1, 9)
                try:
                    for name in names:
                        self.assertEqual(self.fopen(name, FA_CREATE_NEW_W), (0xFF, 1))
                finally:
                    self.m.x1_bdos_fail(0x0F, 1, 0)
                    self.m.x1_bdos_fail(0x11, 1, 0)
                self.assertEqual((self.home / "THERE.TXT").read_bytes(), b"keep")
                self.assertEqual(self.m.x1_bdos_count(0x16), 0)
                self.assertFalse((self.home / "NEW.TXT").exists())
        # the folder found (its 11H fine), 0FH not
        # finding the name, then the name's own 11H failing: refused
        before = self.m.x1_bdos_count(0x11)
        self.fopen("NOPE.TXT", FA_READ)                                  # (the folder's 11H calls)
        folder = self.m.x1_bdos_count(0x11) - before
        self.m.x1_poke(self.ksym["F_RCOK"], 0)                         # (another action: the folder
        before = self.m.x1_bdos_count(0x11)                              #  kept forgotten, as at a key)
        self.m.x1_bdos_fail(0x11, folder + 1, 1)
        self.assertEqual(self.fopen("NEW.TXT", FA_CREATE_NEW_W), (0xFF, 1))
        self.m.x1_bdos_fail(0x11, 1, 0)
        self.assertEqual(self.m.x1_bdos_count(0x11) - before, folder + 1)   # (it was reached)
        self.assertEqual(self.m.x1_bdos_count(0x16), 0)
        self.assertEqual(self.fopen("THERE.TXT", FA_CREATE_NEW_W), (0x12, 1))
        handle, cf = self.fopen("NEW.TXT", FA_CREATE_NEW_W)            # a free name is still made
        self.assertEqual(cf, 0)
        self.call("K_FCLOSE", af=handle << 8)
        self.assertTrue((self.home / "NEW.TXT").exists())

    def test_create_new_only_in_the_ides_folder(self):
        # the folder is checked around the lookups: only
        # the IDE's folder; and lookups that searched the root are refused
        (self.disk / "B" / "NEW.TXT").write_bytes(b"keep")
        self.assertEqual(self.fopen("B:NEW.TXT", FA_CREATE_NEW_W), (0xFB, 1))
        self.assertEqual((self.disk / "B" / "NEW.TXT").read_bytes(), b"keep")
        (self.home / "THERE.TXT").write_bytes(b"keep")
        (self.disk / "A" / "OTHER.TXT").write_bytes(b"root")
        for fallback in ((0x0F, 0x11), (0x11,)):
            with self.subTest(fallback=fallback):
                for function in fallback:
                    self.m.x1_bdos_root_fallback(function, 1, 9)
                try:
                    self.assertEqual(self.fopen("THERE.TXT", FA_CREATE_NEW_W)[1], 1)
                    self.assertEqual(self.fopen("NEW.TXT", FA_CREATE_NEW_W), (0xFF, 1))
                finally:
                    self.m.x1_bdos_root_fallback(0x0F, 1, 0)
                    self.m.x1_bdos_root_fallback(0x11, 1, 0)
                self.assertEqual((self.home / "THERE.TXT").read_bytes(), b"keep")
                self.assertFalse((self.home / "NEW.TXT").exists())
                self.assertEqual(self.m.x1_bdos_count(0x16), 0)
        handle, cf = self.fopen("A:NEW.TXT", FA_CREATE_NEW_W)          # the home drive, named
        self.assertEqual(cf, 0)
        self.call("K_FCLOSE", af=handle << 8)

    def test_create_new_when_only_the_name_lookups_search_the_root(self):
        # the IDE's folder is read for the checks before
        # and after, but the 0FH and the 11H of the name search the root (LSX
        # cannot read the folder's first sector just then): LSX writes 1 (the
        # root) at FCB+0EH, not the IDE's folder: refused, 16H never called
        (self.home / "THERE.TXT").write_bytes(b"keep")
        for fallbacks in (((0x0F, 1),), ((0x0F, 1), (0x11, 2))):   # (11H: ".", the name, "." again)
            with self.subTest(fallbacks=fallbacks):
                for function, nth in fallbacks:
                    self.m.x1_bdos_root_fallback(function, nth, 1)
                try:
                    self.assertEqual(self.fopen("THERE.TXT", FA_CREATE_NEW_W), (0xFF, 1))
                finally:
                    self.m.x1_bdos_root_fallback(0x0F, 1, 0)
                    self.m.x1_bdos_root_fallback(0x11, 1, 0)
                self.assertEqual((self.home / "THERE.TXT").read_bytes(), b"keep")
                self.assertEqual(self.m.x1_bdos_count(0x16), 0)

    def test_a_hard_error_that_leaves_hl(self):
        # 27H fails and leaves HL as asked: nothing of
        # K_XFER goes to the storage, and nothing is counted
        (self.home / "IN.BIN").write_bytes(bytes(range(256)) * 4)
        self.call("K_PAGEFILL", af=0x5A00, de=self.page)
        handle, _ = self.fopen("IN.BIN", FA_READ)
        self.m.x1_bdos_fail_keep_hl(1)
        self.m.x1_bdos_fail(0x27, 1, 1)
        self.assertEqual(self.call("K_FREAD", af=handle << 8, de=self.page, bc=1000)[:3], (0xFF, 1, 0))
        self.assertEqual({self.call("K_SPEEK", af=self.page << 8, hl=i)[0] for i in range(0, 1000, 7)}, {0x5A})
        self.call("K_FCLOSE", af=handle << 8)

    def test_a_short_write_counts_what_went(self):
        # E: fills up within a write: BC = the bytes that are in the file
        self.emm(0x80000, header=True, edisk=True)
        swp = (512 + self.ksym["EM_NPAGES"] * 0x2000 + 1023) // 1024    # (clusters: the IDE's SLANGIDE.SWP)
        free = (self.m.x1_efree() - swp) * 1024
        self.m.x1_efile_put(b"FILL.DAT", b"x" * (free - 1500), free - 1500)
        self.start()
        self.to_key_wait()
        handle, cf = self.fopen("E:OUT.BIN", FA_CREATE_TRUNC)
        self.assertEqual(cf, 0)
        self.call("K_FWRITE", af=handle << 8, de=self.page, bc=1)     # 1 byte first: the disk
        a, cf, bc, *_ = self.call("K_FWRITE", af=handle << 8, de=self.page, hl=1, bc=0x1000)  # fills mid-chunk
        self.assertEqual((a, cf), (0xFF, 1))
        self.call("K_FCLOSE", af=handle << 8)
        self.assertEqual(len(self.efile("OUT.BIN")), 1 + bc)
        self.assertNotEqual(bc % 256, 0)                                # a part of a chunk counted

    def test_a_refused_read_does_not_move(self):
        # a page that is not in the storage: nothing read, nothing moved
        (self.home / "IN.BIN").write_bytes(bytes(range(256)))
        handle, _ = self.fopen("IN.BIN", FA_READ)
        reads = self.m.x1_bdos_count(0x27)
        a, cf, bc, *_ = self.call("K_FREAD", af=handle << 8, de=self.lay["PG_USCREEN"], bc=16)
        self.assertEqual((a, cf, bc), (0xFF, 1, 0))
        self.assertEqual(self.m.x1_bdos_count(0x27), reads)
        a, cf, bc, *_ = self.call("K_FREAD", af=handle << 8, de=self.page, bc=16)
        self.assertEqual((cf, bc), (0, 16))
        self.assertEqual(self.call("K_SPEEK", af=self.page << 8, hl=0)[0], 0)   # from the start

    def test_four_handles(self):
        for i in range(4):
            self.assertEqual(self.fopen(f"F{i}.TXT", FA_CREATE_TRUNC), (i, 0))
        self.assertEqual(self.fopen("F4.TXT", FA_CREATE_TRUNC), (0xFC, 1))
        self.call("K_FCLOSE", af=2 << 8)
        self.assertEqual(self.fopen("F4.TXT", FA_CREATE_TRUNC), (2, 0))
        self.assertEqual(self.call("K_FCLOSE", af=7 << 8)[:2], (0xFF, 1))
        self.assertEqual(self.call("K_FREAD", af=5 << 8, de=self.page, bc=1)[:2], (0xFF, 1))

    def test_range_and_answers_with_keys_waiting(self):
        # the call's own answer, with LSX holding keys
        handle, _ = self.fopen("X.TXT", FA_CREATE_TRUNC)
        self.assertEqual(self.call("K_FWRITE", af=handle << 8, de=self.page, hl=0x1F00, bc=0x101)[:2], (0xFD, 1))
        self.m.x1_typeahead(b"zz")
        self.assertEqual(self.fopen("NOSUCH.TXT", FA_READ), (0xFF, 1))
        self.assertEqual(self.m.x1_typeahead_left(), 0)
        self.m.x1_typeahead(b"q")
        self.call("K_FCLOSE", af=handle << 8)                 # 10H: LSX allows interrupts inside
        self.assertEqual(self.m.x1_called_reg(8), 0)
        self.assertEqual(self.m.x1_typeahead_left(), 0)





class Folders(FileCalls):
    """The kernel's current folder (a path) and paths in names. LSX's
    own current folder stays the IDE's; a name call names its folder by
    FCB+0EH (CSCP)."""

    def setUp(self):
        super().setUp()
        top = self.disk / "A"
        (top / "WORK" / "SUB").mkdir(parents=True)
        (top / "WORK" / "A.TXT").write_bytes(b"work's")
        (top / "WORK" / "B.TXT").write_bytes(b"bee")
        (self.home / "A.TXT").write_bytes(b"home's")
        (top / "ROOT.TXT").write_bytes(b"root's")

    def chdir(self, path):
        self.name(path)
        return self.call("K_CHDIR", hl=NAME)[:2]

    def cwd(self):
        a = self.call("K_GETCWD", de=self.page, hl=0x0100)[0]
        text = bytes(self.call("K_SPEEK", af=self.page << 8, hl=0x0100 + i)[0] for i in range(40))
        return chr(a) + ":" + text.split(b"\0")[0].decode()

    def read(self, text):
        handle, cf = self.fopen(text, FA_READ)
        if cf:
            return None
        a, cf, bc, *_ = self.call("K_FREAD", af=handle << 8, de=self.page, hl=0x0400, bc=64)
        self.call("K_FCLOSE", af=handle << 8)
        return bytes(self.call("K_SPEEK", af=self.page << 8, hl=0x0400 + i)[0] for i in range(bc))

    def listing(self, path, between=None):
        self.name(path)
        a, cf, *_ = self.call("K_OPENDIR", hl=NAME, bc=0x1000)
        self.assertEqual(cf, 0, path)
        names = []
        for _ in range(40):
            if between and len(names) == 2:
                between()
            a, cf, *_ = self.call("K_READDIR", af=0xFE00, de=self.page, hl=0x0200)
            self.assertEqual(cf, 0)
            if a == 0:
                break
            rec = bytes(self.call("K_SPEEK", af=self.page << 8, hl=0x0200 + i)[0] for i in range(24))
            name = rec[1:].split(b"\0")[0]
            self.sizes[name.decode()] = int.from_bytes(rec[2 + len(name) + 4:2 + len(name) + 8], "little")
            names.append((name.decode(), rec[0] & 0x10))
        return names

    sizes = {}

    def rename(self, old, new):
        self.name(old)
        self.m.x1_load(NAME + 0x40, new.encode() + b"\0", len(new) + 1)
        return self.call("K_FRENAME", hl=NAME, de=NAME + 0x40)[:2]

    def unlink(self, text):
        self.name(text)
        return self.call("K_FUNLINK", hl=NAME)[:2]

    def test_the_current_folder(self):
        self.assertEqual(self.cwd(), "A:/SLANGIDE")
        self.assertEqual(self.chdir("A:/WORK"), (0, 0))
        self.assertEqual(self.cwd(), "A:/WORK")
        self.assertEqual(self.chdir("A:/NOSUCH"), (0xFF, 1))           # (nothing changes)
        self.assertEqual(self.cwd(), "A:/WORK")
        self.assertEqual(self.chdir("A:/WORK/A.TXT"), (0xFF, 1))       # a file, not a folder
        self.assertEqual(self.chdir("a:/work/sub/.."), (0, 0))
        self.assertEqual(self.cwd(), "A:/WORK")
        self.assertEqual(self.chdir("A:/"), (0, 0))
        self.assertEqual(self.cwd(), "A:/")
        self.assertEqual(self.chdir("B:/NOSUCH"), (0xFF, 1))
        self.assertEqual(self.chdir("A:/SLANGIDE"), (0, 0))
        self.assertEqual(self.cwd(), "A:/SLANGIDE")

    def test_names_in_the_current_folder_and_by_path(self):
        self.assertEqual(self.read("A.TXT"), b"home's")
        self.assertEqual(self.read("A:/WORK/A.TXT"), b"work's")
        self.chdir("A:/WORK")
        self.assertEqual(self.read("A.TXT"), b"work's")
        self.assertEqual(self.read("A:/SLANGIDE/A.TXT"), b"home's")
        self.assertEqual(self.read("A:/ROOT.TXT"), b"root's")
        # X:NAME as before: LSX's current folder of the drive (the IDE's)
        self.assertEqual(self.read("A:A.TXT"), b"home's")
        # made, deleted, renamed there; across folders: refused (CSCP)
        handle, cf = self.fopen("NEW.TXT", FA_CREATE_NEW_W)
        self.assertEqual(cf, 0)
        self.call("K_FCLOSE", af=handle << 8)
        self.assertTrue((self.disk / "A" / "WORK" / "NEW.TXT").exists())
        self.assertFalse((self.home / "NEW.TXT").exists())
        self.assertEqual(self.fopen("B.TXT", FA_CREATE_NEW_W), (0x12, 1))
        self.name("NEW.TXT")
        self.m.x1_load(NAME + 0x40, b"NEWER.TXT\0", 10)
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME + 0x40)[:2], (0, 0))
        self.assertTrue((self.disk / "A" / "WORK" / "NEWER.TXT").exists())
        self.m.x1_load(NAME + 0x40, b"A:/SLANGIDE/X.TXT\0", 18)
        self.name("NEWER.TXT")
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME + 0x40)[:2], (0xFB, 1))
        self.name("NEWER.TXT")
        self.assertEqual(self.call("K_FUNLINK", hl=NAME)[:2], (0, 0))
        self.assertFalse((self.disk / "A" / "WORK" / "NEWER.TXT").exists())
        self.assertEqual((self.home / "A.TXT").read_bytes(), b"home's")

    def test_a_list(self):
        names = self.listing("A:/WORK")
        self.assertEqual(names, [(".", 0x10), ("..", 0x10), ("A.TXT", 0), ("B.TXT", 0), ("SUB", 0x10)])
        self.assertIn(("WORK", 0x10), self.listing("A:/"))
        # another search in the middle of a list: nothing lost or twice
        self.assertEqual(self.listing("A:/WORK", between=lambda: self.read("A:/ROOT.TXT")), names)

    def test_sizes_in_the_list(self):
        # the record: attribute, name, time, date, then the size
        self.sizes = {}
        self.listing("A:/WORK")
        self.assertEqual((self.sizes["A.TXT"], self.sizes["B.TXT"]), (6, 3))

    def test_a_path_without_a_drive_is_on_the_current_folders(self):
        # "/SLANGIDE/..." from B: is B:'s, not the IDE's folder
        (self.disk / "B" / "SLANGIDE").mkdir()
        (self.disk / "B" / "SLANGIDE" / "A.TXT").write_bytes(b"b's")
        self.assertEqual(self.chdir("B:/"), (0, 0))
        self.assertEqual(self.read("/SLANGIDE/A.TXT"), b"b's")
        self.assertEqual(self.unlink("/SLANGIDE/A.TXT"), (0, 0))
        self.assertFalse((self.disk / "B" / "SLANGIDE" / "A.TXT").exists())
        self.assertEqual((self.home / "A.TXT").read_bytes(), b"home's")
        self.assertEqual(self.chdir("/SLANGIDE"), (0, 0))
        self.assertEqual(self.cwd(), "B:/SLANGIDE")

    def test_a_change_that_fell_to_the_root_is_not_done(self):
        # 17H / 13H that LSX made in the root (it could not read the
        # folder), and the check after it falling too: never "done"
        root = self.disk / "A"
        self.chdir("A:/WORK")
        for function, change in ((0x17, lambda: self.rename("A.TXT", "N.TXT")),
                                 (0x13, lambda: self.unlink("A.TXT"))):
            for nth in range(1, 9):
                with self.subTest(function=function, nth=nth):
                    (root / "A.TXT").write_bytes(b"root's a")
                    (root / "N.TXT").unlink(missing_ok=True)
                    self.m.x1_bdos_root_fallback(function, 1, 1)
                    self.m.x1_bdos_root_fallback(0x11, nth, 1)
                    self.assertEqual(change()[1], 1)
                    self.m.x1_bdos_root_fallback(function, 1, 0)
                    self.m.x1_bdos_root_fallback(0x11, 1, 0)
                    self.assertEqual((self.work_a()), b"work's")

    def work_a(self):
        return (self.disk / "A" / "WORK" / "A.TXT").read_bytes()

    def test_a_delete_frees_only_that_folders_handles(self):
        # A.TXT open in two folders; one deleted, the other still open
        work, cf = self.fopen("A:/WORK/A.TXT", FA_READ)
        home, cf2 = self.fopen("A:/SLANGIDE/A.TXT", FA_READ)
        self.assertEqual((cf, cf2), (0, 0))
        self.assertEqual(self.unlink("A:/WORK/A.TXT"), (0, 0))
        a, cf, bc, *_ = self.call("K_FREAD", af=home << 8, de=self.page, hl=0x0400, bc=64)
        self.assertEqual((cf, bc), (0, 6))
        self.assertEqual(self.call("K_FCLOSE", af=home << 8)[1], 0)
        self.assertEqual(self.call("K_FCLOSE", af=work << 8)[1], 1)     # (freed)

    def test_rename_with_the_drive_said_or_not(self):
        # "A:OLD" and "NEW" in the IDE's folder are one drive and folder
        (self.home / "OLD.TXT").write_bytes(b"old")
        self.assertEqual(self.rename("A:OLD.TXT", "NEW.TXT"), (0, 0))
        self.assertEqual(self.rename("NEW.TXT", "A:/SLANGIDE/OLD.TXT"), (0, 0))
        self.assertEqual((self.home / "OLD.TXT").read_bytes(), b"old")

    def test_the_ides_folder_read_on_this_disk(self):
        # the IDE's folder is found by its path each time, not by the
        # cluster the start found (another disk may have it elsewhere, or not)
        self.home.rename(self.disk / "A" / "OTHER")
        self.name("A:/SLANGIDE")
        self.assertEqual(self.call("K_OPENDIR", hl=NAME, bc=0x1000)[1], 1)
        self.assertEqual(self.chdir("A:/SLANGIDE"), (0xFF, 1))

    def test_a_list_that_cannot_be_read_on(self):
        # 12H failing after an entry is an error, not the end
        self.name("A:/WORK")
        self.call("K_OPENDIR", hl=NAME, bc=0x1000)
        self.assertEqual(self.call("K_READDIR", af=0xFE00, de=self.page, hl=0x0200)[:2], (1, 0))
        self.m.x1_bdos_fail(0x12, 1, 1)
        self.assertEqual(self.call("K_READDIR", af=0xFE00, de=self.page, hl=0x0200)[:2], (0xFF, 1))

    def test_a_dot_with_no_extension_is_refused(self):
        # "WORK." and "A." are other spellings of WORK and A
        for path in ("A:/WORK./A.TXT", "A:/WORK/A.", "A:/WORK./"):
            with self.subTest(path=path):
                self.assertEqual(self.fopen(path, FA_READ)[1], 1)
        self.assertEqual(self.chdir("A:/WORK.")[1], 1)
        self.assertEqual(self.cwd(), "A:/SLANGIDE")

    def test_a_folder_entry_at_cluster_0(self):
        # a damaged entry naming the root's cluster: not a way
        # into the root
        (self.disk / "A" / "A.TXT").write_bytes(b"root's a")
        self.m.x1_zero_cluster(b"WORK")
        self.assertEqual(self.chdir("A:/WORK")[1], 1)
        self.assertEqual(self.unlink("A:/WORK/A.TXT")[1], 1)
        self.assertEqual(self.fopen("A:/WORK/A.TXT", 0x0E)[1], 1)     # (FA_CREATE_TRUNC)
        self.assertEqual((self.disk / "A" / "A.TXT").read_bytes(), b"root's a")
        self.assertEqual(self.work_a(), b"work's")

    def test_a_drive_inside_a_path_is_refused(self):
        # "X:" only at the start (a part or a name with a drive
        # in it would pass the filer's checks of protected names)
        for path in ("A:/WORK/B:A.TXT", "A:/SLANGIDE/A:SLANGIDE.DAT", "A:/C:WORK/A.TXT", ":A.TXT"):
            with self.subTest(path=path):
                self.assertEqual(self.fopen(path, FA_READ), (0xFE, 1))
        self.assertEqual(self.chdir("A:/B:WORK"), (0xFE, 1))
        self.assertEqual(self.rename("A:/WORK/A.TXT", "A:/WORK/B:X.TXT"), (0xFE, 1))

    def test_the_ides_folder_by_its_path_not_lsxs(self):
        # names in the IDE's folder are found from the root
        # each time, not in LSX's current folder (another disk may have the
        # IDE's folder elsewhere and another folder where it was)
        self.name("\\WORK")
        self.assertEqual(self.call("K_BDOSCALL", bc=0x005A, de=NAME)[0], 0)   # LSX's moved
        self.assertEqual(self.read("A.TXT"), b"home's")
        self.assertEqual(self.read("A:/SLANGIDE/A.TXT"), b"home's")
        self.assertIsNone(self.read("A:A.TXT"))         # (X:NAME: LSX's, as before: not the IDE's)

    def test_an_e_not_formatted_is_not_a_folder(self):
        # E:'s root is read before it becomes the folder
        self.assertEqual(self.chdir("E:/")[1], 1)
        self.assertEqual(self.cwd(), "A:/SLANGIDE")
        self.name("E:/")
        self.assertEqual(self.call("K_OPENDIR", hl=NAME, bc=0x1000)[1], 1)

    def test_a_list_failing_as_it_starts_again(self):
        # two entries given, another search, then the 12H that
        # passes over them fails: the next call gives the third, not again
        whole = self.listing("A:/WORK")
        self.name("A:/WORK")
        self.call("K_OPENDIR", hl=NAME, bc=0x1000)
        for _ in range(2):
            self.assertEqual(self.call("K_READDIR", af=0xFE00, de=self.page, hl=0x0200)[:2], (1, 0))
        self.read("A:/ROOT.TXT")                                          # (another search)
        self.m.x1_bdos_fail(0x12, 1, 1)
        self.assertEqual(self.call("K_READDIR", af=0xFE00, de=self.page, hl=0x0200)[:2], (0xFF, 1))
        self.m.x1_bdos_fail(0x12, 1, 0)
        self.assertEqual(self.call("K_READDIR", af=0xFE00, de=self.page, hl=0x0200)[:2], (1, 0))
        rec = bytes(self.call("K_SPEEK", af=self.page << 8, hl=0x0200 + i)[0] for i in range(16))
        self.assertEqual(rec[1:].split(b"\0")[0].decode(), whole[2][0])

    def test_a_list_after_many_name_calls(self):
        # 256 searches between two entries (a counter of a byte
        # would be where it was): the list starts again, nothing lost
        fcb = b"\x01???????????" + bytes(25)
        def searches():
            for _ in range(256):
                self.m.x1_load(NAME + 0x80, fcb, len(fcb))
                self.call("K_BDOSCALL", bc=0x0011, de=NAME + 0x80)
        self.assertEqual(self.listing("A:/WORK", between=searches), self.listing("A:/WORK"))

    def test_a_folder_that_falls_to_the_root(self):
        # LSX cannot read the folder named, searches the root (CSCP):
        # the call fails. (An open that falls leaves the root's file as it
        # was; a 16H that falls has made the root's file anew by then: as
        # the saves)
        self.chdir("A:/WORK")
        (self.disk / "A" / "A.TXT").write_bytes(b"root's a")
        self.m.x1_bdos_root_fallback(0x0F, 1, 1)
        self.assertIsNone(self.read("A.TXT"))
        self.m.x1_bdos_root_fallback(0x0F, 1, 0)
        self.m.x1_bdos_root_fallback(0x16, 1, 1)
        self.assertEqual((self.disk / "A" / "A.TXT").read_bytes(), b"root's a")
        self.assertEqual(self.fopen("A.TXT", 0x0E)[1], 1)                # (FA_CREATE_TRUNC: said)
        self.m.x1_bdos_root_fallback(0x16, 1, 0)
        self.assertEqual((self.disk / "A" / "WORK" / "A.TXT").read_bytes(), b"work's")


# LSX-Dodgers 1.64's folder calls (the model's, by 6FH's DE: docs/x1.md): the
# same tests; what 1.64 does otherwise is said where it differs.
class Home164(Home):
    lsx_version = 0x0164

    @unittest.skip("1.62c and 1.63: 1.64 moves (test_root_5ah_right_after_start_moves)")
    def test_root_5ah_right_after_start_does_not_move(self):
        pass

    def test_root_5ah_right_after_start_moves(self):
        # 1.64 goes to the root by "\" right after a COM starts (the IDE does
        # not count on it: K_TOROOT climbs by ".." on every version)
        self.start()
        self.m.x1_set_cwd(0, b"SLANGIDE")
        self.m.x1_load(0xC100, b"\\\0", 2)
        self.assertEqual(self.call("K_BDOSCALL", bc=0x5A, de=0xC100)[0], 0)
        self.assertEqual(self.m.x1_cwd(0), b"")

    def test_5ah_to_a_folder_not_there_fails(self):
        self.start()
        self.m.x1_set_cwd(0, b"SLANGIDE")
        self.m.x1_load(0xC100, b"NOSUCH\0", 7)
        self.assertEqual(self.call("K_BDOSCALL", bc=0x5A, de=0xC100)[0], 0xFF)
        self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")


class Files164(Files):
    lsx_version = 0x0164


class Folders164(Folders):
    lsx_version = 0x0164


if __name__ == "__main__":
    unittest.main()
