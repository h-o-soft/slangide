"""x1 host: the IDE with no EMM, its storage in files on a hard disk
(src/x1/kernel/HDDRV.ASM, KSTART.ASM HD_SETUP). The model's 26H and 27H find
a file by its FCB's name, so what LSX does with the FCB made from the table
(its first cluster) is the real machine's to show; here: that every page
goes to its own file, the start's refusals, the failures, the run.
the files stay (each 8K and a tag) and are used again; the start's
SLANGIDE.DAT copy is not made when the pages hold it already."""
import unittest

from x1.harness_x1 import EMM_512K, X1Machine, build, setup
from x1.test_x1_compiler import COMPILE_STEPS, crlf
from x1.test_x1_run import MapTests, X1Run
import x1.test_x1_turbo as turbo
import x1.test_x1_backup as backup

HDD_TOP = 0xD106            # LSX-Dodgers 1.62c with LD-hdd: its BDOS entry
HDD_SIZE = (5000, 4000)     # 1BH: 5000 clusters of 1K, 4000 free (a 5MB hard disk)
PAGES = None


def setUpModule():
    global PAGES
    PAGES = setup()["kernel"]["EM_NPAGES"]


def names():
    return [f"SLIDE{n:02d}.SWP" for n in range(PAGES)]


def tag(n):
    """A page's file's tag after its 8K (KSTART.ASM KS_HDTAGAT)."""
    return b"SLHDSWP2" + bytes((n, PAGES)) + bytes(6)


class HddBase(X1Machine):
    """SLANGIDE.DAT of the tests (the demo), no EMM, A: a hard disk."""
    tpa_top = HDD_TOP
    disk_size = HDD_SIZE

    def setUp(self):
        super().setUp()
        self.emm(0)
        self.keep = bytes((i * 7) & 255 for i in range(3000))
        (self.home / "KEEP.TXT").write_bytes(self.keep)

    def files(self):
        return sorted(p.name for p in self.home.glob("SLIDE*.SWP"))

    def started(self):
        self.start()
        self.to_key_wait()

    def stopped(self, said):
        self.run_to_lsx()
        self.assertIn(said, self.console())
        self.assertEqual(self.files(), [])
        self.assertEqual((self.home / "KEEP.TXT").read_bytes(), self.keep)

    def at(self, label, steps=20_000_000):
        self.m.x1_break_at(self.ksym[label])
        self.assertEqual(self.m.x1_run(steps), 3, f"not at {label} (PC {self.m.x1_reg(0):04X})")
        self.m.x1_break_at(65536)

class Hdd(HddBase):
    """The start, the storage, the end (the files kept)."""

    def test_pages_in_their_files(self):
        self.started()
        self.assertEqual(self.files(), names())
        self.assertTrue(all((self.home / n).read_bytes()[0x2000:] == tag(i) for i, n in enumerate(names())))
        page = self.lay["PG_DATA"]                  # n = 1 in EM_PAGES: SLIDE01.SWP
        self.call("K_PAGEFILL", af=0x5A00, de=page)
        self.assertEqual(set((self.home / "SLIDE01.SWP").read_bytes()[:0x2000]), {0x5A})
        self.assertEqual(set((self.home / "SLIDE02.SWP").read_bytes()[:0x2000]), {0})   # (not in DEMO.DAT)
        self.assertEqual((self.home / "SLIDE01.SWP").read_bytes()[0x2000:], tag(1))       # (the tag kept)
        self.m.x1_load(0xC100, b"HELLO", 5)
        self.assertEqual(self.call("K_SWRITE", af=page << 8, hl=0x1234, de=0xC100, bc=5)[1], 0)
        self.assertEqual((self.home / "SLIDE01.SWP").read_bytes()[0x1234:0x1239], b"HELLO")
        self.assertEqual(self.call("K_SREAD", af=page << 8, hl=0x1233, de=0xC200, bc=7)[1], 0)
        self.assertEqual(bytes(self.m.x1_peek(0xC200 + i) for i in range(7)), b"ZHELLOZ")
        self.assertEqual(self.m.x1_dta(), self.lay["K_XFER"])          #
        self.key(ord("Q"))
        self.run_to_lsx()
        self.assertEqual(self.files(), names())                         # (kept)
        self.assertEqual((self.home / "KEEP.TXT").read_bytes(), self.keep)

    def test_no_hard_disk(self):
        self.disk_size = (1000, 800)                # (an FD's 1MB)
        self.start()
        self.stopped("no EMM, and the IDE's folder is not on a hard disk")

    def test_the_drives_table(self):
        # a hard disk by LSX's table of the drives (1FH), not by 1BH (it reads
        # the whole FAT for the free clusters: about 10 seconds on 128MB)
        self.start()
        self.at("HD_SETUP_CHECK")
        self.assertEqual(self.m.x1_bdos_count(0x1f), 1)
        self.assertEqual(self.m.x1_bdos_count(0x1b), 0)
        # 2MB: the clusters there (the table's count less FAT entries 0, 1)
        for clusters, hdd in ((2047, False), (2048, True)):
            with self.subTest(clusters=clusters):
                for f in self.home.glob("SLIDE*.SWP"):      # (made by the start above)
                    f.unlink()
                self.disk_size = (clusters, 2000)
                self.start()
                if hdd:
                    self.at("HD_SETUP_CHECK")
                else:
                    self.stopped("no EMM, and the IDE's folder is not on a hard disk")
        # the IDE's drive's entry (K_CURDRV), as on LD-hdd's H:
        self.start()
        self.at("HD_SETUP")
        def entry(drive, clusters):
            at = 0xF600 + 32 * drive
            for i, b in enumerate(bytes(32)):
                self.m.x1_poke(at + i, b)
            for i, b in ((7, 2), (8, (clusters + 2) & 255), (9, (clusters + 2) >> 8), (15, 2)):
                self.m.x1_poke(at + i, b)
        drive = self.ksym["K_CURDRV"]
        kept = self.m.x1_peek(drive)
        self.m.x1_poke(drive, 7)
        for h, a, cf in ((5000, 1000, 0), (1000, 5000, 1)):
            entry(7, h)
            entry(0, a)
            self.assertEqual(self.call("KS_HDSIZE", hl=0xF600)[1], cf, (h, a))
        self.m.x1_poke(drive, kept)

    def test_no_room_below_lsx(self):
        self.start(tpa_top=self.lay["HD_BASE"] + 0x100)
        self.stopped("no EMM, and the IDE's folder is not on a hard disk")

    def test_a_name_there_already(self):
        # one of the names there (the rest of a start that
        # stopped, or someone's): nothing made or removed
        theirs = b"someone's" * 100
        (self.home / "SLIDE20.SWP").write_bytes(theirs)
        self.start()
        self.run_to_lsx()
        self.assertIn("some of SLIDE00.SWP-SLIDE46.SWP are not in the IDE's folder", self.console())
        self.assertEqual(self.files(), ["SLIDE20.SWP"])
        self.assertEqual((self.home / "SLIDE20.SWP").read_bytes(), theirs)
        self.assertEqual(self.m.x1_bdos_count(0x16), 0)
        self.assertEqual(self.m.x1_bdos_count(0x13), 0)

    def test_no_room(self):
        # a file not made (16H), or not written (26H): the ones made go
        self.start()
        self.m.x1_bdos_fail(0x16, 10, 1)
        self.stopped("not enough room on the hard disk")
        for nth in (1, 7):
            self.start()
            self.m.x1_bdos_fail(0x26, nth, 1)
            self.stopped("not enough room on the hard disk")

    def test_a_file_not_its_own(self):
        # the tag read through the table's FCB is not the one read by its
        # name (another LSX)
        self.start()
        self.at("HD_SETUP_CHECK")
        data = bytearray((self.home / "SLIDE05.SWP").read_bytes())
        data[0x2008] ^= 0xFF
        (self.home / "SLIDE05.SWP").write_bytes(bytes(data))
        self.stopped("the files on the hard disk could not be used")

    def test_a_table_entry_wrong(self):
        # the first cluster the table has for a file is another's: the head
        # read through the table's FCB is not the file's mark (the model's
        # 26H, 27H find a file by its FCB+26-27, as LSX)
        self.start()
        self.at("HD_SETUP_CHECK")
        tab = self.ksym["HD_TAB"]
        for i in range(2):
            self.m.x1_poke(tab + 10 + i, self.m.x1_peek(tab + 12 + i))     # file 5's: file 6's
        self.stopped("the files on the hard disk could not be used")

    def name(self, at, text):
        self.m.x1_load(at, text.encode() + b"\0", len(text) + 1)

    def test_its_files_refused_to_the_file_calls(self):
        # the kernel's file calls refuse SLIDE??.SWP in the IDE's
        # folder while they are the storage, and in the root (where LSX
        # deletes one when it cannot read the IDE's folder); in another
        # folder they are files
        (self.disk / "A" / "OTHER").mkdir()
        self.started()
        live = (self.home / "SLIDE05.SWP").read_bytes()
        for path in ("SLIDE05.SWP", "A:/SLANGIDE/SLIDE05.SWP"):
            self.name(0xC100, path)
            for mode in (0x01, 0x0E):                                   # FA_READ, FA_CREATE_TRUNC
                self.assertEqual(self.call("K_FOPEN", bc=mode << 8, hl=0xC100)[1], 1, (path, mode))
            self.assertEqual(self.call("K_FUNLINK", hl=0xC100)[1], 1, path)
            self.name(0xC140, "NEW.TXT")
            self.assertEqual(self.call("K_FRENAME", hl=0xC100, de=0xC140)[1], 1, path)
        self.assertEqual((self.home / "SLIDE05.SWP").read_bytes(), live)
        self.name(0xC100, "A:/SLIDE05.SWP")                             # (the root's too)
        self.assertEqual(self.call("K_FOPEN", bc=0x0E00, hl=0xC100)[1], 1)
        self.assertFalse((self.disk / "A" / "SLIDE05.SWP").exists())
        self.name(0xC100, "A:/OTHER/SLIDE05.SWP")
        handle, cf, *_ = self.call("K_FOPEN", bc=0x0E00, hl=0xC100)
        self.assertEqual(cf, 0)
        self.assertEqual(self.call("K_FCLOSE", af=handle << 8)[1], 0)
        self.assertTrue((self.disk / "A" / "OTHER" / "SLIDE05.SWP").is_file())
        self.key(ord("Q"))
        self.run_to_lsx()
        self.assertEqual(self.files(), names())
        self.assertTrue((self.disk / "A" / "OTHER" / "SLIDE05.SWP").is_file())

    def failing_after_made(self):
        """A start whose files are all made, ended by SLANGIDE.DAT not being
        there (D_LOAD): stopped at HD_DONE (the made files go then)."""
        (self.home / "SLANGIDE.DAT").unlink(missing_ok=True)
        self.start()
        self.at("HD_DONE", 60_000_000)

    def test_the_end_in_the_ides_folder_only(self):
        # LSX's current folder is another when the made files go (a
        # start that fails): the IDE's go, that folder's of the same name stay;
        # a start that does not fail keeps them
        other = self.disk / "A" / "OTHER"
        other.mkdir()
        (other / "SLIDE05.SWP").write_bytes(b"theirs")
        dat = (self.home / "SLANGIDE.DAT").read_bytes()
        self.started()
        self.m.x1_set_cwd(0, b"OTHER")
        self.key(ord("Q"))
        self.run_to_lsx()
        self.assertEqual(self.files(), names())
        self.assertEqual((other / "SLIDE05.SWP").read_bytes(), b"theirs")
        for n in names():
            (self.home / n).unlink()
        self.failing_after_made()
        self.m.x1_set_cwd(0, b"OTHER")
        self.run_to_lsx()
        self.assertIn("SLANGIDE.DAT is not in the IDE's folder", self.console())
        self.assertEqual(self.files(), [])
        self.assertEqual((other / "SLIDE05.SWP").read_bytes(), b"theirs")
        (self.home / "SLANGIDE.DAT").write_bytes(dat)

    def test_one_in_the_root(self):
        # one of the names in the drive's root: the start stops (where
        # LSX makes or deletes when it cannot read the IDE's folder is never a
        # file of that name), the root's file untouched
        root = self.disk / "A"
        (root / "SLIDE30.SWP").write_bytes(b"theirs")
        self.start()
        self.run_to_lsx()
        self.assertIn("SLIDE??.SWP is in the drive's root", self.console())
        self.assertEqual((root / "SLIDE30.SWP").read_bytes(), b"theirs")
        self.assertEqual(self.files(), [])
        self.assertEqual(self.m.x1_bdos_count(0x16), 0)

    def test_the_root_searched_instead(self):
        # LSX could not read the IDE's folder and worked in the
        # root: a file made there stops the start and is not touched again;
        # at the end, an 11H that searched the root, or a 13H that went
        # there, deletes nothing (the IDE's file stays: the next start says so)
        root = self.disk / "A"
        self.start()
        self.m.x1_bdos_root_fallback(0x16, 4, 1)
        self.stopped("the files on the hard disk could not be used")
        self.assertTrue((root / "SLIDE03.SWP").is_file())                # (LSX's 16H made it there)
        (root / "SLIDE03.SWP").unlink()
        dat = (self.home / "SLANGIDE.DAT").read_bytes()
        self.failing_after_made()
        # HD_DONE from the last: an 11H that finds it, its 13H, an 11H that
        # does not; SLIDE00.SWP's first 11H searches the root
        self.m.x1_bdos_root_fallback(0x11, 2 * (PAGES - 1) + 1, 1)
        self.run_to_lsx()
        self.assertEqual(self.files(), ["SLIDE00.SWP"])
        (self.home / "SLIDE00.SWP").unlink()
        self.failing_after_made()
        self.m.x1_bdos_root_fallback(0x13, 1, 1)                         # (SLIDE46's 13H)
        self.run_to_lsx()
        self.assertEqual(self.files(), [f"SLIDE{PAGES - 1:02d}.SWP"])
        self.assertEqual(sorted(p.name for p in root.glob("SLIDE*")), [])
        (self.home / "SLANGIDE.DAT").write_bytes(dat)

    def test_a_table_entry_cleared(self):
        # the last file's first cluster 0 in the table: not read by its
        # name (LSX does not look at it)
        self.start()
        self.at("HD_SETUP_CHECK")
        at = self.ksym["HD_TAB"] + 2 * (PAGES - 1)
        self.m.x1_poke(at, 0)
        self.m.x1_poke(at + 1, 0)
        self.run_to_lsx()
        self.assertIn("SLANGIDE: disk error.", self.console())
        self.assertEqual(self.files(), [])

    def test_a_storage_read_fails(self):
        self.started()
        self.m.x1_bdos_fail(0x27, 1, 1)
        self.assertEqual(self.m.x1_call(self.ksym["K_SREAD"], self.lay["PG_DATA"] << 8, 5, 0xC100, 0,
                                        0x3F80, 0xC000, 5_000_000), 1)
        self.assertIn("SLANGIDE: disk error.", self.console())
        self.assertEqual(self.files(), names())                         # (kept)

    def test_the_emms_form_untouched(self):
        # an EMM: nothing of the hard disk's (heads, files, HD_BASE on)
        self.emm(EMM_512K, header=True)
        self.started()
        self.assertEqual(self.files(), [])
        for label in ("EM_READ", "EM_WRITE", "EM_FILL", "SW_DONE"):
            self.assertNotEqual(self.m.x1_peek(self.ksym[label]), 0xC3, label)
        gmove = self.ksym["K_GATE"] + self.ksym["G_MOVE"] - self.lay["RT_BASE"]
        self.assertEqual(self.m.x1_peek(gmove), 0x7A)
        self.assertEqual(set(self.m.x1_peek(self.lay["HD_BASE"] + i) for i in range(0x206)), {0})


EMM_320K = 320 * 1024        # the X1's own EMM: too small for the pages (47 of 8K)


class SmallEmm(HddBase):
    """An EMM too small for the pages: the hard disk's files when the IDE's
    folder is on one, the EMM not touched (a RAM disk on it stays); else a
    message that says both. KSTART.ASM EM_SETUP_SMALL."""

    def small(self, size=EMM_320K, edisk=False):
        self.emm(size, fill=0x5A, edisk=edisk)
        if edisk:
            self.m.x1_efile_put(b"KEEP.TXT", self.keep, len(self.keep))
        return self.emm_bytes(0, size)

    def screen_at_the_load(self):
        self.m.x1_break_at(self.ksym["D_LOAD"])
        self.assertEqual(self.m.x1_run(100_000_000), 3)
        self.m.x1_break_at(65536)
        return "\n".join(bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)).decode("latin-1").rstrip()
                         for r in range(24))

    def test_the_hard_disks_files(self):
        emm = self.small()
        self.start()
        self.assertIn("The EMM is too small for the IDE: the hard disk is used", self.screen_at_the_load())
        self.to_key_wait()
        self.assertEqual(self.files(), names())
        for label in ("EM_READ", "EM_WRITE", "EM_FILL", "SW_DONE"):
            self.assertEqual(self.m.x1_peek(self.ksym[label]), 0xC3, label)     # (HDDRV.ASM's)
        self.assertEqual(self.emm_bytes(0, EMM_320K), emm)
        self.start()                                    # the second time: the files used again
        shown = self.screen_at_the_load()
        self.assertIn("The EMM is too small for the IDE", shown)
        self.assertIn("Using SLIDE??.SWP on the hard disk", shown)
        self.to_key_wait()
        self.assertEqual(self.files(), names())
        self.assertEqual(self.emm_bytes(0, EMM_320K), emm)

    def test_a_ram_disk_on_it_stays(self):
        # E: formatted on the small EMM (before, "not enough room on E:"):
        # the hard disk's files, E: and all of the EMM as they were
        emm = self.small(edisk=True)
        self.start()
        self.to_key_wait()
        self.assertEqual(self.files(), names())
        self.assertEqual(self.emm_bytes(0, EMM_320K), emm)
        self.assertEqual(self.efile("KEEP.TXT"), self.keep)
        self.assertIsNone(self.efile("SLANGIDE.SWP"))

    def test_no_hard_disk(self):
        # not on a hard disk (or no room below LSX's BDOS for its code): the
        # EMM's message, which says both; nothing written
        for edisk in (False, True):
            for how in ("an FD", "LSX low"):
                with self.subTest(edisk=edisk, how=how):
                    emm = self.small(edisk=edisk)
                    self.disk_size = (1000, 800) if how == "an FD" else HDD_SIZE
                    self.start(tpa_top=self.lay["HD_BASE"] + 0x100 if how == "LSX low" else None)
                    self.stopped("SLANGIDE: the EMM is too small (426KB or more needed),\r\n"
                                 "and the IDE's folder is not on a hard disk (LD-hdd).\r\n")
                    self.assertEqual(self.emm_bytes(0, EMM_320K), emm)
                    self.disk_size = HDD_SIZE

    def test_the_hard_disks_other_refusals_are_their_own(self):
        theirs = b"someone's" * 100
        (self.home / "SLIDE20.SWP").write_bytes(theirs)
        emm = self.small()
        self.start()
        self.run_to_lsx()
        self.assertIn("some of SLIDE00.SWP-SLIDE46.SWP are not in the IDE's folder", self.console())
        self.assertNotIn("too small", self.console())
        self.assertEqual(self.files(), ["SLIDE20.SWP"])
        self.assertEqual(self.emm_bytes(0, EMM_320K), emm)

    def test_the_size_that_just_fits(self):
        # the pages just fit (EMM.ASM's layout): the EMM, with a hard disk
        # there too; 512 bytes less: the hard disk's files
        n = self.ksym["EM_NPAGES"]
        need = n // 7 * 0x10000 + 0x600 + n % 7 * 0x2000
        self.emm(need, header=True)
        self.start()
        self.to_key_wait()
        self.assertEqual(self.files(), [])
        self.assertNotEqual(self.m.x1_peek(self.ksym["EM_READ"]), 0xC3)
        self.small(need - 512)
        self.start()
        self.to_key_wait()
        self.assertEqual(self.files(), names())

    def test_e_that_holds_the_swap_file_is_used(self):
        # 400KB with E: formatted: too small for the EMM as it is (426KB), but
        # E: holds SLANGIDE.SWP (377 clusters of its 381): E:, as before, with a
        # hard disk there or not
        for disk in (HDD_SIZE, (1000, 800)):
            with self.subTest(disk=disk):
                self.emm(400 * 1024, edisk=True)
                self.m.x1_efile_put(b"KEEP.TXT", b"kept", 4)
                self.disk_size = disk
                self.start()
                self.to_key_wait()
                self.assertEqual(self.files(), [])
                self.assertIsNotNone(self.efile("SLANGIDE.SWP"))
                self.assertEqual(self.efile("KEEP.TXT"), b"kept")
                self.disk_size = HDD_SIZE

    def test_e_without_room_on_a_small_emm(self):
        # 400KB with E: too full for the swap file: the EMM too small as it is,
        # so the hard disk's files (E: as it was); with no hard disk, the EMM's
        # message (not "make room": FORMAT E: would not do)
        big = bytes(100 * 1024)
        for disk, said in ((HDD_SIZE, None), ((1000, 800), "the EMM is too small (426KB or more needed),")):
            with self.subTest(disk=disk):
                self.emm(400 * 1024, edisk=True)
                self.m.x1_efile_put(b"BIG.DAT", big, len(big))
                emm = self.emm_bytes(0, 400 * 1024)
                self.disk_size = disk
                self.start()
                if said is None:
                    self.to_key_wait()
                    self.assertEqual(self.files(), names())
                else:
                    self.stopped(said)
                self.assertEqual(self.emm_bytes(0, 400 * 1024), emm)
                self.assertIsNone(self.efile("SLANGIDE.SWP"))
                for f in self.home.glob("SLIDE*.SWP"):
                    f.unlink()
                self.disk_size = HDD_SIZE

    def test_a_full_e_on_a_large_emm(self):
        # 512KB with E: too full for the swap file (a RAM disk with 400KB of
        # files): the hard disk's files, said, E: and the EMM as they were;
        # with no hard disk, E:'s message as before (make room, or FORMAT E:)
        big = bytes(400 * 1024)
        for disk in (HDD_SIZE, (1000, 800)):
            with self.subTest(disk=disk):
                self.emm(EMM_512K, edisk=True)
                self.m.x1_efile_put(b"BIG.DAT", big, len(big))
                emm = self.emm_bytes(0, EMM_512K)
                self.disk_size = disk
                self.start()
                if disk == HDD_SIZE:
                    self.assertIn("No room on E: for the IDE: the hard disk is used", self.screen_at_the_load())
                    self.to_key_wait()
                    self.assertEqual(self.files(), names())
                else:
                    self.stopped("not enough room on E: (make room, or FORMAT E:)")
                self.assertEqual(self.emm_bytes(0, EMM_512K), emm)
                self.assertEqual(self.efile("BIG.DAT"), big)
                self.assertIsNone(self.efile("SLANGIDE.SWP"))
                for f in self.home.glob("SLIDE*.SWP"):
                    f.unlink()
                self.disk_size = HDD_SIZE


class HddRunBase(X1Run):
    """The editor and the compiler, a run and back, with the storage in the
    hard disk's files."""
    tpa_top = HDD_TOP
    disk_size = HDD_SIZE

    def setUp(self):
        super().setUp()
        self.emm(0)

    def files(self):
        return sorted(p.name for p in self.home.glob("SLIDE*.SWP"))

    def source(self):
        lines = ["MAIN()", "BEGIN"] + [f'  PRINT("LINE {i:03d}", /);' for i in range(60)] + ["END;"]
        return crlf("\n".join(lines) + "\n")

class HddRun(HddRunBase):
    """The editor, a compile and a run with the storage in the files."""

    def test_edit_compile_run_and_quit(self):
        source = self.source()                      # (2KB: K_FREAD's 256 bytes at a time, each
        self.start(source)                          #  to the storage between)
        self.assertEqual(self.files(), names())
        self.assertEqual(self.status()["len"], len(source))
        self.cmd("R")
        self.m.x1_break_at(0x0100)                  # the program, loaded
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        peek = self.m.x1_peek
        self.assertEqual(peek(6) | peek(7) << 8, self.lay["RT_BASE"])  # its top as with the EMM
        self.assertEqual(self.m.x1_dta(), 0x80)
        hd = range(self.lay["HD_BASE"], self.ksym["HD_END"])
        before = bytes(peek(a) for a in hd)
        self.m.x1_break_at(self.ksym["G_RETURN"])   # (around the program only)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertEqual(bytes(peek(a) for a in hd), before)
        screen = self.to_gate()
        self.assertTrue(any("LINE 059" in r for r in screen))
        self.assertEqual(self.m.x1_peek(self.ksym["K_PARTSBAD"]), 0)   # read back whole
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.status()["len"], len(source))
        self.assertEqual(self.save(), source)
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual(self.files(), names())

    def test_written_then_read_whole(self):
        # LSX's 26H leaves a part of a sector in its buffer and 27H reads whole
        # sectors past it (the model has its buffer): after each storage write
        # the buffers go out (5FH). The filer writes the folder's path into
        # its page and reads the page back whole: it starts in the IDE's
        # folder (on the real machine it went to the root, and the saves with it)
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        flushes = self.m.x1_bdos_count(0x5F)
        self.m.x1_load(0xC100, b"HELLO", 5)
        page = self.lay["PG_DATA"]
        self.assertEqual(self.call("K_SWRITE", af=page << 8, hl=0x0234, de=0xC100, bc=5)[1], 0)
        self.assertEqual(self.m.x1_bdos_count(0x5F), flushes + 1)
        self.call("K_SREAD", af=page << 8, hl=0x0200, de=0xC200, bc=0x200)
        self.assertEqual(self.m.x1_bdos_count(0x5F), flushes + 1)          # (not after a read)
        self.assertEqual(bytes(self.m.x1_peek(0xC234 + i) for i in range(5)), b"HELLO")
        self.cmd("L")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("FILES  A:/SLANGIDE", self.screen()[22])
        self.assertTrue(any(r.startswith("SLANGIDE.DAT") for r in self.screen()), self.screen())
        # a 5FH made to fail: the part of a sector written stays in LSX's buffer
        self.m.x1_bdos_fail(0x5F, 1, 1)
        self.m.x1_load(0xC100, b"WORLD", 5)
        self.call("K_SWRITE", af=page << 8, hl=0x0434, de=0xC100, bc=5)
        self.assertNotEqual((self.home / "SLIDE01.SWP").read_bytes()[0x434:0x439], b"WORLD")

    def test_read_back_fails(self):
        # the IDE's read-back after the run fails at its second part:
        # the gate's way out (LSX's page 0, "lost"), nothing of the kernel used
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.cmd("R")
        self.to_readback()
        self.m.x1_bdos_fail(0x27, 2, 1)
        self.m.x1_break_at(self.ksym["K_ABORT"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 1, f"PC {self.m.x1_reg(0):04X}")
        self.m.x1_break_at(65536)
        self.assertIn("SLANGIDE lost; start again.", self.console())
        self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8)), self.page0)

    def test_load_fails(self):
        # the program's load fails: back as by a warm boot, the IDE read back
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.cmd("R")
        self.m.x1_break_at(self.lay["LOAD_AT"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_fail(0x27, 1, 1)
        self.to_gate()
        self.assertEqual(self.m.x1_peek(self.ksym["K_PARTSBAD"]), 0)
        self.assertIn("Run ended", self.back())

    def test_a_warm_boot_as_the_keep_goes_out(self):
        # the keep's last part of a sector goes out of LSX's buffer (5FH)
        # before the program's warm boot is set: a warm boot there (a write
        # that failed) ends the IDE, its files gone, the program not started
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.cmd("R")
        self.m.x1_break_at(self.ksym["HD_GMOVE"])               # (the first: the keep)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_wboot(0x5F, 1, 1)
        self.m.x1_break_at(self.lay["LOAD_AT"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 1, f"PC {self.m.x1_reg(0):04X}")
        self.m.x1_break_at(65536)
        self.assertEqual(self.files(), names())                         # (kept)

    def test_keep_fails(self):
        # the IDE's keep before the run fails: the IDE ends (its kernel whole)
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.cmd("R")
        self.m.x1_break_at(self.ksym["HD_GMOVE"])               # (the first: the keep)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_fail(0x26, 1, 1)
        self.run_to_lsx(COMPILE_STEPS)
        self.assertIn("SLANGIDE: disk error.", self.console())
        self.assertEqual(self.files(), names())                         # (kept)


class HddAgain(HddRunBase):
    """the files kept and used again at the next start; the start's
    copy of SLANGIDE.DAT made only when a page is not as the DAT's table says."""

    def page_file(self, page):
        """The file of a page of the storage (EM_PT: A = the file's number)."""
        n = self.m.x1_peek(self.ksym["EM_PT"] + 3 * page + 2)
        return self.home / f"SLIDE{n:02d}.SWP"

    def first(self):
        """A start, its files made, then ESC Q -> their contents."""
        self.start()
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual(self.files(), names())
        return {n: (self.home / n).read_bytes() for n in names()}

    def again(self, text=None, steps=COMPILE_STEPS):
        """The next start, counted (the BDOS calls, the copy's instructions) up
        to the editor."""
        self.m.x1_prof(1)
        self.start(text)
        return self.m.x1_bdos_count(0x16), self.m.x1_prof_at(self.ksym["D_COPY"] + 3)

    def test_used_again(self):
        # the files used again: none made, the copy not made, the pages as
        # they were; the editor, a compile and a run
        before = self.first()
        made, copied = self.again(crlf("MAIN()\nBEGIN\n  PRINT(\"AGAIN\", /);\nEND;\n"))
        self.assertEqual((made, copied), (0, 0))
        edit1 = self.page_file(self.lay["PG_EDIT1"]).name
        for n in names():
            if n != edit1:
                self.assertEqual((self.home / n).read_bytes()[0x2000:], before[n][0x2000:], n)
        self.assertEqual(self.compile_here("C"), "Compiled. No errors.")
        self.cmd("R")
        self.assertTrue(any("AGAIN" in r for r in self.to_gate()))
        self.assertEqual(self.back(), "Run ended: END")
        self.cmd("Q")
        self.run_to_lsx()
        self.assertEqual(self.files(), names())

    def compile_here(self, key):
        self.cmd(key)
        self.wait_editor(COMPILE_STEPS)
        return self.screen()[23].rstrip()

    def test_the_editors_data_0(self):
        # the editor's data of the start before (E_MAGIC with
        # it: written back to PG_EDIT1 by a compile) is 0 at the next start
        # when the copy is not made, whatever the window's RAM holds
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.assertEqual(self.compile_here("C"), "Compiled. No errors.")
        self.cmd("Q")
        self.run_to_lsx()
        edit1 = self.page_file(self.lay["PG_EDIT1"])
        self.assertNotEqual(set(edit1.read_bytes()[0x1000:0x2000]), {0})
        X1Machine.start(self)
        self.m.x1_break_at(self.ksym["K_RUNCOMP"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertNotEqual(set(bytes(self.m.x1_peek(self.lay["WIN_BASE"] + 0x1000 + i) for i in range(16))), {0})
        self.assertEqual(set(edit1.read_bytes()[0x1000:0x2000]), {0})
        self.wait_editor()
        self.assertEqual(self.status()["len"], 0)

    def test_a_page_not_as_the_table_says(self):
        # a page of the IDE's parts changed (a read again after a
        # run cut off, say; its marks as they were): the copy made, the page
        # right again; a copy cut off: made at the next start too
        before = self.first()
        edit0 = self.page_file(self.lay["PG_EDIT0"])
        data = bytearray(edit0.read_bytes())
        data[0x1000] ^= 0xFF
        edit0.write_bytes(bytes(data))
        made, copied = self.again()
        self.assertEqual(made, 0)
        self.assertGreater(copied, 0)
        self.assertEqual(edit0.read_bytes(), before[edit0.name])
        self.cmd("Q")
        self.run_to_lsx()
        edit0.write_bytes(bytes(data))
        X1Machine.start(self)
        self.m.x1_break_at(self.ksym["D_COPY"] + 3)                  # (the first entry's)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_fail(0x27, 2, 1)                              # (the second's read)
        self.run_to_lsx(COMPILE_STEPS)
        self.assertEqual(self.files(), names())
        made, copied = self.again()
        self.assertGreater(copied, 0)
        self.assertEqual(edit0.read_bytes(), before[edit0.name])

    def test_a_page_not_0_after_its_entry(self):
        # a byte not 0 in a page after its entry (CX1's: shorter
        # than 8K; the compiler's pages are checked as 8K after a run): the
        # copy made, the page 0 there again
        before = self.first()
        compx = self.page_file(self.lay["PG_COMPX"])
        data = bytearray(compx.read_bytes())
        self.assertEqual(data[0x1FFF], 0)
        data[0x1FFF] = 1
        compx.write_bytes(bytes(data))
        made, copied = self.again()
        self.assertGreater(copied, 0)
        self.assertEqual(compx.read_bytes(), before[compx.name])

    def test_a_dat_damaged_in_its_contents(self):
        # SLANGIDE.DAT's contents changed, its header and table
        # not: the pages are right, the start uses them; a page made wrong
        # later: the copy finds the DAT damaged
        self.first()
        dat = self.home / "SLANGIDE.DAT"
        data = bytearray(dat.read_bytes())
        data[-100] ^= 0xFF
        dat.write_bytes(bytes(data))
        made, copied = self.again()
        self.assertEqual(copied, 0)
        self.cmd("Q")
        self.run_to_lsx()
        edit0 = self.page_file(self.lay["PG_EDIT0"])
        page = bytearray(edit0.read_bytes())
        page[0x1000] ^= 0xFF
        edit0.write_bytes(bytes(page))
        X1Machine.start(self)
        self.run_to_lsx(COMPILE_STEPS)
        self.assertIn("SLANGIDE.DAT is damaged", self.console())
        self.assertEqual(self.files(), names())

    def test_a_dat_without_the_built_libraries(self):
        # a DAT with no entry for the built libraries' pages
        # (PG_LIBB..): those pages 0 after its start (the bundle of the DAT
        # before does not stay for the compiler)
        self.first()
        lib, n_lib = self.lay["PG_LIBB"], self.lay["PG_LIBBN"]
        pages = [self.page_file(lib + i) for i in range(n_lib)]
        self.assertNotEqual(set(pages[0].read_bytes()[:0x2000]), {0})
        dat = bytearray(setup()["editor_dat"])
        n = dat[12]
        table = [bytes(dat[32 + 16 * i:48 + 16 * i]) for i in range(n)]
        keep = b"".join(e for e in table if not lib <= e[0] < lib + n_lib)
        dat[12] = len(keep) // 16
        dat[13:15] = build.crc16(keep).to_bytes(2, "little")
        dat[32:32 + 16 * n] = keep + bytes(16 * n - len(keep))
        (self.home / "SLANGIDE.DAT").write_bytes(bytes(dat))
        self.again(crlf("MAIN()\nBEGIN\nEND;\n"))
        for page in pages:
            self.assertEqual(set(page.read_bytes()[:0x2000]), {0}, page.name)
        self.assertEqual(self.compile_here("C"), "Compiled. No errors.")

    def test_another_dat(self):
        # SLANGIDE.DAT of another build (the tests' demo): the copy made
        self.first()
        (self.home / "SLANGIDE.DAT").write_bytes(setup()["dat"])
        X1Machine.start(self)
        self.m.x1_prof(1)
        self.to_key_wait(COMPILE_STEPS)
        self.assertGreater(self.m.x1_prof_at(self.ksym["D_COPY"] + 3), 0)
        self.assertEqual(self.m.x1_bdos_count(0x16), 0)


class HddNotTheIdes(HddBase):
    """files of those names that are not as the IDE makes them: the
    start stops, nothing written or removed."""

    def kept(self):
        self.started()
        self.key(ord("Q"))
        self.run_to_lsx()
        return {n: (self.home / n).read_bytes() for n in names()}

    def refused(self, before, said):
        self.start()
        self.run_to_lsx()
        self.assertIn(said, self.console())
        self.assertEqual({p.name: p.read_bytes() for p in self.home.glob("SLIDE*.SWP")}, before)
        for f in (0x16, 0x13, 0x26):
            self.assertEqual(self.m.x1_bdos_count(f), 0, hex(f))

    def test_files_not_the_ides(self):
        before = self.kept()
        for name, change in (("SLIDE07.SWP", lambda d: d[:0x2000]),                   # (an earlier version's: 8K)
                             ("SLIDE07.SWP", lambda d: d[:0x2008] + b"\x63" + d[0x2009:]),   # its number
                             ("SLIDE40.SWP", lambda d: d[:0x2000] + b"X" + d[0x2001:])):     # the mark
            with self.subTest(name=name):
                files = dict(before)
                files[name] = change(before[name])
                for n, d in files.items():
                    (self.home / n).write_bytes(d)
                self.refused(files, "SLIDE??.SWP in the IDE's folder is not the IDE's")
        for n, d in before.items():
            (self.home / n).write_bytes(d)
        for gone in ("SLIDE10.SWP", "SLIDE00.SWP"):         # (SLIDE00.SWP there: the others
            with self.subTest(gone=gone):                   #  are opened, not searched for)
                for n, d in before.items():
                    (self.home / n).write_bytes(d)
                (self.home / gone).unlink()
                files = {n: d for n, d in before.items() if n != gone}
                self.refused(files, "some of SLIDE00.SWP-SLIDE46.SWP are not in the IDE's folder")

    def test_a_file_not_opened_when_used_again(self):
        # all there, one's 0FH fails (a read): the files kept,
        # not "delete them"; the folder not searched either: as when counted
        before = self.kept()
        for fail11, said in ((False, "SLANGIDE: disk error."),
                             (True, "SLIDE??.SWP is in the drive's root (or the IDE's folder could not be read)")):
            with self.subTest(fail11=fail11):
                self.start()
                self.at("HD_SETUP_EACH")
                self.m.x1_bdos_fail(0x0F, 3, 1)
                if fail11:
                    self.m.x1_bdos_fail(0x11, 1, 1)
                self.run_to_lsx()
                self.assertIn(said, self.console())
                self.assertNotIn("delete them", self.console())
                self.assertEqual({n: (self.home / n).read_bytes() for n in names()}, before)
                for f in (0x16, 0x13, 0x26):
                    self.assertEqual(self.m.x1_bdos_count(f), 0, hex(f))

    def test_names_searched_once_when_used_again(self):
        # the files there: only SLIDE00.SWP searched for (11H), in the IDE's
        # folder; made: each in the IDE's folder and in the root
        self.start()
        self.at("HD_SETUP_CHECK")
        made = self.m.x1_bdos_count(0x11)
        self.kept()
        self.start()
        self.at("HD_SETUP_CHECK")
        self.assertEqual(made - self.m.x1_bdos_count(0x11), 2 * PAGES - 1)

    def test_a_table_entry_wrong_when_used_again(self):
        before = self.kept()
        self.start()
        self.at("HD_SETUP_CHECK")
        tab = self.ksym["HD_TAB"]
        for i in range(2):
            self.m.x1_poke(tab + 10 + i, self.m.x1_peek(tab + 12 + i))     # file 5's: file 6's
        self.run_to_lsx()
        self.assertIn("the files on the hard disk could not be used", self.console())
        self.assertEqual({n: (self.home / n).read_bytes() for n in names()}, before)


class HddBackup(backup.Backup):
    """the text back after an IPL reset, as in the EMM's form (the
    files kept: the text's pages and the record in PG_SAVE0's file)."""
    tpa_top = HDD_TOP
    disk_size = HDD_SIZE
    SOURCE = backup.InTheEmm.SOURCE
    test_the_text_back_after_an_ipl_reset = backup.InTheEmm.test_the_text_back_after_an_ipl_reset
    test_no_gives_an_empty_text = backup.InTheEmm.test_no_gives_an_empty_text
    test_a_run_that_came_back_is_not_asked = backup.InTheEmm.test_a_run_that_came_back_is_not_asked

    def setUp(self):
        super().setUp()
        self.emm(0)

    def emm_record(self):
        n = self.page_at(self.lay["PG_SAVE0"]) >> 16
        return (self.home / f"SLIDE{n:02d}.SWP").read_bytes()[:128]


class HddTurbo(HddRun):
    """A turbo: the CTC watches BREAK while a program runs."""

    def start(self, text=None, name="SOURCE.SL", **kw):
        if kw or text is None and not hasattr(self, "esym"):
            X1Machine.start(self, **kw)
            self.m.x1_turbo(*turbo.CtcBreak.MACHINE)
            return
        if text is not None:
            (self.home / name).write_bytes(text)
        X1Machine.start(self)
        self.m.x1_turbo(*turbo.CtcBreak.MACHINE)
        self.wait_editor()
        if text is not None:
            self.load(name)

    def test_keep_fails(self):
        # the keep before the run fails on a turbo: LSX's CTC entry and
        # channel 0 as they were (the watch is set up after the keep)
        super().test_keep_fails()
        self.assertEqual(self.m.x1_peek(0xEEC0) | self.m.x1_peek(0xEEC1) << 8, 0xDF79)
        self.assertEqual(self.m.x1_ctc0(0), 0)

    def test_edit_compile_run_and_quit(self):
        super().test_edit_compile_run_and_quit()
        self.assertGreater(self.m.x1_ctc0(2), 0)                         # (it did watch)


# LSX-Dodgers 1.64's folder calls (the model's: docs/x1.md): the same tests;
# what 1.64 does otherwise is said where it differs.
class Hdd164(Hdd):
    lsx_version = 0x0164

    @unittest.skip("1.62c and 1.63: 1.64 does not use the root (test_an_unreadable_folder_stops_the_start)")
    def test_the_root_searched_instead(self):
        pass

    def test_an_unreadable_folder_stops_the_start(self):
        # 1.64 answers a folder it cannot read with an error, not the root:
        # the 16H of a file the IDE makes fails, the start stops (as for no
        # room) and nothing is made in the root
        root = self.disk / "A"
        self.start()
        self.m.x1_bdos_root_fallback(0x16, 4, 1)
        self.stopped("not enough room on the hard disk")
        self.assertEqual(sorted(p.name for p in root.glob("SLIDE*")), [])


class HddNotTheIdes164(HddNotTheIdes):
    lsx_version = 0x0164


class SmallEmmRun(HddRunBase):
    """The editor, a compile, a run and the end with a 320KB EMM there: the
    hard disk's files, as with no EMM; the EMM as it was."""

    def setUp(self):
        super().setUp()
        self.emm(EMM_320K, fill=0x5A)

    def test_edit_compile_run_and_quit(self):
        HddRun.test_edit_compile_run_and_quit(self)
        self.assertEqual(set(self.emm_bytes(0, EMM_320K)), {0x5A})


class HddMapAtStart(MapTests, HddRunBase):
    """ESC M right after a start with the hard disk's files (used again from
    the second start): "No map yet" (test_x1_run.MapTests)."""

    def test_no_map_on_a_second_start(self):
        super().test_no_map_on_a_second_start()
        self.assertEqual(self.files(), names())


if __name__ == "__main__":
    unittest.main()
