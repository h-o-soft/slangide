"""EXTEND W writes a stand-alone NEX (docs/nex.md, tests NA1-NA10).

A written NEX is run here the way the NextZXOS loader starts one: banks 2
and 0 at 8000H and C000H (8K pages 4, 5 and 0, 1), the host map, SP and PC
from the header. The model's ROM has no IM 1 handler, so frames are off.
"""
import struct
import unittest

from harness import setup
from test_editor import STEPS, Editor


def setUpModule():
    setup()


def source(body, head=b""):
    return head + b"MAIN()\r\nBEGIN\r\n" + body + b"\r\nEND;\r\n"


HELLO = source(b'  MEM[$C000] = 42; PRINT("HELLO", /);')


class NexBase(Editor):
    """Writing a NEX with EXTEND W and starting it (no tests here)."""

    def write(self, text, name="HELLO.SL", answer=None):
        self.start(text, name)
        self.cmd("W")
        if answer is not None:
            self.wait_editor(STEPS)
            self.ed_keys(answer)
        return self.message()

    def nex(self, name="HELLO.NEX"):
        return (self.root / name).read_bytes()

    def boot_nex(self, data, run=True):
        """Start DATA as the NEX loader would; run to its end (the soft reset),
        or only load it (run=False)."""
        banks = [b for b in (5, 2, 0, 1, 3, 4, 6, 7) + tuple(range(8, 112)) if data[18 + b]]
        self.assertEqual(banks[:2], [2, 0])
        self.assertEqual(len(data), 512 + 16384 * len(banks))
        for i, bank in enumerate(banks):
            chunk = data[512 + i * 16384:512 + (i + 1) * 16384]
            for offset, byte in enumerate(chunk):
                self.m.nx_phys_poke(bank * 2 + offset // 8192, offset % 8192, byte)
        for slot, page in enumerate((255, 255, 10, 11, 4, 5, 0, 1)):
            self.m.nx_set_mmu(slot, page)
        sp, pc = struct.unpack_from("<HH", data, 12)
        self.m.nx_set_sp(sp)
        self.m.nx_set_pc(pc)
        self.m.nx_set_im(1)                      # as NextZXOS starts a NEX
        self.m.nx_natural_frames(0)
        self.m.nx_standalone()
        if run:
            self.assertEqual(self.m.nx_run(50_000_000, 1), 2, "a soft reset at the end")


class Nex(NexBase):
    def test_hello(self):
        # NA1, NA2
        self.assertEqual(self.write(HELLO), "Wrote HELLO.NEX (2 banks of 16K).")
        data = self.nex()
        self.assertEqual(len(data), 33280)
        self.assertEqual(data[:8], b"NextV1.2")
        self.assertEqual((data[8], data[9]), (0, 2))
        self.assertEqual(struct.unpack_from("<HH", data, 12), (0xE000, 0x8000))
        self.assertEqual([b for b in range(112) if data[18 + b]], [0, 2])
        self.assertEqual(data[512:515], b"\xC3" + data[513:515])     # JP SLANGINIT
        self.assertEqual(data[512 + 16384 + 0x3D00:], bytes(0x300), "nothing at FD00H-FFFFH")
        self.boot_nex(data)
        self.assertEqual(self.m.nx_phys(0, 0), 42)
        self.assertEqual(self.m.nx_reg(1), 0xE000, "SP back at __STACKTOP")
        self.assertEqual(self.m.nx_nextreg(0x53), 11, "the IDE's kernel is not mapped")
        self.assertEqual(bytes(self.m.nx_phys(1, 0x1D00 + i) for i in range(0x300)), bytes(0x300))
        # the screen as in the IDE's runs: the ULA on, the tilemap off, black on white
        self.assertEqual([self.m.nx_nextreg(r) for r in (0x6B, 0x68, 0x8C)], [0, 0, 0])
        self.assertEqual((self.m.nx_latch(0), self.m.nx_latch(1)), (0, 0), "7FFD and 1FFD as EXTEND Q leaves them")
        self.assertEqual(self.m.nx_phys(10, 0x1AFF), 0x38)

    def test_files_and_stop(self):
        # NA3, NA4: the zxn file functions (not the IDE's wrappers); STOP stops
        (self.root / "DATA.BIN").write_bytes(b"\x07")
        text = source(b'  VAR H; H = FOPEN("DATA.BIN", 1); FREAD(H, $C001, 1); FCLOSE(H);'
                      b' MEM[$C000] = 1; STOP(); MEM[$C000] = 2;')
        self.assertIn("Wrote", self.write(text))
        self.boot_nex(self.nex())
        self.assertEqual((self.m.nx_phys(0, 0), self.m.nx_phys(0, 1)), (1, 7))
        self.assertEqual(self.m.nx_open_handles(), 1, "the NEX's file closed (the IDE's NEX stays open)")

    def test_file_functions_write_and_seek(self):
        # the zxn FOPEN ... without their EXX (slang #273; lib/zxn_ide.asm had
        # its own FOPEN__NEX ... for a while)
        from test_language import FILES_SOURCE
        text = FILES_SOURCE + "  MEM[$C000] = C1; MEM[$C001] = C2; MEM[$C002] = C3; MEMW[$C003] = W; MEMW[$C005] = X;\nEND;\n"
        self.assertIn("Wrote", self.write(text.replace("\n", "\r\n").encode("latin-1")))
        self.boot_nex(self.nex())
        self.assertEqual([self.m.nx_phys(0, i) for i in range(7)], [1, 0, 0, 0x44, 0x45, 7, 0])
        self.assertEqual((self.root / "R.DAT").read_bytes(), b"ABCDEF")

    def test_ram2mb_stack_and_org(self):
        # NA5
        text = source(b"  MEM[$9100] = 5;", b"CONST __RAM2MB = 1;\r\nCONST __STACKTOP = $C000;\r\nORG $9000;\r\n")
        self.assertIn("Wrote", self.write(text))
        data = self.nex()
        self.assertEqual(data[8], 1)
        self.assertEqual(struct.unpack_from("<HH", data, 12), (0xC000, 0x9000))
        self.boot_nex(data)
        self.assertEqual(self.m.nx_reg(1), 0xC000)
        self.assertEqual(self.m.nx_phys(4, 0x1100), 5)

    def test_no_name(self):
        # NA6
        self.start(HELLO)
        self.wait_editor()                                  # SOURCE.SL opened
        edit1 = self.pages()[self.lay["PG_EDIT1"]]
        self.m.nx_phys_poke(edit1, self.syms["EDITOR"]["E_NAME"] - 0xA000, 0)   # as after EXTEND L's fallback
        self.cmd("W")
        self.assertIn("Save the text with a name first", self.message())
        self.assertFalse((self.root / "SOURCE.NEX").exists())

    def test_overwrite_is_asked(self):
        # NA7
        (self.root / "HELLO.NEX").write_bytes(b"OLD")
        self.assertIn("Overwrite HELLO.NEX (Y/N)?", self.write(HELLO, answer=None))
        self.ed_keys("N")
        self.assertEqual(self.nex(), b"OLD")
        self.cmd("W")
        self.wait_editor(STEPS)
        self.ed_keys("Y")
        self.assertIn("Wrote HELLO.NEX", self.message())
        self.assertEqual(len(self.nex()), 33280)

    def test_failures_keep_the_old_nex(self):
        # NA8: the safe steps; the old NEX is kept byte for byte
        # (hook, nth, mode, times): making the work file (all 10 names), a
        # short F_WRITE of the header / of a page, F_SYNC, putting the old
        # NEX aside (all 10 names), the work file taking the name
        for hook, nth, mode, times in ((0x9A, 2, 0, 10), (0x9E, 1, 1, 1), (0x9E, 2, 1, 1), (0x9C, 1, 0, 1),
                                       (0xB0, 1, 0, 10), (0xB0, 2, 0, 1)):
            with self.subTest(hook=hex(hook), nth=nth):
                self.power_on()
                for p in self.root.glob("HELLO.*"):
                    p.unlink()
                (self.root / "HELLO.NEX").write_bytes(b"OLD NEX")
                self.start(HELLO, "HELLO.SL")
                self.cmd("W")
                self.assertEqual(self.run_editor_to(self.syms["EDITOR"]["E_WRITENEX"], STEPS), 3)
                self.m.nx_fail_hook_n(hook, nth, mode, times)
                self.wait_editor(STEPS)
                self.ed_keys("Y")
                self.assertIn("Writing HELLO.NEX failed", self.message())
                self.assertEqual(self.nex(), b"OLD NEX")
                self.assertEqual([p.name for p in self.root.iterdir() if p.name.startswith("~SL")], [])
                self.assertEqual((self.root / "HELLO.SL").read_bytes(), HELLO)

    def test_names_that_would_be_the_file(self):
        # X.NEX is refused; X.TMP / X.BAK are fine (the work files are ~SL*)
        self.assertIn("would be the file itself", self.write(HELLO, "X.NEX"))
        self.assertEqual((self.root / "X.NEX").read_bytes(), HELLO)
        for name in ("X.TMP", "X.BAK"):
            with self.subTest(name=name):
                self.power_on()
                (self.root / "X.NEX").unlink(missing_ok=True)
                self.assertIn("Wrote X.NEX", self.write(HELLO, name))
                self.assertEqual((self.root / name).read_bytes(), HELLO)

    def test_all_work_names_taken(self):
        # ~SLC0..9.TMP all there: nothing is written, all kept
        mine = {f"~SLC{d}.TMP": f"MINE {d}".encode() for d in range(10)}
        for name, data in mine.items():
            (self.root / name).write_bytes(data)
        self.assertIn("Writing HELLO.NEX failed", self.write(HELLO))
        self.assertFalse((self.root / "HELLO.NEX").exists())
        for name, data in mine.items():
            self.assertEqual((self.root / name).read_bytes(), data, name)

    def test_errors_write_nothing(self):
        # NA9
        self.start(source(b"  X = 1;"), "BAD.SL")
        self.cmd("W")
        self.wait_key(STEPS)                                    # the error list
        self.press(" ")
        self.wait_editor(STEPS)
        self.assertFalse((self.root / "BAD.NEX").exists())

    def test_run_after_w(self):
        # NA10: R links for the IDE again
        self.assertIn("Wrote", self.write(HELLO))
        self.run_text()
        self.assertIn("Run ended: END", self.screen()[23])


if __name__ == "__main__":
    unittest.main()
