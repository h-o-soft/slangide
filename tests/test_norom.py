"""CONST __NOROM = 1: the runtime without the ROM (slang #279, zxn.env norom),
and CONST __LOWRAM = page: RAM at 0000H-3FFFH (slang #280, zxn.env lowram).

The source's CONST __NOROM = 1 makes the linker read the pieces X of the
SLB's pairs (PRT, GETC) from the records of X__NOROM, in X's place
(tools/libpack.py variant_pairs, src/common/compiler/LINK.ASM C_VARIANT). The
model's ROM is HALT bytes: no font at 3D00H and no key scan, so the ROM
versions draw nothing and cannot read a key.
"""
import sys
import unittest

from harness import KEYS, ROOT, setup
from test_nex import NexBase, source
from test_compiler import CompilerMachine, errors, parse_map

sys.path.insert(0, str(ROOT / "tools"))
from font import font_bytes  # noqa: E402

FONT = font_bytes()
CAPS, SYM = (0, 0), (7, 1)
HI = "CONST __NOROM = 1;\nMAIN() BEGIN PRINT(\"HI\", /); END;\n"


def glyph(ch):
    return FONT[8 * ord(ch): 8 * ord(ch) + 8]


def setUpModule():
    setup()


class NoRom(CompilerMachine):
    def screen_cell(self, column):
        """The 8 pixel rows of character cell (0, column) of the last run."""
        kept = self.phys_bytes(self.pages()[self.lay["PG_USCREEN"]], 0, 0x1B00)
        return bytes(kept[0x100 * row + column] for row in range(8))

    def test_print_draws_the_font(self):
        run = self.compile_run(HI)
        self.assertEqual(run.text, "HI\r")
        self.assertEqual((self.screen_cell(0), self.screen_cell(1)), (glyph("H"), glyph("I")))
        # PRT in its own place, with the code and the calls of PRT__NOROM
        self.assertIn("PRT", run.map["P"])
        self.assertIn("ZXN_FONT", run.map["P"])
        self.assertNotIn("PRT__NOROM", run.map["P"])
        self.assertNotIn("GETLOCADR", run.map["P"])

    def test_same_as_slangc(self):
        # PSTR, PCHR (JR PRT) and P10 into the new PRT
        self.same_as_slangc("CONST __NOROM = 1;\nMAIN() BEGIN PRINT(\"A\", 42, CHR$(66), \"^`\", /); END;\n")

    def test_rom_version_without_the_const(self):
        for head in ("", "CONST __NOROM = 0;\n"):
            run = self.compile_run(head + "MAIN() BEGIN PRINT(\"HI\", /); END;\n")
            self.assertEqual(run.text, "HI\r")
            self.assertNotIn("ZXN_FONT", run.map["P"], head)
            self.assertIn("GETLOCADR", run.map["P"], head)
            self.assertNotEqual(self.screen_cell(0), glyph("H"), head)

    def test_inkey(self):
        text = "CONST __NOROM = 1;\nMAIN() BEGIN PRINT(INKEY(0), /); END;\n"
        for keys, value in (((), 0), ((KEYS["A"],), 97), ((CAPS, KEYS["A"]), 65),
                            ((SYM, KEYS["P"]), 34), ((CAPS, KEYS["5"]), 8)):
            self.power_on()
            self.assertEqual(self.compile_run(text, keys).text, f"{value}\r", keys)

    def test_the_ides_start_in_the_ide(self):
        # SLANGINIT__NOROM is left out of the SLB: the IDE's SLANGINIT (its IM 2)
        plain = self.compile_run("MAIN() BEGIN PRINT(\"HI\", /); END;\n")
        self.power_on()
        norom = self.compile_run(HI)
        self.assertEqual(norom.map["P"]["SLANGINIT"][1], plain.map["P"]["SLANGINIT"][1])
        self.assertNotIn("ZXN_NOROM_ISR", norom.map["P"])
        self.assertIn("Last run: END", self.text())

    def test_whole_floats(self):
        # CONST X = 1.0 is the integer 1 (as slangc)
        for value, norom in (("1.0", True), ("0.0", False)):
            self.power_on()
            run = self.compile_run(f"CONST __NOROM = {value};\nMAIN() BEGIN PRINT(\"HI\", /); END;\n")
            self.assertEqual("ZXN_FONT" in run.map["P"], norom, value)

    def test_must_be_0_or_1(self):
        for value in ("2", "-1", "$100", "0.5", "-0.5"):
            self.power_on()
            run = self.compile_run(f"VAR A;\n\nCONST __NOROM = {value};\nMAIN() BEGIN END;\n")
            self.assertFalse(run.compiled)
            self.assertEqual(errors(run), [(3, "CONST __NOROM must be 0 or 1")], value)

    def test_must_be_a_plain_const(self):
        # an #ASM EQU behind the CONST (an alias the prescan cannot read) or
        # a VAR: not taken as absent (slangc takes only a plain CONST)
        for text in ("#ASM\nFLAG EQU 1\n#END\nCONST __NOROM = FLAG;\n",
                     "#ASM\nFLAG EQU 2\n#END\nCONST __NOROM = FLAG;\n",
                     "\n\n\nVAR __NOROM;\n"):
            self.power_on()
            run = self.compile_run(text + "MAIN() BEGIN END;\n")
            self.assertFalse(run.compiled, text)
            self.assertEqual(errors(run), [(4, "CONST __NOROM must be 0 or 1")], text)


LOWRAM = (b"//#PAGE 40 D.BIN\r\nCONST __NOROM = 1;\r\nCONST __LOWRAM = 40;\r\n"
          b"ARRAY BYTE M[16367]:$0010;\r\nVAR F, W;\r\n"
          + source(b'  MEM[$C000] = M[0]; MEM[$C001] = M[1];\r\n'
                   b'  M[16366] = 7;\r\n'
                   b'  F = FOPEN("R.DAT", $0E); FWRITE(F, "ABCDEF", 6); FCLOSE(F);\r\n'
                   b'  F = FOPEN("R.DAT", 1); FREAD(F, &W, 2); FCLOSE(F);\r\n'
                   b'  MEMW[$C002] = W; MEM[$C004] = M[16366];'))
DATA = bytes(16) + b"\x11\x22"                    # the first 16 bytes kept free
RESULT = b"\x11\x22AB\x07"


class LowRam(NexBase):
    """The data of //#PAGE 40 at 0010H, the file functions through RAM's
    0008H and the wrapper (the model checks MMU0-3 at every RST $08)."""

    def phys(self, page, offset, n):
        return bytes(self.m.nx_phys(page, offset + i) for i in range(n))

    def check_pages(self, rst8):
        self.assertEqual(self.phys(40, 0x10, 2), b"\x11\x22")
        self.assertEqual(self.phys(41, 0x1FFE, 1), b"\x07")          # M[16366] = 3FFEH
        self.assertEqual(self.phys(40, 8, 3), b"\xC3" + rst8.to_bytes(2, "little"))
        self.assertEqual((self.root / "R.DAT").read_bytes(), b"ABCDEF")

    def test_in_the_ide(self):
        (self.root / "D.BIN").write_bytes(DATA)
        self.start(LOWRAM)
        self.m.nx_set_nextreg(0xB9, 0x5A)             # not NextZXOS 2.10's 0: is it restored?
        self.run_text()
        self.assertIn("Run ended: END", self.screen()[23])
        self.assertEqual(bytes(self.m.nx_phys(self.pages()[self.lay["PG_U6"]], i) for i in range(5)), RESULT)
        rst8 = parse_map((self.root / "SOURCE.MAP").read_bytes().decode("latin-1"))["P"]["ZXN_LOWRAM_RST8"][0]
        self.check_pages(rst8)
        self.assertEqual([self.m.nx_nextreg(r) for r in (0x50, 0x51, 0xB9)], [255, 255, 0x5A])

    def test_nex(self):
        (self.root / "D.BIN").write_bytes(DATA)
        self.assertIn("Wrote", self.write(LOWRAM, "LOWRAM.SL"))
        rst8 = parse_map((self.root / "SOURCE.MAP").read_bytes().decode("latin-1"))["P"]["ZXN_LOWRAM_RST8"][0]
        self.boot_nex(self.nex("LOWRAM.NEX"))
        self.assertEqual(self.phys(0, 0, 5), RESULT)
        self.check_pages(rst8)
        # IM 2 (IM 1 would run 0038H, now RAM): the IDE's table and EI / RETI
        self.assertEqual(self.phys(1, 0x1DFD, 3) + self.phys(1, 0x1E00, 1) + self.phys(1, 0x1F00, 1),
                         b"\xFB\xED\x4D\xFD\xFD")


class LowRamErrors(CompilerMachine):
    def test_values(self):
        for head, error in (("CONST __LOWRAM = 40;\n", "CONST __LOWRAM needs CONST __NOROM = 1"),
                            *((f"CONST __NOROM = 1;\nCONST __LOWRAM = {v};\n",
                               "CONST __LOWRAM must be 0 or a page from 30 to 54 (184 with __RAM2MB)")
                              for v in ("29", "55", "184", "17", "-1", "$100", "0.5")),
                            ("CONST __NOROM = 1;\nVAR __LOWRAM;\n",
                             "CONST __LOWRAM must be 0 or a page from 30 to 54 (184 with __RAM2MB)")):
            self.power_on()
            run = self.compile_run(head + "MAIN() BEGIN END;\n")
            self.assertFalse(run.compiled, head)
            line = head.count("\n")
            self.assertEqual(errors(run), [(line, error)], head)

    def test_zero_and_the_last_page(self):
        plain = self.compile_run("CONST __NOROM = 1;\nMAIN() BEGIN END;\n")
        self.power_on()
        zero = self.compile_run("CONST __NOROM = 1;\nCONST __LOWRAM = 0;\nMAIN() BEGIN END;\n")
        self.assertEqual(zero.map["P"]["SLANGINIT"], plain.map["P"]["SLANGINIT"])
        self.assertNotIn("__LOWRAMON", zero.map["P"])
        self.power_on()
        last = self.compile_run("CONST __NOROM = 1;\nCONST __LOWRAM = 54;\nARRAY BYTE M[1]:$3FFE;\n"
                                "MAIN() BEGIN M[0] = 9; M[1] = 8; PRINT(M[0] + M[1], /); END;\n")
        self.assertEqual(last.text, "17\r")
        self.assertEqual((self.m.nx_phys(55, 0x1FFE), self.m.nx_phys(55, 0x1FFF)), (9, 8))
        self.assertIn("__LOWRAMON", last.map["P"])


class NoRomNex(NexBase):
    def test_nex(self):
        text = source(b'  PRINT("HI", /);', b"CONST __NOROM = 1;\r\n")
        self.assertIn("Wrote", self.write(text))
        self.boot_nex(self.nex())                     # SLANGINIT__NEX: IM 1, the IDE's screen
        cells = [bytes(self.m.nx_phys(10, 0x100 * row + column) for row in range(8)) for column in (0, 1)]
        self.assertEqual(cells, [glyph("H"), glyph("I")])


if __name__ == "__main__":
    unittest.main()
