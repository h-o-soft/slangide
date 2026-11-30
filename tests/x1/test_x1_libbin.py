"""x1 host: built libraries (docs/libbin.md). SLANGIDE.DAT
carries TILELIB, SPRLIB, CHIPLIB and UILIB assembled on the PC
(tools/libbin.py); an #INCLUDE of one of them, as built, puts the machine
code in place of assembling its #ASM, with the same bytes."""
from pathlib import Path
import re
import struct
import unittest

from harness import SLANG_HOME
from x1.harness_x1 import BUILD, setup
from x1.test_x1_compiler import COMPILE_STEPS, X1Compiler
import build

import libpack
try:                                    # (where the build took them)
    INCLUDE = build.x1_include(libpack.runtime_dir())
except SystemExit:
    INCLUDE = SLANG_HOME / "include"
EXAMPLES = SLANG_HOME / "examples"


def setUpModule():
    setup()
    if not (INCLUDE / "TILELIB.LIB").is_file():
        raise unittest.SkipTest("SLANG's include/ not found")


class Libraries(X1Compiler):

    def sample(self, program, changed=None):
        """The program's folder and include/*.LIB in the IDE's folder (as on
        the machine); changed: {name: bytes} put over them."""
        for path in list(self.home.iterdir()):
            if path.is_file() and path.name not in ("SLANGIDE.COM", "SLANGIDE.DAT"):
                path.unlink()
        for path in list(program.parent.iterdir()) + list(INCLUDE.iterdir()):
            if path.is_file() and len(path.name.split(".")[0]) <= 8:
                (self.home / path.name.upper()).write_bytes(path.read_bytes())
        for name, data in (changed or {}).items():
            (self.home / name).write_bytes(data)
        return program.read_bytes()

    def com(self, program, changed=None):
        """ESC W of the program -> (the status line, the COM's bytes or None)."""
        source = self.sample(program, changed)
        line = self.compile(source, "W")
        com = self.home / "SOURCE.COM"
        return line, (com.read_bytes() if com.exists() else None)

    def outcome(self, key="C", again=False):
        """EXTEND key of SOURCE.SL (in the folder; again: the IDE as it is,
        not started anew) -> (IDE_RESULT, the built libraries this compile
        took, the compiler's screen); back in the editor."""
        csym = build.symbols(BUILD / "COMP.sym")
        if not again:
            self.start((self.home / "SOURCE.SL").read_bytes())
        self.cmd(key)
        self.m.x1_break_at(csym["C_RESULT"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3, "no result")
        self.m.x1_break_at(65536)
        result = self.m.x1_reg(2) >> 8
        taken = self.m.x1_peek(csym["X_LIBANY"])
        if result == 2:                                     # "Press a key."
            self.to_key_wait(COMPILE_STEPS)
            screen = self.copy()
            self.key(ord(" "))
        else:
            screen = self.copy()
        self.wait_editor(COMPILE_STEPS)
        return result, taken, screen

    def program(self, text, files=None):
        """SOURCE.SL (and files) with include/*.LIB in the IDE's folder."""
        self.sample(EXAMPLES / "tile" / "TILETEST.SL", files)
        (self.home / "SOURCE.SL").write_bytes(text.replace("\n", "\r\n").encode("latin-1"))

    def changed(self, name):
        """name's .LIB with one byte of a comment changed: the same length."""
        text = (INCLUDE / name).read_bytes()
        at = text.index(b"///") + 3
        return text[:at] + (b"x" if text[at:at + 1] != b"x" else b"y") + text[at + 1:]



class BuiltLibraries(Libraries):
    """The build's bundle: the four libraries."""

    def test_the_shipped_ones(self):
        """The .LIB files the release takes beside a built SLANGIDE.DAT
        (x1_shipped with the DAT's bundle): include/'s, the very ones the
        DAT's built libraries were made from (an #INCLUDE of each built one
        takes the built code: the tests here). The build writes no LIB/."""
        dat = (BUILD / "SLANGIDE.DAT").read_bytes()
        shipped = build.x1_shipped(build.x1_dat_libraries(dat), INCLUDE)
        self.assertEqual(sorted(shipped), sorted(build.X1_SHIPPED))
        for name in build.X1_SHIPPED:
            self.assertEqual(shipped[name], (INCLUDE / name).read_bytes(), name)
        lay = build.layout("x1")
        other = build.make_dat([(lay["PG_EDIT0"], 0, b"x")], build.version())
        with self.assertRaises(ValueError):
            build.x1_dat_libraries(other)

    def test_the_same_bytes_as_from_the_source(self):
        # the .LIB with a byte changed in a comment (the same length, another
        # CRC) is assembled from its source: the same COM
        for program, lib in (("tile/TILETEST.SL", "TILELIB.LIB"), ("spr/SPRTEST.SL", "SPRLIB.LIB"),
                             ("ui/UITEST.SL", "UILIB.LIB")):
            with self.subTest(program):
                (self.home / "SOURCE.COM").unlink(missing_ok=True)
                self.sample(EXAMPLES / program)
                (self.home / "SOURCE.SL").write_bytes((EXAMPLES / program).read_bytes())
                self.assertEqual(self.outcome("W")[:2], (1, 1))
                built = (self.home / "SOURCE.COM").read_bytes()
                (self.home / "SOURCE.COM").unlink()
                self.sample(EXAMPLES / program, {lib: self.changed(lib)})
                (self.home / "SOURCE.SL").write_bytes((EXAMPLES / program).read_bytes())
                self.assertEqual(self.outcome("W")[:2], (1, 0))
                self.assertEqual(built, (self.home / "SOURCE.COM").read_bytes())

    def test_tilsprtest_and_chiptest(self):
        # TILSPRTEST: TILESPR.LIB (source) takes TILELIB and SPRLIB, and UILIB;
        # CHIPTEST: CHIPLIB (built, not from the source)
        for program, taken in (("tilespr/TILSPRTEST.SL", 3), ("chip/CHIPTEST.SL", 1)):
            with self.subTest(program):
                (self.home / "SOURCE.SL").write_bytes(self.sample(EXAMPLES / program))
                result = self.outcome()
                self.assertEqual(result[:2], (1, taken), "\n".join(result[2]))


    NAMES = """MACHINE MYFILL(0): TileFillMap;
VAR BYTE PG:_TILE_PAGEOFS;
CONST T2 = TileInit + 2;
F()
BEGIN
#ASM
 LD HL,_TILE_SCROLLX+1
 LD A,(TileFillMap.ref_mapchipadr)
 LD DE,TILE_TVRAM
 LD BC,TileFillMap.oddRow
 CALL TileInit
#END
END;
#include TILELIB.LIB
G()
BEGIN
#ASM
 LD HL,_TILE_SCROLLY+1
 LD BC,TILE_ATTR+2
 LD DE,TileFillMap.ref_mapchipadr+2
#END
END;
MAIN()
BEGIN
  F(); G(); MYFILL(); PG = T2;
END;
"""

    def test_names_as_from_the_source(self):
        # its labels (global, Name.local), EQU, MACHINE f: label, VAR at a
        # label, CONST x = label + n, before the #INCLUDE (in a function: a
        # name added there, its forward reference kept past the function's
        # end) and after it
        self.program(self.NAMES)
        self.assertEqual(self.outcome("W")[:2], (1, 1))
        built = (self.home / "SOURCE.COM").read_bytes()
        (self.home / "SOURCE.COM").unlink()
        self.program(self.NAMES, {"TILELIB.LIB": self.changed("TILELIB.LIB")})
        self.assertEqual(self.outcome("W")[:2], (1, 0))
        self.assertEqual(built, (self.home / "SOURCE.COM").read_bytes())

    def test_only_the_names_used_in_the_map(self):
        self.program(self.NAMES)
        self.assertEqual(self.outcome()[:2], (1, 1))
        names = {line.split()[-1] for line in (self.home / "SOURCE.MAP").read_text("latin-1").splitlines()
                 if line.startswith("L ")}
        self.assertTrue({"TILEFILLMAP", "TILEINIT", "_TILE_PAGEOFS", "_TILE_SCROLLX"} <= names, names)
        # a name first used after the #INCLUDE: its line is the #INCLUDE's
        # (line 14), as the names placed with it
        lines = {line.split()[-1]: line.split()[2] for line in
                 (self.home / "SOURCE.MAP").read_text("latin-1").splitlines() if line.startswith("L ")}
        self.assertEqual(lines["_TILE_SCROLLY"], lines["_TILE_SCROLLX"])
        self.assertEqual(int(lines["_TILE_SCROLLY"], 16), 14)
        # (the .LIB's MACHINE lines use their labels: those are in it too)
        self.assertIn("TILEINVALIDATE", names)
        for name in ("_TILE_ANIMIDX", "TILE_HEIGHT", "TILEFILLMAP.PAIRLOOP"):
            self.assertNotIn(name, names)

    def test_a_name_twice(self):
        for text in ("TILEINIT() BEGIN END;\n#include TILELIB.LIB\nMAIN() BEGIN END;\n",
                     "#include TILELIB.LIB\nTILEINIT() BEGIN END;\nMAIN() BEGIN END;\n",
                     "#include TILELIB.LIB\n#include TILELIB.LIB\nMAIN() BEGIN END;\n"):
            with self.subTest(text):
                # an error, as from the source (where the label is in the
                # table from the prescan); the message may differ by where
                # the name is met first (a function's head after the label:
                # Syntax error, as from the source)
                self.program(text)
                result, taken, screen = self.outcome()
                self.assertEqual((result, taken), (2, 1))
                self.program(text, {"TILELIB.LIB": self.changed("TILELIB.LIB")})
                source = self.outcome()
                self.assertEqual(source[:2], (2, 0))
                # the same errors; their lines may differ (a name twice is
                # found at the #ASM line here, at the label's there)
                def messages(lines):
                    return sorted(re.sub(r"Line \d+: ", "", l) for l in lines)
                self.assertEqual(messages(screen), messages(source[2]))

    def test_an_error_in_its_text_on_the_same_line(self):
        # CHIPLIB's CONST ASM _CHIP_VVRAMW_MAX (line 70) when the program has
        # one without _CHIP_VVRAM_OVERRIDE: the same error, the same line
        text = "CONST ASM _CHIP_VVRAMW_MAX = 50;\n#include \"CHIPLIB.LIB\"\nMAIN() BEGIN END;\n"
        self.program(text)
        result, taken, screen = self.outcome()
        self.assertEqual((result, taken), (2, 1))
        self.assertIn("CHIPLIB.LIB Line 70: Name already defined", screen)

    def test_from_the_source_when(self):
        cases = (
            # a name not in the bundle
            ("#include TILEX.LIB\nMAIN() BEGIN TILE_INIT(); END;\n",
             {"TILEX.LIB": (INCLUDE / "TILELIB.LIB").read_bytes()}, 1, 0),
            # CHIPLIB's sizes made other (assumed _CHIP_VVRAM_OVERRIDE not 1):
            # from its source (too big for the symbol table until its room
            # grew to 5,591 bytes: the compiler's stack in the screen's copy)
            ("CONST _CHIP_VVRAM_OVERRIDE = 1;\nCONST ASM _CHIP_VVRAMW_MAX = 50;\n"
             "CONST ASM _CHIP_VVRAMH_MAX = 30;\n#include \"CHIPLIB.LIB\"\nMAIN() BEGIN END;\n", None, 1, 0),
            # 0 is as when built
            ("CONST _CHIP_VVRAM_OVERRIDE = 0;\n#include \"CHIPLIB.LIB\"\nMAIN() BEGIN END;\n", None, 1, 1),
            # a CONST ASM is not seen by #IF (as slangc): as when built
            ("CONST ASM _CHIP_VVRAM_OVERRIDE = 1;\n#include \"CHIPLIB.LIB\"\nMAIN() BEGIN END;\n", None, 1, 1),
        )
        for text, files, result, taken in cases:
            with self.subTest(text):
                self.program(text, files)
                got = self.outcome()
                self.assertEqual(got[:2], (result, taken), "\n".join(got[2]))

    def test_compiles_one_after_another(self):
        # the same IDE: built; the .LIB changed: from its source;
        # the bundle's page damaged (a run may write it): from the source; the
        # page as it was: built again
        program = "#include TILELIB.LIB\nMAIN() BEGIN TILE_INIT(); END;\n"
        self.program(program)
        self.assertEqual(self.outcome()[:2], (1, 1))
        (self.home / "TILELIB.LIB").write_bytes(self.changed("TILELIB.LIB"))
        self.assertEqual(self.outcome(again=True)[:2], (1, 0))
        (self.home / "TILELIB.LIB").write_bytes((INCLUDE / "TILELIB.LIB").read_bytes())
        self.assertEqual(self.outcome(again=True)[:2], (1, 1))
        a, cf, bc, de, hl = self.call("EM_PAGEADDR", de=self.lay["PG_LIBB"])
        self.assertEqual(cf, 0)
        address = (a << 16) + hl + 0x100           # (in TILELIB's item)
        byte = self.m.x1_emm_peek(address)
        self.m.x1_emm_poke(address, byte ^ 0xFF)
        self.assertEqual(self.outcome(again=True)[:2], (1, 0))
        self.m.x1_emm_poke(address, byte)
        self.assertEqual(self.outcome(again=True)[:2], (1, 1))


class LongLocal(Libraries):
    """ A last label's local of 30 characters in the bundle (made with
    libbin's limit lifted): as ".x" of the scope the unit leaves it would be
    33 characters; the IDE leaves it out, writes nothing past its name, and
    the COM is as from the source (the runtime's variants as they were)."""

    def test_no_name_past_its_room(self):
        import libbin
        import libpack
        from x1.test_x1_dat import dat_items
        local = "L" * 30
        text = f"// e\r\nMACHINE GOE(0): Q;\r\n#ASM\r\nQ: LD HL,.{local}\r\n.{local}: RET\r\n#END\r\n".encode()
        work = Path(self.home.parent) / "libsrc"
        work.mkdir(exist_ok=True)
        (work / "E.LIB").write_bytes(text)
        runtime = {n.upper() for n in libpack.Slb((BUILD / "SLANGX1.SLB").read_bytes()).names()}
        keep = libbin.LOCAL_MAX
        libbin.LOCAL_MAX = 30
        try:
            bundle, _ = libbin.make(["E.LIB"], work, build.find_assembler(None), runtime)
        finally:
            libbin.LOCAL_MAX = keep
        lay = self.lay
        ours = {lay["PG_LIBB"] + i for i in range(lay["PG_LIBBN"])}
        items = [i for i in dat_items(setup()["editor_dat"]) if i[0] not in ours]
        items += [(lay["PG_LIBB"] + i, 0, bundle[at:at + 0x2000]) for i, at in enumerate(range(0, len(bundle), 0x2000))]
        dat = build.make_dat(items, build.version())
        program = "#include E.LIB\nMAIN() BEGIN GOE(); PRINT(\"OK\"); END;\n"
        coms = []
        for lib in (text, text.replace(b"// e", b"//xe")):
            for path in list(self.home.iterdir()):
                if path.is_file() and path.name != "SLANGIDE.COM":
                    path.unlink()
            (self.home / "SLANGIDE.DAT").write_bytes(dat)
            (self.home / "E.LIB").write_bytes(lib)
            (self.home / "SOURCE.SL").write_bytes(program.replace("\n", "\r\n").encode())
            got = self.outcome("W")
            self.assertEqual(got[0], 1, "\n".join(got[2]))
            coms.append((got[1], (self.home / "SOURCE.COM").read_bytes()))
        self.assertEqual([t for t, _ in coms], [1, 0])
        self.assertEqual(coms[0][1], coms[1][1])


class OwnBundle(Libraries):
    """Small libraries of the tests' own in SLANGIDE.DAT's PG_LIBB (the
    build's bundle out): forms the four do not have."""

    LIBS = {
        # QPT's names' mark is PRT's (a runtime name of the unit, looked up
        # while it is placed); PRT before MULHLDE; a short
        # text (the segment table below 256)
        "A.LIB": "// a\nMACHINE GOA(0): Go;\n#ASM\nGo: CALL QPT\n CALL PRT\n CALL MULHLDE\n RET\n"
                 "QPT: LD A,1\n.loc: DEC A\n JR NZ,.loc\n LD HL,Work+1\n RET\n#END\n#ASM\nWork: DW 0\n#END\n",
        "B.LIB": "// b\nMACHINE GOB(0): Bgo;\n#ASM\nBgo: LD HL,Subr.loc\n RET\nSubr: LD B,2\n.loc: DJNZ .loc\n RET\n#END\n",
        # an assumed name
        "C.LIB": "// c\n#IF (OVR != 1)\nCONST ASM CW = 3;\n#ENDIF\nMACHINE GOC(0): Cgo;\n#ASM\nCgo: LD A,CW\n RET\n"
                 "Cbuf: DS CW\n#END\n",
        # HIGH / LOW of a later label
        "F.LIB": "// f\nMACHINE GOF(0): Fgo;\n#ASM\nFgo: LD A,HIGH Ft\n LD B,LOW (Ft+1)\n RET\nFt: DB 0\n#END\n",
        # no global label
        "G.LIB": "// g\n#ASM\n DB 1,2,3\n#END\n",
        # an outside name's word before a fill; a local label after ALIGN
        #
        "H.LIB": "// h\nMACHINE GOH(0): Hgo;\n#ASM\nHgo: CALL PRT\n RET\nHbuf: DS 20\n ALIGN 16\n"
                 ".after: DB 1\nHend: RET\n#END\n",
        # a constant by #IF's branch
        "D.LIB": "// d\n#IF DSEL == 0\nCONST ASM DK = 4;\n#ELSE\nCONST ASM DK = 9;\n#ENDIF\nMACHINE GOD(0): Dgo;\n"
                 "#ASM\nDgo: LD A,DK\n RET\n#END\n",
    }

    @classmethod
    def setUpClass(cls):
        # the bundle made once for the class (70 runs of the assembler, about
        # 40 s: once a test made the suite 11 minutes longer)
        import libbin
        import libpack
        import tempfile
        cls.texts = {name: text.replace("\n", "\r\n").encode("latin-1") for name, text in cls.LIBS.items()}
        with tempfile.TemporaryDirectory(prefix="libbin-own-") as work:
            for name, data in cls.texts.items():
                (Path(work) / name).write_bytes(data)
            runtime = {n.upper() for n in libpack.Slb((BUILD / "SLANGX1.SLB").read_bytes()).names()}
            cls.bundle, _ = libbin.make(sorted(cls.texts), work, build.find_assembler(None), runtime)

    def setUp(self):
        super().setUp()
        from x1.test_x1_dat import dat_items
        lay = self.lay
        ours = {lay["PG_LIBB"] + i for i in range(lay["PG_LIBBN"])}
        items = [i for i in dat_items(setup()["editor_dat"]) if i[0] not in ours]
        items += [(lay["PG_LIBB"] + i, 0, self.bundle[at:at + 0x2000])
                  for i, at in enumerate(range(0, len(self.bundle), 0x2000))]
        (self.home / "SLANGIDE.DAT").write_bytes(build.make_dat(items, build.version()))

    def own(self, text, changed=()):
        """SOURCE.SL and the libraries (changed: those from their source)."""
        for path in list(self.home.iterdir()):
            if path.is_file() and path.name not in ("SLANGIDE.COM", "SLANGIDE.DAT"):
                path.unlink()
        for name, data in self.texts.items():
            if name in changed:
                data = data.replace(b"// ", b"//x", 1)
            (self.home / name).write_bytes(data)
        (self.home / "SOURCE.SL").write_bytes(text.replace("\n", "\r\n").encode("latin-1"))

    def same(self, text, taken):
        """ESC W built, and from the sources: the same COM."""
        self.own(text)
        self.assertEqual(self.outcome("W")[:2], (1, taken))
        built = (self.home / "SOURCE.COM").read_bytes()
        self.own(text, changed=self.texts)
        self.assertEqual(self.outcome("W")[:2], (1, 0))
        self.assertEqual(built, (self.home / "SOURCE.COM").read_bytes())
        return built

    def test_two_units_in_the_other_order(self):
        # B before A (the directory's order is A, B, C); A's outside names
        # PRT then MULHLDE, a names' mark of a runtime name met while placed
        self.same("#include B.LIB\n#include A.LIB\nMAIN() BEGIN GOB(); GOA(); END;\n", 2)

    def test_a_qualified_name_first_used_in_a_function(self):
        # Subr.loc: Subr not used before; and with a local of the same name
        self.same("#include B.LIB\nF()\nBEGIN\n#ASM\n LD HL,Subr.loc+1\n#END\nEND;\n"
                  "G()\nBEGIN\n VAR SUBR;\n SUBR = 1;\n#ASM\n LD DE,Subr.loc\n#END\nEND;\n"
                  "MAIN() BEGIN F(); G(); GOB(); END;\n", 1)

    def test_an_assumed_name(self):
        self.same("#include C.LIB\nMAIN() BEGIN GOC(); END;\n", 1)
        self.own("CONST OVR = 1;\nCONST ASM CW = 5;\n#include C.LIB\nMAIN() BEGIN GOC(); END;\n")
        self.assertEqual(self.outcome()[:2], (1, 0))

    def test_high_and_low_of_a_later_label(self):
        self.same("#include F.LIB\nMAIN() BEGIN GOF(); END;\n", 1)

    def test_a_unit_without_a_global_label(self):
        # the scope goes on past it: Top's .loc
        self.same("#ASM\nTop: NOP\n.loc: NOP\n#END\n#include G.LIB\n#ASM\n LD HL,.loc\n#END\n"
                  "MAIN() BEGIN END;\n", 1)

    def test_a_constant_by_its_if(self):
        self.same("#include D.LIB\nMAIN() BEGIN GOD(); END;\n", 1)
        self.own("CONST DSEL = 1;\n#include D.LIB\nMAIN() BEGIN GOD(); END;\n")
        self.assertEqual(self.outcome()[:2], (1, 0))          # (DSEL as built: 0)

    def test_a_label_of_a_function_named_as_its(self):
        # SUBR first met as a function's label: it hides the library's
        self.same("#include B.LIB\nF()\nBEGIN\n  GOTO SUBR;\n  RETURN;\nSUBR:\n  GOB();\nEND;\n"
                  "MAIN() BEGIN F(); END;\n", 1)

    def test_the_scope_after_it(self):
        # a #ASM block after B.LIB goes on in the scope of its last
        # label (Subr): .loc is Subr's; and defining it again is an error
        self.same("#include B.LIB\n#ASM\n LD HL,.loc+1\nMine: RET\n#END\nMACHINE MINEF(0): Mine;\n"
                  "MAIN() BEGIN MINEF(); END;\n", 1)
        text = "#include B.LIB\n#ASM\n.loc: NOP\nMine: RET\n#END\nMAIN() BEGIN END;\n"
        self.own(text)
        result, taken, screen = self.outcome()
        self.assertEqual((result, taken), (2, 1))
        self.own(text, changed=self.texts)
        source = self.outcome()
        self.assertEqual(source[:2], (2, 0))
        self.assertEqual(sorted(re.sub(r"Line \d+: ", "", l) for l in screen),
                         sorted(re.sub(r"Line \d+: ", "", l) for l in source[2]))

    def test_a_damaged_item_is_not_read(self):
        # its CRC first: its assumed names' table damaged (a name's
        # length 0FFH) -> from the source, nothing else written
        self.own("#include C.LIB\nMAIN() BEGIN GOC(); END;\n")
        self.assertEqual(self.outcome()[:2], (1, 1))
        item = self.bundle.index(b"\x03OVR")
        a, cf, bc, de, hl = self.call("EM_PAGEADDR", de=self.lay["PG_LIBB"])
        self.m.x1_emm_poke((a << 16) + hl + item, 0xFF)
        self.assertEqual(self.outcome(again=True)[:2], (1, 0))

    def bundle_with(self, change, lib="C.LIB"):
        """SLANGIDE.DAT with the bundle changed by change(bytearray of the
        item lib) and its CRCs made right again: a bundle not as libbin makes
        it."""
        from x1.test_x1_dat import dat_items
        data = bytearray(self.bundle)
        n = data[4]
        for i in range(n):
            e = 9 + 24 * i
            if data[e:e + 12].rstrip(b"\0") == lib.encode():
                at, length = struct.unpack_from("<HH", data, e + 16)
                item = bytearray(data[at:at + length])
                change(item)
                data[at:at + length] = item
                struct.pack_into("<H", data, e + 20, build.crc16(bytes(item)))
        struct.pack_into("<H", data, 7, build.crc16(bytes(data[9:9 + 24 * n])))
        lay = self.lay
        ours = {lay["PG_LIBB"] + i for i in range(lay["PG_LIBBN"])}
        items = [i for i in dat_items(setup()["editor_dat"]) if i[0] not in ours]
        items += [(lay["PG_LIBB"] + i, 0, bytes(data[at:at + 0x2000]))
                  for i, at in enumerate(range(0, len(data), 0x2000))]
        (self.home / "SLANGIDE.DAT").write_bytes(build.make_dat(items, build.version()))

    def test_an_item_not_as_made(self):
        # its CRCs right, its form not libbin's: not taken
        def chain_loop(item):           # a name's link to itself
            heads = struct.unpack_from("<H", item, 17)[0]
            for b in range(128):
                first = struct.unpack_from("<H", item, heads + 2 * b)[0]
                if first:
                    struct.pack_into("<H", item, first, first)
                    return

        def no_last_name(item):         # its last label's name of length 0
            item[struct.unpack_from("<H", item, 24)[0]] = 0

        def short_chunks(item):         # a segment's chunks shorter than it
            segs = struct.unpack_from("<H", item, 7)[0]
            struct.pack_into("<H", item, segs + 1, struct.unpack_from("<H", item, segs + 1)[0] + 1)
        for name, change in (
                ("9 segments", lambda item: item.__setitem__(6, 9)),
                ("a long assumed name", lambda item: item.__setitem__(item.index(b"\x03OVR"), 0x60)),
                ("a chain's loop", chain_loop), ("no last name", no_last_name),
                ("short chunks", short_chunks)):
            with self.subTest(name):
                self.bundle_with(change)
                self.own("#include C.LIB\nMAIN() BEGIN GOC(); END;\n")
                result, taken, screen = self.outcome()
                self.assertEqual((result, taken), (1, 0), "\n".join(screen))

    def test_spans_not_as_made(self):
        # a table's offset that wraps past 64K; a table cut off at
        # the item's end
        def wrapping(item):
            struct.pack_into("<H", item, 11, 0xFFFE)

        def cut_off(item):
            struct.pack_into("<H", item, 19, len(item) - 10)
        for name, change in (("a wrapping offset", wrapping), ("a table cut off", cut_off)):
            with self.subTest(name):
                self.bundle_with(change, "A.LIB")
                self.own("#include A.LIB\nMAIN() BEGIN GOA(); END;\n")
                self.assertEqual(self.outcome()[:2], (1, 0))

    def test_an_outside_word_not_in_bytes(self):
        # H.LIB's PRT word (at 1, in the 4 bytes before the fill)
        # made to cross into the fill (3), or to lie in it (8)
        for at in (3, 8):
            with self.subTest(at):
                def moved(item, at=at):
                    ext = struct.unpack_from("<H", item, 15)[0]
                    struct.pack_into("<H", item, ext + 1, at)
                self.bundle_with(moved, "H.LIB")
                self.own("#include H.LIB\nMAIN() BEGIN GOH(); END;\n")
                self.assertEqual(self.outcome()[:2], (1, 0))

    def test_a_local_after_align(self):
        # Hbuf.after: after ALIGN, still Hbuf's (the global before it)
        self.same("#include H.LIB\n#ASM\nUseh: LD HL,Hbuf.after\n RET\n#END\nMACHINE USEF(0): Useh;\n"
                  "MAIN() BEGIN GOH(); USEF(); END;\n", 1)

    def test_places_not_as_made(self):
        # a relocation past its segment; outside names out of order
        def far_relocation(item):
            rel = struct.unpack_from("<H", item, 11)[0]
            struct.pack_into("<H", item, rel + 1, 0xFFF0)

        def names_out_of_order(item):
            ext = struct.unpack_from("<H", item, 15)[0]
            second = ext + 5 + 1 + item[ext + 5]
            struct.pack_into("<H", item, second + 1, 0)
        for name, change in (("a far relocation", far_relocation), ("names out of order", names_out_of_order)):
            with self.subTest(name):
                self.bundle_with(change, "A.LIB")
                self.own("#include A.LIB\nMAIN() BEGIN GOA(); END;\n")
                result, taken, screen = self.outcome()
                self.assertEqual((result, taken), (1, 0), "\n".join(screen))

    def test_a_text_longer_than_its_file(self):
        # its CRCs right, the text within the item but one
        # byte longer than the file: not taken (the copy would pass the
        # file's place in the pool)
        file_length = len(self.texts["C.LIB"])
        def longer(item):
            self.assertLessEqual(struct.unpack_from("<H", item, 0)[0] + file_length + 1, len(item))
            struct.pack_into("<H", item, 2, file_length + 1)
        self.bundle_with(longer)
        self.own("#include C.LIB\nMAIN() BEGIN GOC(); END;\n")
        self.assertEqual(self.outcome()[:2], (1, 0))

    def test_a_local_defined_after_it_by_its_qualifier(self):
        # .extra of the scope B.LIB leaves, defined in the source
        # after it, as Subr.extra
        self.same("#include B.LIB\n#ASM\n.extra: NOP\nMine: LD HL,Subr.extra\n LD DE,Subr.loc\n RET\n#END\n"
                  "MACHINE MINEF(0): Mine;\nMAIN() BEGIN MINEF(); GOB(); END;\n", 1)

    def test_a_const_asm_alias_of_its_name(self):
        # CONST ASM SUBR = a label of the program's, then B.LIB's
        # Subr: "Name already defined" as from the source (which also
        # reports Subr.loc in B.LIB's own lines, not assembled here)
        text = "#ASM\nMyl: RET\n#END\nCONST ASM SUBR = Myl;\n#include B.LIB\nMAIN() BEGIN GOB(); END;\n"
        self.own(text)
        result, taken, screen = self.outcome()
        self.assertEqual((result, taken), (2, 1))
        self.assertTrue(any("Name already defined" in l for l in screen), screen)
        self.own(text, changed=self.texts)
        source = self.outcome()
        self.assertEqual(source[:2], (2, 0))
        self.assertTrue(any("Name already defined" in l for l in source[2]), source[2])

    def test_a_nested_include_in_a_later_page(self):
        # the parent's last lines and the library's first bytes in
        # one 256-byte block of the pool's second page: its CRC from the
        # file as read, not the text's old copy
        parent = "".join(f"// {n:05d} {'.' * 60}\n" for n in range(130)) + "#include A.LIB\n"
        self.own("#include P.SL\nMAIN() BEGIN GOA(); END;\n")
        (self.home / "P.SL").write_bytes(parent.replace("\n", "\r\n").encode("latin-1"))
        self.assertGreater(0x300 + len(parent) + 130, 0x2000)
        self.assertEqual(self.outcome()[:2], (1, 1))


if __name__ == "__main__":
    unittest.main()
