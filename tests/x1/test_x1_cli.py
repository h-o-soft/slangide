"""x1cli: the command-line compiler for LSX-Dodgers on the X1 (SLANG.COM and
SLANG.DAT, docs/x1cli.md) on the X1 model (x1machine.c).

- SLANG NAME writes the COM the X1 IDE's ESC W writes, byte for byte (the
  samples, and sources the IDE's tests compile), and /M the IDE's map.
- The storage is the EMM's first 312KB (38 pages and the header): 312KB
  (and so the X1's 320KB) is enough, a smaller EMM is refused; after the
  start-up (which measures the EMM), nothing past it is read or written;
  what is left at a 64K's start never looks like a RAM disk.
- The EMM is the IDE's too (the same header): each starts on what the other
  left without asking; an EMM with something else in it is asked for.
- The command line, the folders (the current one, another drive's, a path),
  SLANG.DAT's place, the refusals.
"""
import os
from pathlib import Path
import re
import tempfile
import unittest

from x1.harness_x1 import HEADER, ROOT, TPA_TOP, setup
from x1.test_x1_compiler import COMPILE_STEPS, X1Compiler, crlf
import build

BUILD = Path(os.environ.get("SLANGIDE_BUILD_X1CLI", str(ROOT / "build/test-x1cli")))
EMM_320K = 320 * 1024
TURBO_CTC = 0x1FA2                  # LSX's _CTC on a turbo (its own CTC: tests/x1/test_x1_turbo.py)
RUN_STEPS = 400_000_000
SAMPLES = ROOT / "samples-x1"
INCLUDED_ONLY = {"STRINGS.SL"}      # a sample UITEST.SL includes: not a program (samples-x1/README.md)
_cli = {}


def cli():
    """Build SLANG.COM / SLANG.DAT once per process (the model: setup())."""
    if not _cli:
        setup()
        report = build.build_x1cli(build.find_assembler(None), BUILD)
        _cli.update(report=report, layout=build.layout("x1cli"), kernel=build.symbols(BUILD / "KERNEL.sym"),
                    com=(BUILD / "SLANG.COM").read_bytes(), dat=(BUILD / "SLANG.DAT").read_bytes())
    return _cli


def setUpModule():
    cli()


def dat_entries(dat):
    """SLANG.DAT (tools/build.py make_dat) -> {page: its bytes}."""
    import struct
    entries = {}
    for k in range(dat[12]):
        page, offset, length, place = struct.unpack_from("<BHH", dat, 32 + 16 * k) + \
            (int.from_bytes(dat[32 + 16 * k + 5:32 + 16 * k + 8], "little"),)
        entries[page] = dat[place:place + length]
    return entries


def storage_bytes():
    """The EMM the storage reaches: the header's slot and one per page."""
    return (cli()["kernel"]["EM_NPAGES"] + 1) * 0x2000


class CliRun:
    """SLANG.COM on the model (self.m, self.disk): a fresh start each time, as
    LSX starts a COM; the EMM stays as it is (an IPL reset keeps it)."""

    lsx_version = 0x0164

    def slang(self, args="", folder="", answer=None, cwds=(), run=True, path=""):
        """SLANG args with A:'s current folder FOLDER (cwds: more (drive,
        folder)) and LSX's PATH; answer: the key for the EMM's question (it
        must come). run=False: only set up. -> what it said."""
        c = cli()
        self.m.x1_init(TPA_TOP, 1)
        self.m.x1_lsx_path(path.encode())
        self.m.x1_lsx_version(0x011D, self.lsx_version, 0)
        self.m.x1_disk_size(1000, 800)
        self.m.x1_disk(str(self.disk).encode())
        for drive, path in ((0, folder),) + tuple(cwds):
            self.m.x1_set_cwd(drive, path.encode())
        self.m.x1_load(0x0100, c["com"], len(c["com"]))
        self.m.x1_cmdline((" " + args).encode() if args else b"")
        if not run:
            return None
        if answer is not None:
            self.run_to("S_STORE_KEY")
            self.m.x1_typeahead(answer)
        self.finish()
        return self.m.x1_console().decode("latin-1")

    def run_to(self, label):
        self.m.x1_break_at(cli()["kernel"][label])
        result = self.m.x1_run(RUN_STEPS)
        self.m.x1_break_at(65536)
        self.assertEqual(result, 3, f"not at {label} (result {result}, PC {self.m.x1_reg(0):04X}):\n"
                         + self.m.x1_console().decode("latin-1"))

    def finish(self):
        result = self.m.x1_run(RUN_STEPS)
        self.assertEqual(result, 1, f"not back in LSX (result {result}, PC {self.m.x1_reg(0):04X}):\n"
                         + self.m.x1_console().decode("latin-1"))
        self.assertEqual(self.m.x1_violation(), 0, "the kernel did something the model does not have")

    def emm_marks(self, size):
        """64K starts in the EMM whose bytes look like a RAM disk's marks."""
        found = []
        for base in range(0, size, 0x10000):
            for at, mark in build.RAMDISK_MARKS:
                if base + at < size and self.m.x1_emm_peek(base + at) == mark:
                    found.append(base + at)
        return found


class CliCase(CliRun, unittest.TestCase):
    """A fresh model and disks: A: holds \\SLANGIDE\\SLANG.DAT; a 320KB EMM with
    the IDE's header."""

    def setUp(self):
        state = setup()
        self.m = state["lib"]
        self.temp = tempfile.TemporaryDirectory(prefix="slangide-x1cli-")
        self.addCleanup(self.temp.cleanup)
        self.disk = Path(self.temp.name)
        for drive in "ABCD":
            (self.disk / drive).mkdir()
        self.home = self.disk / "A" / "SLANGIDE"
        self.home.mkdir()
        (self.home / "SLANG.DAT").write_bytes(cli()["dat"])
        self.emm(EMM_320K)

    def emm(self, size, header=True, fill=0):
        self.m.x1_emm(size, fill)
        self.m.x1_edisk(0, 0x200)
        if header:
            for i, b in enumerate(HEADER):
                self.m.x1_emm_poke(i, b)

    def put(self, path, text):
        path = self.disk / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(crlf(text) if isinstance(text, str) else text)


HELLO = 'MAIN()\nBEGIN\n  PRINT("HI", /, "X1");\nEND;\n'


class Compile(CliCase):

    def test_hello(self):
        self.put("A/HELLO.SL", HELLO)
        out = self.slang("HELLO")
        self.assertTrue(out.endswith("HELLO.COM: 274 bytes (0100H-0211H)\r\n"), out)
        self.assertEqual((self.disk / "A/HELLO.COM").stat().st_size, 274)
        self.assertFalse((self.disk / "A/HELLO.MAP").exists())

    def test_map_with_m(self):
        self.put("A/HELLO.SL", HELLO)
        self.slang("/M HELLO")
        text = (self.disk / "A/HELLO.MAP").read_bytes()
        self.assertIn(b"MAIN", text)

    def test_errors(self):
        self.put("A/BAD.SL", "MAIN()\nBEGIN\n  X = ;\nEND;\n")
        (self.disk / "A/BAD.COM").write_bytes(b"old")
        out = self.slang("BAD")
        self.assertRegex(out, r"Compile failed: \d+ error\(s\)\.\r\n$")
        self.assertEqual((self.disk / "A/BAD.COM").read_bytes(), b"old")    # left as it was

    def test_the_source_folder_is_the_current_one(self):
        """The current folder (and #INCLUDE in it); a path from there; one
        from the root; another drive's current folder."""
        self.put("A/SRC/HELLO.SL", HELLO.replace("BEGIN", "BEGIN\n  #INCLUDE PART.LIB"))
        self.put("A/SRC/PART.LIB", 'PRINT("PART");\n')
        self.slang("HELLO", folder="SRC")
        self.assertTrue((self.disk / "A/SRC/HELLO.COM").is_file())
        (self.disk / "A/SRC/HELLO.COM").unlink()
        self.slang("SRC\\HELLO")
        self.assertTrue((self.disk / "A/SRC/HELLO.COM").is_file())
        (self.disk / "A/SRC/HELLO.COM").unlink()
        self.slang("\\SRC\\HELLO", folder="SLANGIDE")
        self.assertTrue((self.disk / "A/SRC/HELLO.COM").is_file())
        self.put("B/WORK/HELLO.SL", HELLO)
        self.slang("B:HELLO", cwds=((1, "WORK"),))
        self.assertTrue((self.disk / "B/WORK/HELLO.COM").is_file())

    def test_a_dat_whose_cx1_is_too_long_is_refused(self):
        """CX1's entry (RAM from C000H) longer than the build's: refused before
        anything is copied (else it could run past CX1, over LSX's BDOS)."""
        lay = cli()["layout"]
        entries = dat_entries(cli()["dat"])
        items = [(page, 0, data) for page, data in entries.items()]
        items = [(p, o, d + bytes(0x2000 - len(d)) if p == lay["PG_COMPX"] else d) for p, o, d in items]
        (self.home / "SLANG.DAT").write_bytes(build.make_dat(items, build.version()))
        self.put("A/HELLO.SL", HELLO)
        self.slang("HELLO", run=False)
        size = lay["TPA_MIN"] - 0xC000                       # (below LSX's BDOS)
        self.m.x1_load(0xC000, bytes(size), size)
        self.finish()
        self.assertIn("SLANG: SLANG.DAT is not in the right form.", self.m.x1_console().decode("latin-1"))
        self.assertEqual(bytes(self.m.x1_peek(0xC000 + i) for i in range(size)), bytes(size))

    def test_slang_dat_in_the_current_folder_first(self):
        self.put("A/WORK/HELLO.SL", HELLO)
        (self.disk / "A/WORK/SLANG.DAT").write_bytes(b"SLD1" + bytes(60))   # not a good one: it is the one used
        out = self.slang("HELLO", folder="WORK")
        self.assertIn("SLANG.DAT", out)
        self.assertFalse((self.disk / "A/WORK/HELLO.COM").exists())

    def test_the_second_start_reads_its_ram_parts_again(self):
        """FURUI: the areas leave the target until WORK is after the code
        (host/chost_failed.inc): the compiler starts again; its resident
        page and CX1 come from SLANG.DAT again (D_RAMAGAIN) as the DAT has
        them (the first compile changed CX1's fields), and nothing of the
        storage is written then."""
        entries = dat_entries(cli()["dat"])
        lay = cli()["layout"]
        self.put("A/FURUI.SL", (SAMPLES / "FURUI.SL").read_bytes())
        self.slang("FURUI", run=False)
        self.run_to("D_RAMAGAIN")
        cx1 = entries[lay["PG_COMPX"]]
        self.assertNotEqual(self.ram(0xC000, len(cx1)), cx1)          # (the first compile's)
        writes = self.m.x1_emm_writes()
        self.run_to("K_RUNCOMP_FIRST")
        self.assertEqual(self.m.x1_emm_writes(), writes)
        self.assertEqual(self.ram(0xC000, len(cx1)), cx1)
        comp0 = entries[lay["PG_COMP0"]]
        self.assertEqual(self.ram(lay["COMP_BASE"], len(comp0)), comp0)
        self.finish()
        self.assertIn("FURUI.COM:", self.m.x1_console().decode("latin-1"))

    def ram(self, address, count):
        return bytes(self.m.x1_peek(address + i) for i in range(count))

    def test_ram_outside_the_com_as_something_left_it(self):
        """The kernel's buffers (K_LOW-K_LOW_END: not in the COM) are 0 at
        the start, whatever RAM held there."""
        c = cli()
        k = c["kernel"]
        self.put("A/HELLO.SL", HELLO)
        for args, said in (("HELLO", "HELLO.COM:"), ("", "SLANG [/M] NAME[.SL]")):
            with self.subTest(args):
                self.slang(args, run=False)
                junk = bytes(0xA5 for _ in range(k["K_LOW_END"] - k["K_LOW"]))
                self.m.x1_load(k["K_LOW"], junk, len(junk))
                self.finish()
                self.assertIn(said, self.m.x1_console().decode("latin-1"))

    def test_a_drive_and_a_name_in_a_folder(self):
        """#INCLUDE A:PART.LIB from A:\\WORK: LSX's current folder of A:
        (the kernel's K_HOMECL: S_WALK)."""
        self.put("A/WORK/HELLO.SL", HELLO.replace("BEGIN", "BEGIN\n  #INCLUDE A:PART.LIB"))
        self.put("A/WORK/PART.LIB", 'PRINT("PART");\n')
        out = self.slang("HELLO", folder="WORK")
        self.assertIn("HELLO.COM:", out)

    def test_a_map_not_written_whole_is_removed(self):
        """The map's first write fails (26H: the map is written before the
        COM): no NAME.MAP stays, the COM is written, the warning said."""
        self.put("A/HELLO.SL", HELLO)
        self.slang("/M HELLO", run=False)
        self.m.x1_bdos_fail(0x26, 1, 1)
        self.finish()
        out = self.m.x1_console().decode("latin-1")
        self.m.x1_bdos_fail(0x26, 0, 0)
        self.assertIn("Warning: HELLO.MAP was not written.", out)
        self.assertIn("HELLO.COM:", out)
        self.assertFalse((self.disk / "A/HELLO.MAP").exists())


class Storage(CliCase):

    def test_the_pages_fit_320k(self):
        c = cli()
        self.assertEqual(c["kernel"]["EM_NPAGES"], 38)
        self.assertLessEqual(storage_bytes(), EMM_320K)
        self.assertEqual(c["report"]["storage"]["bytes"], storage_bytes())

    def test_312k_is_enough_and_nothing_past_it_is_used(self):
        """An EMM of just the storage's size: a compile that uses every kind
        of page (the text's 8, #INCLUDE, #ASM, the map); the EMM's port is
        never past it (the model's EMM would wrap)."""
        size = storage_bytes()
        self.emm(size)
        lines = ["// " + "x" * 70 for _ in range(820)]          # the text past 56K: its 8th page
        parts = [f'#INCLUDE PART{i}.LIB' for i in range(4)]
        for i in range(4):
            self.put(f"A/PART{i}.LIB", "// part\n" * 900 + f"SUB{i}() BEGIN PRINT({i}); END;\n")
        src = "\n".join(lines) + "\n" + "\n".join(parts) + "\n" + \
            "MAIN()\nBEGIN\n  SUB0(); SUB1(); SUB2(); SUB3();\n#ASM\n  JR FWD\nFWD:\n  NOP\n#END\nEND;\n"
        self.put("A/BIG.SL", src)
        self.assertGreater(len(crlf(src)), 7 * 0x2000)
        self.slang("/M BIG", run=False)
        self.run_to("D_LOAD")                       # (the start-up measured the EMM: from here)
        self.m.x1_emm_top_reset()
        self.finish()
        out = self.m.x1_console().decode("latin-1")
        self.assertIn("BIG.COM:", out)
        self.assertTrue((self.disk / "A/BIG.MAP").is_file())
        self.assertLessEqual(self.m.x1_emm_top(), size)
        self.assertGreater(self.m.x1_emm_top(), size - 0x2000)       # (the last page used: the test reaches it)

    def test_a_smaller_emm_is_refused(self):
        size = storage_bytes() - 0x2000
        self.emm(size, fill=0x5A)
        before = bytes(self.m.x1_emm_peek(a) for a in range(0, size, 97))
        self.put("A/HELLO.SL", HELLO)
        out = self.slang("HELLO")
        self.assertTrue(out.endswith("SLANG: the EMM is too small. SLANG needs an EMM of 312KB or more.\r\n"
                                     "(SLANGIDE runs on a hard disk without one.)\r\n"), out)
        self.assertEqual(bytes(self.m.x1_emm_peek(a) for a in range(0, size, 97)), before)
        self.assertFalse((self.disk / "A/HELLO.COM").exists())

    def test_no_emm(self):
        self.emm(0, header=False)
        self.put("A/HELLO.SL", HELLO)
        self.assertTrue(self.slang("HELLO").endswith("SLANG: no EMM. SLANG needs an EMM of 312KB or more.\r\n"
                                                     "(SLANGIDE runs on a hard disk without one.)\r\n"))

    def test_no_ram_disk_marks_at_a_64k(self):
        for size in (EMM_320K, 0x80000):
            self.emm(size)
            self.put("A/HELLO.SL", HELLO)
            self.slang("/M HELLO")
            self.assertEqual(self.emm_marks(size), [])

    def test_a_foreign_emm_is_asked_for(self):
        self.put("A/HELLO.SL", HELLO)
        self.emm(EMM_320K, header=False, fill=0x77)
        out = self.slang("HELLO", answer=b"n")
        self.assertIn("The compiler needs the EMM; what is in it now will be lost. Go on? (Y/N)", out)
        self.assertIn("SLANG: the EMM was left as it was.", out)
        self.assertEqual(self.m.x1_emm_peek(0), 0x77)
        out = self.slang("HELLO", answer=b"y")
        self.assertIn("HELLO.COM:", out)
        self.assertEqual(bytes(self.m.x1_emm_peek(i) for i in range(8)), HEADER)
        out = self.slang("HELLO")                      # (its header now: not asked)
        self.assertNotIn("Go on?", out)

    def test_a_ram_disk_left_in_the_emm_is_asked_for(self):
        self.put("A/HELLO.SL", HELLO)
        self.emm(EMM_320K, header=False)
        self.m.x1_emm_poke(0x10000, 0xEB)               # (E: was at 64K: LSX's EMM 1)
        out = self.slang("HELLO", answer=b"y")
        self.assertIn("The EMM holds a RAM disk (E:). Erase it for the compiler? (Y/N)", out)
        self.assertIn("HELLO.COM:", out)

    def test_e_as_a_ram_disk_is_refused(self):
        """E: a RAM disk (LSX's FORMAT E:): refused whatever room it has (a
        320KB EMM's E: never holds the pages), the EMM and E: untouched; the
        message says what to do."""
        self.put("A/HELLO.SL", HELLO)
        for size in (EMM_320K, 0x100000):
            with self.subTest(size=size):
                self.emm(size, header=False, fill=0x33)
                self.m.x1_edisk(1, 0x200)
                before = bytes(self.m.x1_emm_peek(a) for a in range(0, size, 101))
                out = self.slang("HELLO")
                self.assertTrue(out.endswith("SLANG: E: is a RAM disk on the EMM, so SLANG cannot use the EMM.\r\n"
                                             "Without E: (do not FORMAT E:), a 320KB EMM is enough.\r\n"), out)
                self.assertEqual(bytes(self.m.x1_emm_peek(a) for a in range(0, size, 101)), before)
                self.assertFalse((self.disk / "A/HELLO.COM").exists())


class Start(CliCase):

    def test_the_emm_s_pages_are_kept_from_the_last_run(self):
        """On the second run, every storage page in the EMM passes D_KEEP's
        check (the CRC of the entry's bytes, the rest of the page 0), so
        none is read from SLANG.DAT again (its RAM ones are); a page changed
        in the EMM fails it and is read again. Every run writes the same COM."""
        k = cli()["kernel"]
        self.put("A/HELLO.SL", HELLO)
        self.slang("HELLO")
        first = (self.disk / "A/HELLO.COM").read_bytes()
        self.assertEqual(self.m.x1_peek(k["D_KEPT"]), 0)
        self.slang("HELLO")
        self.assertEqual(self.m.x1_peek(k["D_KEPT"]), 14)            # (4 overlays, 7 SLB, 3 built libraries)
        self.assertEqual((self.disk / "A/HELLO.COM").read_bytes(), first)
        at = 0x2000 * (1 + list(self.storage_pages()).index(cli()["layout"]["PG_SLB0"])) + 100
        self.m.x1_emm_poke(at, self.m.x1_emm_peek(at) ^ 0xFF)
        self.slang("HELLO")
        self.assertEqual(self.m.x1_peek(k["D_KEPT"]), 13)
        self.assertEqual((self.disk / "A/HELLO.COM").read_bytes(), first)

    def storage_pages(self):
        k = cli()["kernel"]
        com = cli()["com"]
        at = k["EM_PAGES"] - 0x100
        return com[at:at + k["EM_NPAGES"]]

    def test_the_turbo_s_dma(self):
        """A turbo: the EMM by the DMA (S_DMAPROBE: the IDE's probe); a plain
        X1: by the CPU, the DMA's ports never touched. The same COM."""
        k = cli()["kernel"]
        self.put("A/HELLO.SL", HELLO)
        coms = []
        for turbo in (TURBO_CTC, 0):
            with self.subTest(turbo=turbo):
                self.emm(EMM_320K)
                (self.disk / "A/HELLO.COM").unlink(missing_ok=True)
                self.slang("HELLO", run=False)
                self.m.x1_turbo(turbo, 1 if turbo else 0, 0, 0)
                self.finish()
                self.assertEqual(self.m.x1_peek(k["EM_DMAON"]), 1 if turbo else 0)
                if not turbo:
                    self.assertEqual(self.m.x1_ctc0(6), 0)              # (no DMA port written)
                coms.append((self.disk / "A/HELLO.COM").read_bytes())
        self.assertEqual(coms[0], coms[1])


class CommandLine(CliCase):

    def test_usage(self):
        out = self.slang("")
        self.assertTrue(out.endswith("SLANG [/M] NAME[.SL]: NAME.COM from NAME.SL (/M: NAME.MAP too).\r\n"), out)

    def test_refused_names(self):
        for args, said in (("X.COM", "SLANG: the source must not be a .COM or .MAP file."),
                           ("X.MAP", "SLANG: the source must not be a .COM or .MAP file."),
                           ("LONGERNAME", "SLANG: not an 8.3 name: LONGERNAME.SL"),
                           ("/X HELLO", "SLANG [/M] NAME[.SL]"),
                           ("NOTHERE", "SLANG: the source is not there.")):
            with self.subTest(args):
                self.assertIn(said, self.slang(args))

    def test_no_slang_dat(self):
        (self.home / "SLANG.DAT").unlink()
        self.put("A/HELLO.SL", HELLO)
        self.assertIn("SLANG: SLANG.DAT is not in the current folder, \\SLANGIDE or the PATH.", self.slang("HELLO"))


    def test_a_file_read_named_name_com_is_not_written_over(self):
        self.put("A/HELLO.SL", HELLO.replace("BEGIN", "BEGIN\n  #INCLUDE SUB\\HELLO.COM"))
        self.put("A/SUB/HELLO.COM", 'PRINT("X");\n')
        out = self.slang("HELLO")
        self.assertIn("HELLO.COM was not written: the compile read a file of that name.", out)
        self.assertFalse((self.disk / "A/HELLO.COM").exists())

    def test_lsx_before_162_is_refused(self):
        self.lsx_version = 0x0161
        self.put("A/HELLO.SL", HELLO)
        self.assertIn("SLANG: needs LSX-Dodgers 1.62c or later for the X1.", self.slang("HELLO"))


class PathFolders(CliCase):
    """SLANG.DAT in LSX's PATH folders, after the current folder and
    \\SLANGIDE (PATH's string: the address at EFF2H, as LSX 1.62c-1.64 keep
    it). Each is a folder from the root of its drive."""

    def setUp(self):
        super().setUp()
        self.dat = (self.home / "SLANG.DAT").read_bytes()
        (self.home / "SLANG.DAT").unlink()
        self.put("A/WORK/HELLO.SL", HELLO)

    def only_at(self, at):
        for found in self.disk.rglob("SLANG.DAT"):
            found.unlink()
        if at:
            self.put(at, self.dat)
        (self.disk / "A/WORK/HELLO.COM").unlink(missing_ok=True)

    def dat_name(self):
        at = cli()["kernel"]["S_DATNAME"]
        name = bytes(self.m.x1_peek(at + i) for i in range(80))
        return name[:name.index(0)].decode("latin-1")

    def test_each_form_of_a_folder(self):
        for path, at, cwds, name in (
                ("B:\\LD", "B/LD/SLANG.DAT", (), "B:\\LD/SLANG.DAT"),
                ("A:\\X;;B:\\LD\\", "B/LD/SLANG.DAT", (), "B:\\LD\\SLANG.DAT"),  # (one not there, one empty)
                ("\\TOOLS", "A/TOOLS/SLANG.DAT", (), "A:\\TOOLS/SLANG.DAT"),       # the current drive
                ("TOOLS", "A/TOOLS/SLANG.DAT", (), "A:TOOLS/SLANG.DAT"),           # (from the root)
                ("C:\\;B:", "B/LD/SLANG.DAT", ((1, "LD"),), "B:SLANG.DAT"),         # B:'s current folder
                ("b:/ld/", "B/LD/SLANG.DAT", (), "b:/ld/SLANG.DAT"),
                ("A:B:\\X;" + "\\" + "Y" * 20 + ";B:\\LD", "B/LD/SLANG.DAT", (), "B:\\LD/SLANG.DAT")):  # not paths
            with self.subTest(path):
                self.only_at(at)
                out = self.slang("HELLO", folder="WORK", path=path, cwds=cwds)
                self.assertIn("HELLO.COM:", out)
                self.assertEqual(self.dat_name(), name)

    def test_the_current_folder_and_slangide_first(self):
        """A SLANG.DAT that is not one, on PATH: not looked at."""
        self.put("B/LD/SLANG.DAT", b"SLD1" + bytes(60))
        for at in ("A/WORK/SLANG.DAT", "A/SLANGIDE/SLANG.DAT"):
            with self.subTest(at):
                for found in self.disk.glob("A/*/SLANG.DAT"):
                    found.unlink()
                self.put(at, self.dat)
                self.assertIn("HELLO.COM:", self.slang("HELLO", folder="WORK", path="B:\\LD"))

    def test_none_on_the_path(self):
        for path in ("", "A:\\X;B:\\LD", ";;", "A:B:"):
            with self.subTest(path):
                self.only_at("C/LD/SLANG.DAT")
                self.assertIn("SLANG: SLANG.DAT is not in the current folder, \\SLANGIDE or the PATH.",
                              self.slang("HELLO", folder="WORK", path=path))

    def test_the_longest_path(self):
        """64 characters (LSX 1.64's most; 1.62c keeps 59): the last folder
        whole, nothing after it read."""
        path = "A:\\" + "X" * 55 + ";B:\\LD"
        self.assertEqual(len(path), 64)
        self.only_at("B/LD/SLANG.DAT")
        self.assertIn("HELLO.COM:", self.slang("HELLO", folder="WORK", path=path))

    def test_the_second_start_reads_the_dat_on_the_path(self):
        """FURUI starts the compiler again: its RAM parts from the DAT found
        on PATH (on a different drive from the source)."""
        self.only_at("B/LD/SLANG.DAT")
        self.put("A/WORK/FURUI.SL", (SAMPLES / "FURUI.SL").read_bytes())
        self.slang("FURUI", folder="WORK", path="B:\\LD", run=False)
        self.run_to("D_RAMAGAIN")
        self.finish()
        self.assertIn("FURUI.COM:", self.m.x1_console().decode("latin-1"))


class SameAsIde(CliRun, X1Compiler):
    """The IDE's ESC W and SLANG's COM (and map), on one disk and one EMM:
    each starts on the EMM the other left (the same header)."""

    def setUp(self):
        super().setUp()
        (self.home / "SLANG.DAT").write_bytes(cli()["dat"])

    def same(self, source, name="SOURCE.SL"):
        """NAME's text: the IDE's ESC W (NAME.COM, and its SOURCE.MAP), then
        SLANG /M NAME in the same folder: the same COM, and NAME.MAP the
        same as the IDE's map."""
        stem = name[:-3]
        for old in (f"{stem}.COM", f"{stem}.MAP", "SOURCE.MAP"):
            (self.home / old).unlink(missing_ok=True)        # (no "Overwrite?")
        status = self.compile(source, "W", name)
        self.assertIn(f"Wrote {stem}.COM", status, "\n".join(self.copy()))
        ide = (self.home / f"{stem}.COM").read_bytes()
        ide_map = (self.home / "SOURCE.MAP").read_bytes()
        (self.home / f"{stem}.COM").unlink()
        (self.home / "SOURCE.MAP").unlink()
        out = self.slang(f"/M {stem}", folder="SLANGIDE")
        self.assertIn(f"{stem}.COM:", out)
        self.assertNotIn("Go on?", out)
        self.assertEqual((self.home / f"{stem}.COM").read_bytes(), ide)
        self.assertEqual((self.home / f"{stem}.MAP").read_bytes(), ide_map)

    def test_hello(self):
        self.same(crlf(HELLO))

    def test_the_samples(self):
        """Every X1 sample, with the .LIB files the IDE goes with (SLANG's
        include/: the built libraries too) and the samples' data."""
        import libpack
        include = build.x1_include(libpack.runtime_dir())
        for lib in build.X1_SHIPPED:
            (self.home / lib).write_bytes((include / lib).read_bytes())
        names = sorted(p.name for p in SAMPLES.glob("*.SL"))
        for path in SAMPLES.iterdir():                  # (one includes another: STRINGS.SL)
            if path.suffix.upper() in (".SL", ".BIN", ".AKM", ".AKX", ".TXT"):
                (self.home / path.name).write_bytes(path.read_bytes())
        self.assertGreater(len(names), 10)
        for name in names:
            with self.subTest(name):
                if name in INCLUDED_ONLY:
                    out = self.slang(name[:-3], folder="SLANGIDE")
                    self.assertRegex(out, r"Compile failed: \d+ error\(s\)\.\r\n$")
                    continue
                self.same((SAMPLES / name).read_bytes(), name)

    def test_the_next_tests_sources(self):
        """The sources the X1 IDE's language tests compile
        (test_x1_language.py: the Next's tests' same_as_slangc sources)."""
        from x1 import test_x1_language as lang
        sources = lang.next_sources()
        sources += [(name, source, {n: d.encode("latin-1") for n, d in extra.items()})
                    for name, items in lang.MANUAL.items() for source, extra in items]
        done, next_only = 0, 0
        for name, source, extra in sources:
            if name in lang.NEXT_ONLY:
                next_only += 1
                continue
            with self.subTest(name):
                for n, data in extra.items():
                    (self.home / n).write_bytes(lang.crlf(data.decode("latin-1")))
                self.same(lang.crlf(source))
                done += 1
        self.assertEqual(done + next_only, len(sources))
        self.assertGreater(done, 70)

    def test_the_ide_starts_on_what_slang_left(self):
        self.same(crlf(HELLO))
        self.start()                                        # the IDE again: no question
        self.assertEqual(self.m.x1_violation(), 0)


CLOCK = 4_000_000                       # the X1's Z80, T-states a second
GAP_MAX = 0.35                          # seconds between two looks at BREAK, at most


def big_source():
    """100 functions and 100 globals in more than 30K of text (as the msx
    host's test: five pages of PG_TEXT)."""
    parts = [f"VAR G{i};\n" for i in range(100)]
    parts += [f"F{i}(X)\n{{\n  G{i} = X + {i};\n{(' ' * 70 + chr(10)) * 4}  RETURN G{i} * 2;\n}}\n" for i in range(100)]
    parts.append("MAIN()\nVAR S;\n{\n  S = 0;\n")
    parts += [f"  S = S + F{i}({i});\n" for i in range(0, 100, 7)]
    parts.append('  PRINT(S, /);\n}\n')
    return "".join(parts)


class Stop(CliCase):
    """SHIFT+BREAK held stops a compile: the compiler runs with interrupts off,
    so X_SPIN (host/chost_text.inc) reads 1A01H bit 0 before each block it
    reads in, and C_FLOATOP before each FLOAT operation; then the kernel's
    K_STOPPED, which throws away the keys LSX took and ends with LSX's warm
    boot without a word (LSX's own BREAK would cut one short: CSCP). Neither
    output file is open then."""

    # the compiler's labels in an overlay (OVL_BASE): the one in place then
    OVERLAYS = {"C_PROGRAM": "PG_COMP1", "C_LINK": "PG_COMP2", "C_MAP": "PG_COMP2"}

    def setUp(self):
        super().setUp()
        import ctypes
        self.m.x1_break_from.argtypes = [ctypes.c_ulonglong]
        self.m.x1_watch_cycles.argtypes = [ctypes.c_void_p]
        self.csym = build.symbols(BUILD / "COMP.sym")
        # one run first: the EMM has SLANG.DAT's pages from then on (D_KEEP),
        # so every run a test compares starts the same way, with the pages
        # kept (the clock counts of separate runs line up)
        self.put("A/WARM.SL", HELLO)
        self.slang("WARM")

    def watched(self):
        import ctypes
        n = self.m.x1_watch_n()
        out = (ctypes.c_ulonglong * max(n, 1))()
        self.m.x1_watch_cycles(out)
        return list(out[:n])

    def times(self, args, label):
        """SLANG args to its end -> the clock counts at which it reached label."""
        self.slang(args, run=False)
        self.m.x1_watch(self.csym[label])
        if label in self.OVERLAYS:
            self.m.x1_watch_if(self.csym["CV_OVL"], cli()["layout"][self.OVERLAYS[label]])
        self.finish()
        return self.watched()

    def stopped(self, args, at):
        """SLANG args with SHIFT+BREAK held from `at` -> (what it said, the
        clock count of the stop)."""
        self.slang(args, run=False)
        self.m.x1_break_from(at)
        self.m.x1_watch(cli()["kernel"]["K_STOPPED"])
        self.finish()
        stops = self.watched()
        out = self.m.x1_console().decode("latin-1")
        self.assertEqual(len(stops), 1, out)
        return out, stops[0]

    def test_stops_in_each_stage(self):
        # the middle of each stage of SLANG /M BIG: the prescan, the code,
        # the link, the map's text (before NAME.MAP is opened)
        self.put("A/BIG.SL", big_source())
        marks = [self.times("/M BIG", label)[0] for label in ("C_MAIN", "C_PROGRAM", "C_LINK", "C_MAP")]
        marks.append(self.times("/M BIG", "X_MAPWRITE")[0])
        self.assertEqual(marks, sorted(set(marks)), "the stages in their order")
        for first, after in zip(marks, marks[1:]):
            at = (first + after) // 2
            with self.subTest(at=at):
                for name in ("BIG.COM", "BIG.MAP"):
                    (self.disk / "A" / name).unlink(missing_ok=True)
                out, stop = self.stopped("/M BIG", at)
                self.assertTrue(out.endswith("SLANG compiler\r\n"), out)                 # (nothing said)
                self.assertLessEqual(stop - at, GAP_MAX * CLOCK)
                self.assertFalse((self.disk / "A/BIG.COM").exists())
                self.assertFalse((self.disk / "A/BIG.MAP").exists())
                self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8))[:3], b"\xC3\x03\xEE")   # page 0 back

    def test_not_stopped_without_its_look(self):
        """The control: with X_SPIN and the kernel's C_LOOK made a RET (after
        SLANG.DAT is read), the same BREAK does not stop the compile."""
        self.put("A/BIG.SL", big_source())
        at = self.times("/M BIG", "C_PROGRAM")[0]
        self.slang("/M BIG", run=False)
        self.run_to("K_RUNCOMP_FIRST")
        self.m.x1_poke(self.csym["X_SPIN"], 0xC9)
        self.m.x1_poke(cli()["kernel"]["C_LOOK"], 0xC9)
        self.m.x1_break_from(at)
        self.finish()
        self.assertIn("BIG.COM:", self.m.x1_console().decode("latin-1"))

    def test_the_longest_gap_between_looks(self):
        """From the first look to the last (the start-up reads SLANG.DAT
        before; the COM is written after): never more than GAP_MAX, for a
        long source with its map, the samples (the built libraries, FLOAT,
        #ASM) and the X1 IDE's language tests' sources. The looks: X_SPIN
        (before a block, a FLOAT operation, each 256th byte put out) and the
        kernel's C_LOOK (before the compiler's K_FREAD, K_SREAD, K_SWRITE,
        K_SMAP)."""
        import libpack
        from x1 import test_x1_language as lang
        include = build.x1_include(libpack.runtime_dir())
        for lib in build.X1_SHIPPED:
            (self.disk / "A" / lib).write_bytes((include / lib).read_bytes())
        for path in SAMPLES.iterdir():
            if path.suffix.upper() in (".SL", ".BIN", ".AKM", ".AKX", ".TXT"):
                (self.disk / "A" / path.name).write_bytes(path.read_bytes())
        self.put("A/BIG.SL", big_source())
        runs = [("/M BIG", "BIG")] + [(p.stem, p.stem) for p in sorted(SAMPLES.glob("*.SL"))
                                      if p.name not in INCLUDED_ONLY]
        for name, source, extra in lang.next_sources()[::5]:       # (a fifth of them: the time)
            if name not in lang.NEXT_ONLY:
                n = f"L{len(runs):03d}"
                self.put(f"A/{n}.SL", lang.crlf(source))
                for f, data in extra.items():
                    (self.disk / "A" / f).write_bytes(lang.crlf(data.decode("latin-1")))
                runs.append((n, n))
        longest = (0, None)
        for args, stem in runs:
            self.slang(args, run=False)
            self.m.x1_watch(self.csym["X_SPIN"])
            self.m.x1_watch_also(cli()["kernel"]["C_LOOK"])       # (the kernel's look: files, the storage)
            self.finish()
            looks = self.watched()
            gap = max((b - a for a, b in zip(looks, looks[1:])), default=0)
            longest = max(longest, (gap, stem))
        print(f"\n[x1cli] the longest gap between looks at BREAK: {longest[0] / CLOCK * 1000:.0f} ms ({longest[1]})")
        self.assertLessEqual(longest[0], GAP_MAX * CLOCK)

    def test_a_stop_leaves_the_last_outputs(self):
        # NAME.COM and NAME.MAP of a compile before: neither is opened by the
        # one stopped
        self.put("A/HELLO.SL", HELLO)
        at = self.times("/M HELLO", "C_PROGRAM")[0]
        (self.disk / "A/HELLO.COM").write_bytes(b"\xC9 an older COM")
        (self.disk / "A/HELLO.MAP").write_bytes(b"an older map\r\n")
        out, _ = self.stopped("/M HELLO", at)
        self.assertTrue(out.endswith("SLANG compiler\r\n"), out)
        self.assertEqual((self.disk / "A/HELLO.COM").read_bytes(), b"\xC9 an older COM")
        self.assertEqual((self.disk / "A/HELLO.MAP").read_bytes(), b"an older map\r\n")

    def test_no_look_once_the_map_is_written(self):
        # NAME.MAP is written in one go (X_MAPWRITE reads no block), NAME.COM
        # by the kernel after the compiler: X_SPIN is not called after the
        # map's file is opened
        self.put("A/BIG.SL", big_source())
        looks = self.times("/M BIG", "X_SPIN")
        writing = self.times("/M BIG", "X_MAPWRITE")[0]
        self.assertGreater(len(looks), 300)
        self.assertEqual([t for t in looks if t >= writing], [])

    def test_the_keys_lsx_took_are_thrown_away(self):
        """Keys LSX took while BREAK was held (a ^C with CTRL+C too) are not
        left for its prompt: K_STOPPED reads them away (06H) before the end."""
        self.put("A/HELLO.SL", HELLO)
        at = self.times("HELLO", "C_PROGRAM")[0]
        self.slang("HELLO", run=False)
        self.m.x1_break_from(at)
        self.run_to("K_STOPPED")
        self.m.x1_typeahead(b"\x03ab")
        self.finish()
        self.assertEqual(self.m.x1_typeahead_left(), 0)
        self.assertTrue(self.m.x1_console().decode("latin-1").endswith("SLANG compiler\r\n"))

    def test_lsx_warm_boot_while_the_map_is_written(self):
        """LSX's warm boot (a disk it could not write: its "Error!") at the
        map's second write: K_WBOOT removes the map half written, writes no
        COM, and puts back page 0 before LSX's own warm boot."""
        self.put("A/BIG.SL", big_source())
        self.slang("/M BIG", run=False)
        self.m.x1_bdos_wboot(0x26, 2, 1)
        self.finish()
        self.m.x1_bdos_wboot(0x26, 0, 0)
        self.assertFalse((self.disk / "A/BIG.MAP").exists())
        self.assertFalse((self.disk / "A/BIG.COM").exists())
        self.assertEqual(bytes(self.m.x1_peek(a) for a in range(3)), b"\xC3\x03\xEE")
