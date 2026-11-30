"""tools/libbin.py: built libraries for the X1 IDE (docs/libbin.md)."""
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import libbin  # noqa: E402
import libpack  # noqa: E402

RUNTIME = {"MULHLDE", "PRT"}


def assembler():
    try:
        return build.find_assembler(None)
    except SystemExit:
        raise unittest.SkipTest("AILZ80ASM not found")


class Small(unittest.TestCase):
    """Small .LIB files: what is taken, what is refused."""

    def item(self, text, name="T.LIB"):
        with tempfile.TemporaryDirectory() as work:
            (Path(work) / name).write_bytes(text.replace("\n", "\r\n").encode("latin-1"))
            return libbin.make([name], work, assembler(), RUNTIME)

    def refused(self, text, words):
        with self.assertRaises(libbin.LibError) as caught:
            self.item(text)
        self.assertIn(words, str(caught.exception))

    def test_high_of_a_label_plus_one_and_two(self):
        # the same byte where it was taken apart, not at a page's end:
        # placed so that X ends in FEH, HIGH(X+1) and HIGH(X+2) differ
        data, items = self.item("MACHINE FN(0): FN;\n#ASM\nFN: LD A,HIGH (X+1)\n LD B,HIGH (X+2)\n"
                                " LD C,LOW (X+2)\n LD D,HIGH X\n RET\nX: DB 1,2,3\n#END\n")
        built = items[0][3]
        kinds = sorted((kind, k) for (_, _, kind, _, k) in built["relocs"])
        x = built["offsets"]["X"]
        self.assertEqual(kinds, [(1, x), (1, x + 1), (1, x + 2), (2, x + 2)])
        for start in (0x80FE - x, 0x80FF - x, 0x8100 - x):
            placed = libbin.place(built, [start], {})[0]
            v = start + x
            self.assertEqual(placed[1], (v + 1) >> 8)
            self.assertEqual(placed[3], (v + 2) >> 8)
            self.assertEqual(placed[5], (v + 2) & 255)
            self.assertEqual(placed[7], v >> 8)

    def test_the_blocks_are_one_unit(self):
        # the code block points at the work block: an inner relocation
        data, items = self.item("#ASM\nFN: LD A,(W)\n RET\n#END\nMACHINE FN(0): FN;\n#ASM\nW: DB 7\n#END\n")
        built = items[0][3]
        self.assertEqual(built["relocs"], [(0, 1, 0, 0, built["offsets"]["W"])])
        self.assertEqual(built["exts"], [])

    def test_a_runtime_name(self):
        data, items = self.item("#ASM\nFN: CALL MULHLDE\n LD HL,PRT+3\n RET\n#END\n")
        self.assertEqual(items[0][3]["exts"], [(0, 1, "MULHLDE", 0), (0, 4, "PRT", 3)])

    def test_align_splits_the_unit(self):
        data, items = self.item("#ASM\nFN: LD HL,BUF\n LD A,HIGH BUF\n LD E,LOW BUF\n RET\n ALIGN 256\nBUF: DS 300\n#END\n")
        built = items[0][3]
        self.assertEqual([a for a, _ in built["segs"]], [1, 256])
        # a word and the high byte into the aligned part; its low byte does not move
        self.assertEqual(sorted((k, p, kind, j) for (k, p, kind, j, _) in built["relocs"]),
                         [(0, 1, 0, 1), (0, 4, 1, 1)])

    def test_the_last_global_label(self):
        # the scope a following #ASM block goes on in
        data, items = self.item("#ASM\nFN: RET\nLAST: NOP\n.x: RET\nK EQU 3\n ALIGN 2\n.y: NOP\n#END\n")
        self.assertEqual(items[0][3]["last"], "K")
        item = items[0][2]
        at = struct.unpack_from("<H", item, 24)[0]
        self.assertEqual(item[at:at + 2], b"\x01K")

    def test_a_local_after_align_keeps_its_scope(self):
        # the segment's mark does not start a scope
        data, items = self.item("#ASM\nQ: LD HL,Q.after\n RET\n ALIGN 16\n.after: DB 1\n#END\n")
        self.assertIn("Q.AFTER", items[0][3]["offsets"])
        self.refused("#ASM\n.early: NOP\nQ: RET\n#END\n", "a local label before the first global one")

    def test_later_names_as_the_ide_takes_them(self):
        # a label after its use: "name +- known" once, or HIGH / LOW of
        # it; not two of them, not in EQU or DS, no / % >> at all
        self.item("#ASM\nQ: LD HL,L2+1\n LD A,HIGH (L2+2)\n LD A,LOW L2\n JR NZ,.x\n.x: RET\nL2: DB 0\n#END\n")
        self.refused("#ASM\nQ: DW L2-L1\nL1: NOP\nL2: NOP\n#END\n", "a later label not as")
        self.refused("#ASM\nQ: LD HL,L1*2\nL1: NOP\n#END\n", "a later label not as")
        self.refused("#ASM\nQ EQU L1\nL1: NOP\n#END\n", "a later label in EQU")
        # (DS of a later label: AILZ80ASM refuses it already)
        self.refused("#ASM\nQ: DW 8000H / 256\n#END\n", "signed in the IDE")
        # HIGH / LOW of a later label only as a byte (as the IDE)
        self.refused("#ASM\nQ: DW HIGH L1\nL1: NOP\n#END\n", "not as a byte")
        self.refused("#ASM\nQ: LD HL,HIGH L1\nL1: NOP\n#END\n", "not as a byte")
        self.refused("#ASM\nQ: LD A,(HIGH L1)\nL1: NOP\n#END\n", "not as the IDE's")
        # an unindented DW is a directive; LOW_TABLE a name
        self.refused("#ASM\nQ: NOP\nDW HIGH L1\nL1: NOP\n#END\n", "not as a byte")
        self.item("#ASM\nQ: DW LOW_TABLE\nLOW_TABLE: DB 0\n#END\n")
        # a label under another operator: its byte may change with the
        # place in a way the sampled places miss; INCLUDE
        self.refused("#ASM\nQ: DB HIGH (Q & 0800H)\n#END\n", "a form the bundle does not keep")
        self.refused("#ASM\nQ: DW Q * 2\n#END\n", "a form the bundle does not keep")
        self.item("#ASM\nL1: NOP\nQ: DW Q - L1\nK EQU 3\n LD A,K * 2\n#END\n")   # (two labels before it)
        self.refused("#ASM\nQ: include \"D.BIN\",B\n#END\n", "INCLUDE in a built library")
        # $ is a place too; a runtime name only as a word; a
        # later label not in an opcode's field
        self.item("#ASM\nQ: JR $+2\n DB $-Q\n#END\n")
        self.refused("#ASM\nQ: DB HIGH ($ & 0800H)\n#END\n", "a form the bundle does not keep")
        self.refused("#ASM\nQ: DW PRT & 0800H\n#END\n", "a form the bundle does not keep")
        self.refused("#ASM\nQ: DB LOW PRT,HIGH PRT\n#END\n", "a runtime name not as a word")
        self.refused("#ASM\nQ: DW PRT-PRT\n#END\n", "a runtime name not as a word")
        self.item("#ASM\nQ: DW PRT+3\n#END\n")
        self.refused("#ASM\nQ: NOP\n ORG Q+1\n#END\n", "ORG: not in the IDE's")
        self.refused("#ASM\nQ: BIT LOW L1,A\n RET\n ALIGN 256\nL1: NOP\n#END\n", "BIT's number")

    def test_text_keeps_the_lines(self):
        text = "// head\nMACHINE FN(0): FN;\n#ASM\nFN: RET\n; c\n#END\nCONST K = 2;\n"
        data, items = self.item(text)
        item = items[0][2]
        off, length = struct.unpack_from("<HH", item, 0)
        lines = item[off:off + length].decode("latin-1").split("\r\n")
        self.assertEqual(lines, ["//", "MACHINE FN(0): FN;", "#ASM", "", "", "#END", "CONST K = 2;", ""])

    def test_assumed_names(self):
        data, items = self.item("#IF (OVR != 1)\nCONST ASM W = 4;\n#ENDIF\n#ASM\nFN: DS W\n#END\n")
        item = items[0][2]
        count, at = item[21], struct.unpack_from("<H", item, 22)[0]
        self.assertEqual(count, 1)
        self.assertEqual(item[at:at + 1 + 3 + 2], b"\x03OVR\x00\x00")
        self.assertEqual(len(items[0][3]["images"][0]), 4)

    def test_refused(self):
        self.refused("#ASM\nFN: RET\n#END\nMAIN() BEGIN END;\n", "only comments")
        self.refused("#IF 1\n#ASM\nFN: RET\n#END\n#ENDIF\n", "inside #IF")
        self.refused("#ASM\nFN: CALL NOWHERE\n#END\n", "nor a runtime name")
        self.refused("#ASM\nFN: LD A,FN*2\n RET\n#END\n", "a form the bundle does not keep")
        self.refused("#ASM\nFN: LD A,HIGH FN+1\n RET\n#END\n", "not read as one HIGH/LOW")
        self.refused("#ASM\nFN: LD HL,FN*2\n RET\n#END\n", "a form the bundle does not keep")
        self.refused("#ASM\nFN: LD A,HIGH PRT\n RET\n#END\n", "a runtime name not as a word")
        self.refused("#ASM\nFN: RET\nX: ALIGN 16\n#END\n", "ALIGN not taken")
        self.refused("#INCLUDE \"A.LIB\"\n#ASM\nFN: RET\n#END\n", "not taken in a built library")
        # only what the IDE reads the same
        self.refused("#IF X = 1\n#ENDIF\n#ASM\nFN: RET\n#END\n", "not taken in a built library")
        self.refused("#IF X AND 1\n#ENDIF\n#ASM\nFN: RET\n#END\n", "not taken in a built library")
        self.refused("#IF ENV_TYPE == 1\n#ENDIF\n#ASM\nFN: RET\n#END\n", "not taken in a built library")
        self.refused("#IF " + "Q" * 33 + " == 1\n#ENDIF\n#ASM\nFN: RET\n#END\n", "longer than 32")
        # x/256: the IDE's / is signed; a local name of 30
        self.refused("#ASM\nFN: LD A,FN/256\n RET\n#END\n", "signed in the IDE")
        # however written, into an aligned segment too
        self.refused("#ASM\nFN: LD A,BUF / (256)\n RET\n ALIGN 256\n DB 0\nBUF: DS 4\n#END\n", "signed in the IDE")
        self.refused("#ASM\nFN: LD HL,FN % 300H\n RET\n#END\n", "signed in the IDE")
        self.refused("#ASM\nFN: LD A,FN >> 8\n RET\n#END\n", "signed in the IDE")
        self.refused("#ASM\nQ: RET\n." + "L" * 30 + ": RET\n#END\n", "a local name longer than 29")
        # a lone CR ends a line in the IDE; LOW x+1 of a later label into ALIGN 256
        self.refused("// c\r#ASM\nFN: RET\n#END\n", "a CR without LF")
        self.refused("#ASM\nFN: LD A,LOW LATER+1\n RET\n ALIGN 256\nLATER: NOP\n#END\n",
                     "not read as one HIGH/LOW")

    def test_a_name_in_two_items(self):
        # items used together: no name twice
        with tempfile.TemporaryDirectory() as work:
            (Path(work) / "A.LIB").write_bytes(b"#ASM\r\nFN: RET\r\n#END\r\n")
            (Path(work) / "B.LIB").write_bytes(b"#ASM\r\nfn: RET\r\n#END\r\n")
            with self.assertRaises(libbin.LibError) as caught:
                libbin.make(["A.LIB", "B.LIB"], work, assembler(), RUNTIME)
            self.assertIn("in both", str(caught.exception))


class IncludeFolder(unittest.TestCase):
    """ tools/build.py's include/ for the built
    libraries: --include, $SLANG_INCLUDE, beside the runtime, $SLANG_HOME."""

    def test_where(self):
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            home, alone, other = work / "home", work / "alone" / "runtime", work / "other"
            bare = work / "bare" / "runtime"
            for folder in (home / "include", home / "runtime", alone, other, bare):
                folder.mkdir(parents=True)
            for folder in (home / "include", other):
                for name in build.X1_SHIPPED:
                    (folder / name).write_bytes(b"")
            (alone.parent / "include").mkdir()                 # (the built ones alone are enough
            for name in build.X1_LIBRARIES:                    #  to take it; x1_shipped finds the rest missing)
                (alone.parent / "include" / name).write_bytes(b"")
            (bare.parent / "include").mkdir()                  # (one built one missing: passed over)
            for name in build.X1_LIBRARIES[1:]:
                (bare.parent / "include" / name).write_bytes(b"")
            keep = {k: os.environ.get(k) for k in ("SLANG_HOME", "SLANG_INCLUDE")}
            try:
                os.environ.pop("SLANG_INCLUDE", None)
                os.environ["SLANG_HOME"] = str(home)
                self.assertEqual(build.x1_include(home / "runtime"), (home / "include").resolve())
                self.assertEqual(build.x1_include(alone), (alone.parent / "include").resolve())
                self.assertEqual(build.x1_include(bare), (home / "include").resolve())
                self.assertEqual(build.x1_include(alone, other), other.resolve())
                os.environ["SLANG_INCLUDE"] = str(other)
                self.assertEqual(build.x1_include(home / "runtime"), other.resolve())
                os.environ.pop("SLANG_INCLUDE")
                # a stale SLANG_HOME after a runtime with its include/
                os.environ["SLANG_HOME"] = str(work / "gone")
                self.assertEqual(build.x1_include(home / "runtime"), (home / "include").resolve())
                del os.environ["SLANG_HOME"]
                with self.assertRaises(SystemExit):
                    build.x1_include(bare)
            finally:
                for k, v in keep.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v


class TheLibraries(unittest.TestCase):
    """The four libraries the X1 IDE carries, from SLANG's include/."""

    @classmethod
    def setUpClass(cls):
        include = libpack.slang_home() / "include"
        if not (include / "TILELIB.LIB").is_file():
            raise unittest.SkipTest("SLANG's include/ not found")
        cls.include = include
        cls.data, cls.items = libbin.make(build.X1_LIBRARIES, include, assembler(), RUNTIME)

    def test_each(self):
        for name, lib, item, built in self.items:
            with self.subTest(name):
                off, length = struct.unpack_from("<HH", item, 0)
                self.assertEqual(item[off:off + length].count(b"\n"), lib.count(b"\n"))
        names = {name: built for name, lib, item, built in self.items}
        self.assertIn("TILEINIT", names["TILELIB.LIB"]["offsets"])
        self.assertIn("TILEFILLMAP.REF_MAPCHIPADR", names["TILELIB.LIB"]["offsets"])
        self.assertIn("TILE_TVRAM", names["TILELIB.LIB"]["values"])
        self.assertEqual({e[2] for e in names["TILELIB.LIB"]["exts"]}, {"MULHLDE"})
        self.assertEqual([a for a, _ in names["CHIPLIB.LIB"]["segs"]], [1, 256])

    def test_shipped(self):
        """tools/build.py's x1_shipped: X1_SHIPPED from include/ as they are;
        a built one that is not the bundle's .LIB, or one missing, raises."""
        with tempfile.TemporaryDirectory() as work:
            include = Path(work)
            for name in build.X1_SHIPPED:
                (include / name).write_bytes((self.include / name).read_bytes())
            shipped = build.x1_shipped(self.data, include)
            self.assertEqual(sorted(shipped), sorted(build.X1_SHIPPED))
            for name in build.X1_SHIPPED:
                self.assertEqual(shipped[name], (self.include / name).read_bytes())
            for name in ("CHIPLIB.LIB", "UILIB.LIB"):
                with self.subTest(name):
                    keep = (include / name).read_bytes()
                    (include / name).write_bytes(keep + b"\r\n")
                    with self.assertRaises(ValueError):
                        build.x1_shipped(self.data, include)
                    (include / name).write_bytes(keep)
            (include / "GRAPH.LIB").unlink()
            with self.assertRaises(FileNotFoundError):
                build.x1_shipped(self.data, include)

    def test_dat_libraries(self):
        """tools/build.py's x1_dat_libraries: the bundle back from a DAT; a DAT
        not in the right form, cut short or with a CRC wrong raises."""
        lay = build.layout("x1")
        pages = [(lay["PG_LIBB"] + i, 0, self.data[at:at + 0x2000])
                 for i, at in enumerate(range(0, len(self.data), 0x2000))]
        dat = build.make_dat([(lay["PG_EDIT0"], 0, b"x")] + pages, build.version())
        self.assertEqual(build.x1_dat_libraries(dat), self.data)
        for name, bad in (("magic", b"SLD0" + dat[4:]),
                          ("version", dat[:4] + bytes((dat[4] ^ 1,)) + dat[5:]),
                          ("table CRC", dat[:32] + bytes((dat[32] ^ 1,)) + dat[33:]),
                          ("cut short", dat[:-1]),
                          ("contents CRC", dat[:-1] + bytes((dat[-1] ^ 1,))),
                          ("no entries", dat[:12] + bytes(1) + dat[13:]),
                          ("no table", dat[:20])):
            with self.subTest(name), self.assertRaises(ValueError):
                build.x1_dat_libraries(bad)
        twice = build.make_dat([(lay["PG_EDIT0"], 0, b"x")] + pages + pages[-1:], build.version())
        with self.assertRaises(ValueError):                    # (a page twice: the IDE would not start)
            build.x1_dat_libraries(twice)
        for name, items in (("editor twice", [(lay["PG_EDIT0"], 0, b"x"), (lay["PG_EDIT0"], 0, b"y")]),
                            ("overlapping", [(lay["PG_EDIT0"], 0, b"xy"), (lay["PG_EDIT0"], 1, b"z")])):
            with self.subTest(name), self.assertRaises(ValueError):        # (on any page)
                build.x1_dat_libraries(build.make_dat(items + pages, build.version()))
        side = build.make_dat([(lay["PG_EDIT0"], 0, b"x"), (lay["PG_EDIT0"], 1, b"y")] + pages, build.version())
        self.assertEqual(build.x1_dat_libraries(side), self.data)
        if len(pages) > 1:                                     # (the last page left out)
            short = build.make_dat([(lay["PG_EDIT0"], 0, b"x")] + pages[:-1], build.version())
            with self.assertRaises(ValueError):
                build.x1_shipped(build.x1_dat_libraries(short), self.include)
        first = 0x1FFF                                         # (a page short before the last)
        split = [(lay["PG_LIBB"] + i, 0, self.data[at:at + (first if i == 0 else 0x2000)])
                 for i, at in enumerate([0] + list(range(first, len(self.data), 0x2000)))]
        with self.assertRaises(ValueError):
            build.x1_dat_libraries(build.make_dat([(lay["PG_EDIT0"], 0, b"x")] + split, build.version()))
        n = self.data[4]

        def catalog(change):                                   # the directory changed, its CRC made again
            data = bytearray(self.data)
            change(data)
            data[7:9] = struct.pack("<H", build.crc16(bytes(data[9:9 + 24 * n])))
            return bytes(data)

        def twice(data):
            data[9 + 24:9 + 36] = data[9:21]

        def empty(data):
            data[9 + 18:9 + 20] = bytes(2)
            data[9 + 20:9 + 22] = struct.pack("<H", build.crc16(b""))
        for name, bad in (("name twice", catalog(twice)), ("empty item", catalog(empty))):
            with self.subTest(name), self.assertRaises(ValueError):
                build.x1_shipped(bad, self.include)
        self.assertEqual(sorted(build.x1_shipped(self.data, self.include, build.X1_LIBRARIES)),
                         sorted(build.X1_LIBRARIES))
        for name, bad in (("magic", b"SLL0" + self.data[4:]),
                          ("directory CRC", self.data[:9] + bytes((self.data[9] ^ 1,)) + self.data[10:]),
                          ("item CRC", self.data[:-1] + bytes((self.data[-1] ^ 1,))),
                          ("cut short", self.data[:-1]), ("magic alone", self.data[:4]),
                          ("head cut short", self.data[:8])):
            with self.subTest(name), self.assertRaises(ValueError):
                build.x1_shipped(bad, self.include)

    def test_a_late_stop_writes_nothing(self):
        """ build_x1 checks the shipped .LIB files before it writes the
        COM, the DAT or hashes.json: a stop there leaves them as they were."""
        with tempfile.TemporaryDirectory() as work:
            out = Path(work)
            before = {name: name.encode() for name in ("SLANGIDE.COM", "SLANGIDE.DAT", "hashes.json")}
            for name, data in before.items():
                (out / name).write_bytes(data)
            keep = build.x1_shipped

            def stop(libb, include, names=build.X1_SHIPPED):
                self.assertEqual(names, build.X1_LIBRARIES)    # (a build needs only those)
                raise ValueError("stop")
            build.x1_shipped = stop
            try:
                with self.assertRaisesRegex(ValueError, "stop"):
                    build.build_x1(assembler(), out, libpack.runtime_dir(), self.include)
            finally:
                build.x1_shipped = keep
            for name, data in before.items():
                self.assertEqual((out / name).read_bytes(), data, name)
            self.assertFalse((out / "LIB").exists())

    def test_the_bundle(self):
        data = self.data
        self.assertEqual(data[:4], libbin.MAGIC)
        n, length, dcrc = data[4], *struct.unpack_from("<HH", data, 5)
        self.assertEqual((n, length), (len(self.items), len(data)))
        directory = data[9:9 + libbin.DIR_ENTRY * n]
        self.assertEqual(dcrc, build.crc16(directory))
        for i, (name, lib, item, built) in enumerate(self.items):
            e = directory[libbin.DIR_ENTRY * i:libbin.DIR_ENTRY * (i + 1)]
            size, crc, at, ilen, icrc = struct.unpack_from("<HHHHH", e, 12)
            self.assertEqual(e[:12].rstrip(b"\0").decode(), name)
            self.assertEqual((size, crc), (len(lib), build.crc16(lib)))
            self.assertEqual(data[at:at + ilen], item)
            self.assertEqual(icrc, build.crc16(item))
            self.assertEqual(struct.unpack_from("<H", e, 22)[0], libbin.fletcher(lib))

    def test_chiplib_assumes_no_override(self):
        item = {name: item for name, lib, item, built in self.items}["CHIPLIB.LIB"]
        count, at = item[21], struct.unpack_from("<H", item, 22)[0]
        self.assertEqual((count, item[at:at + 21]), (1, b"\x14_CHIP_VVRAM_OVERRIDE"))


if __name__ == "__main__":
    unittest.main()
