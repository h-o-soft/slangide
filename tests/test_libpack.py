"""Tests for tools/libpack.py (docs/libpack.md, tests L1-L6).

The whole zxn library is packed once per run (about 90 s with AILZ80ASM).
Small hand-written libraries in a temporary directory check the rules.
"""
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
import build     # noqa: E402
import libpack   # noqa: E402
from harness import SLANG_HOME, SLANGC  # noqa: E402

LINKER = {name: 0x9000 + 2 * i for i, name in enumerate(libpack.LINKER_SYMBOLS)}

_full = {}


def full():
    """The packed zxn library and its SLB (once per run)."""
    if not _full:
        library = libpack.pack_cached(ROOT / "build/cache")
        _full["library"] = library
        _full["slb"] = libpack.Slb(libpack.write_slb(library))
    return _full["library"], _full["slb"]


def small(files, override=None):
    """Pack a hand-written library: files = {name: text}."""
    temp = tempfile.TemporaryDirectory(prefix="libpack-")
    root = Path(temp.name)
    for name, text in files.items():
        (root / name).write_text(textwrap.dedent(text), encoding="utf-8")
    try:
        if override is not None:
            (root / "ide.asm").write_text(textwrap.dedent(override), encoding="utf-8")
        return libpack.pack(root, files=tuple(files), override=root / "ide.asm" if override else None)
    finally:
        temp.cleanup()


def piece(library, name):
    return library.pieces[library.names[name.upper()][0]]


class L1WholeLibrary(unittest.TestCase):
    def test_every_fragment_is_packed(self):
        library, slb = full()
        self.assertEqual(len(library.fragments), 249)                  # INKEY(1)'s key repeat: + ZXN_FRAMETICK; PCM: + PCM_CORE, PCM_PLAY, PCM_LOOP, PCM_UPDATE, PCM_STOP; + FREADPAGE; Layer 2 drawing: + L2WORK, L2_BEGIN, L2_END, L2_ADDR, L2_PUT, L2_ARGS, L2_RECT, L2_CLS, L2_PSET, L2_POINT, L2_BFILL, L2_BOX, L2_LINE, L2_DRAWBANK; DMA: + DMA_COPY, DMA_FILL, ZXN_DMAGO; PRINT scrolling, line input: + ZXN_SCROLL, ZXN_PUTATR, ZXN_GETLINE; + SPR_UPDATE, SPR_STATUS, MOUSE, CLS, BORDER; #MODULE: + ZXN_MODULE; NEX: + SLANGINIT__NEX, STOP__NEX, __IYCHK__NEX; __NOROM: + PRT__NOROM, GETC__NOROM, ZXN_NOROM_ISR, ZXN_FONT, ZXN_KEYMAP; __LOWRAM: + the IDE's SLANGINIT__LOWRAM, slang's ZXN_LOWRAM_RST8, SLANGINIT__NEX__LOWRAM, __LOWRAMON, __START, __NEXSTART
        self.assertEqual(slb.npieces, len(library.pieces))
        in_blocks = [f for b in library.blocks for f in b.fragments]
        self.assertCountEqual(in_blocks, library.fragments)
        for fragment in library.fragments:
            self.assertIn(fragment.label.upper(), library.names)

    def test_known_warnings_only(self):
        # Before SLANG-compiler 5b9b6ce, NOTHL named a fragment that does not
        # exist (OPEQHLDE) and fell through into OPEQHL without naming it.
        # Either way the piece keeps OPEQHL right after it.
        library, _ = full()
        self.assertIn(sorted(library.warnings), ([], [
            "NOTHL falls through into OPEQHL without @calls",
            "NOTHL: @calls OPEQHLDE is not in the library"]))
        self.assertIn(piece(library, "OPEQHL").index, piece(library, "NOTHL").deps)

    def test_name_table_round_trip(self):
        # the entries and the data labels; a code label that is
        # no entry is not in the SLB
        library, slb = full()
        kept = 0
        for name, (index, offset, fragment) in library.names.items():
            entry = slb.lookup(name)
            if fragment is None and name.upper() not in library.data:
                self.assertIsNone(entry, name)
                continue
            kept += 1
            self.assertIsNotNone(entry, name)
            self.assertEqual(entry[:2], (index, offset), name)
            self.assertEqual(bool(entry[2] & libpack.FLAG_ENTRY), fragment is not None, name)
        self.assertEqual(slb.nentries, kept)
        self.assertIsNone(slb.lookup("NO_SUCH_NAME"))

    def test_slb_pieces_match(self):
        library, slb = full()
        for p in library.pieces:
            read = slb.piece(p.index)
            self.assertEqual(read["code"], p.code)
            self.assertEqual(list(read["relocs"]), p.relocs)
            self.assertEqual(set(read["deps"]), p.deps)


class RuntimeRevision(unittest.TestCase):
    def test_older_runtime_stops_the_build(self):
        # the configured runtime has what the samples need; a runtime without
        # one of them (as before SLANG-compiler da649ac, 07d3d78 for
        # DMA_COPY, or 6505f0f for INKEY(1)'s key repeat) is refused, naming the commit
        runtime = libpack.runtime_dir()
        build.check_zxn_runtime(runtime)
        self.assertIn(("libzxn_base.asm", "DMA_COPY", "07d3d78"), build.ZXN_RUNTIME_NEEDS)
        self.assertIn(("libzxn_input.asm", "ZXN_FRAMETICK", "6505f0f"), build.ZXN_RUNTIME_NEEDS)
        for file, name, commit in build.ZXN_RUNTIME_NEEDS:
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix="runtime-") as temp:
                for other in {f for f, _, _ in build.ZXN_RUNTIME_NEEDS}:
                    shutil.copy(runtime / other, temp)
                path = Path(temp) / file
                path.write_text(path.read_text(encoding="utf-8").replace(f"; @name {name}\n", "; @name OLD\n"),
                                encoding="utf-8")
                with self.assertRaisesRegex(ValueError, f"no {name}: the runtime is older than SLANG-compiler {commit}"):
                    build.check_zxn_runtime(temp)


    def test_msx_runtime_before_the_vdp_stops_the_build(self):
        # msx2's SLB takes libmsx_vdp and VDP_BLOAD (SLANG-compiler 7e19ea6:
        # the samples MSX2VDP.SL, MSX2PIC.SL), with the exit's R#8 put back
        # (VDPR8, 10259ca) and the key buffer emptied at the end (MSX2RESTORE,
        # d0a2b10); a runtime without them is refused (the msx tests skip,
        # saying so)
        runtime = libpack.runtime_dir()
        build.check_msx_runtime(runtime)
        cases = {"no libmsx_vdp.asm": ("libmsx_vdp.asm", None),
                 "no VDP_CIRCLE": ("libmsx_vdp.asm", ("; @name VDP_CIRCLE\n", "; @name OLD\n")),
                 "no VDP_BLOAD": ("libmsx2_file.asm", ("; @name VDP_BLOAD\n", "; @name OLD\n")),
                 "no VDPR8": ("libmsx_vdp.asm", ("VDPR8", "VDPOLD")),
                 "no flush": ("libmsx2_base.asm", ("LD ($F3FA),HL\n", ""))}
        for case, (file, change) in cases.items():
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="runtime-") as temp:
                copy = Path(temp) / "runtime"
                shutil.copytree(runtime, copy)
                path = copy / file
                if change is None:
                    path.unlink()
                else:
                    text = path.read_text(encoding="utf-8")
                    self.assertIn(change[0], text)
                    path.write_text(text.replace(change[0], change[1]), encoding="utf-8")
                want = {"no VDPR8": "no VDPR8: the runtime is older than SLANG-compiler 10259ca",
                        "no flush": r"MSX2RESTORE leaves the key buffer: the runtime is older than SLANG-compiler d0a2b10"
                        }.get(case, "no VDP_CIRCLE: the runtime is older than SLANG-compiler 7e19ea6")
                with self.assertRaisesRegex(SystemExit, want):
                    build.check_msx_runtime(copy)

    def test_x1_runtime_before_the_fopen_fix_stops_the_build(self):
        # FOPEN puts FCB+14-15 to 0 (SLANG-compiler 768821d). The FOPEN the X1
        # pack takes must hold the clears; one without them (as before it) is
        # refused by the X1 build itself (tools/dist.py's too) before anything
        # is written
        runtime = libpack.runtime_dir()
        build.check_x1_runtime(runtime)
        text = (runtime / "liblsx_file.asm").read_text(encoding="utf-8")
        end = r"[ \t]*(?:;[^\n]*)?\n"      # (spaces and a comment, as the guard reads them)
        ld0, inc = r"[ \t]*LD[ \t]*\(HL\)[ \t]*,[ \t]*0" + end, r"[ \t]*INC[ \t]+HL" + end
        found = list(re.finditer(ld0 + "(" + inc + inc + ld0 + inc + ld0 + ")", text, re.I))
        self.assertEqual(len(found), 1)
        clears = found[0].group(1)
        old = text.replace(clears, "", 1)
        spaced = "  INC  HL\nINC HL ; +14\nLD (HL) , 0\n\tINC HL\nLD  (HL),  0\n"
        cases = {   # name: (liblsx_file.asm, a later file's tail, refused)
            "old": (old, "", True),
            "spaces": (text.replace(clears, spaced, 1), "", False),
            "in an #if not taken": (text.replace(clears, "#if exists NO_SUCH_NAME_X1\n" + clears + "#endif\n", 1),
                                    "", True),
            "in an unused macro": (text.replace(clears, "CLEARS14 MACRO\n" + clears + "ENDM\n", 1), "", True),
            "in the next fragment": (old.replace("; @name FCLOSE\n", "  ; @name FCLOSE\n" + clears, 1), "", True),
            "a later file's FOPEN": (text, "\n; @name FOPEN\nRET\n", True),
        }
        self.assertIn("; @name FCLOSE\n", text)
        later = libpack.ENV_FILES["x1"][-1]
        for case, (body, tail, refused) in cases.items():
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="runtime-") as temp:
                copy = Path(temp) / "runtime"
                shutil.copytree(runtime, copy)
                (copy / "liblsx_file.asm").write_text(body, encoding="utf-8")
                (copy / later).write_text((copy / later).read_text(encoding="utf-8") + tail, encoding="utf-8")
                if not refused:
                    build.check_x1_runtime(copy)
                    continue
                out = Path(temp) / "out"
                with self.assertRaisesRegex(ValueError, "FOPEN leaves FCB\\+14-15: the runtime is older"):
                    build.build_x1("no-assembler", out, runtime=copy)
                self.assertFalse(out.exists())

    def test_x1_runtime_before_lsxwork_stops_the_build(self):
        # INKEY(0)'s first call keeps the read of the key held at LSXWORK+92H
        # on every LSX-Dodgers (SLANG-compiler 7ca81a4: LSXWORK's high byte
        # into the patched LD A,(nn)). A runtime without it (the read kept
        # for 1.62c and 1.63 only, at EE92H; and no LSXWORK for the IDE's
        # SLANGINIT to put) is refused by the X1 build before anything is written
        runtime = libpack.runtime_dir()
        build.check_x1_runtime(runtime)
        text = (runtime / "liblsx_base.asm").read_text(encoding="utf-8")
        found = list(re.finditer(r"^[ \t]*LD[ \t]+A[ \t]*,[ \t]*\(LSXWORK\+1\)[ \t]*(?:;[^\n]*)?\n", text, re.M | re.I))
        self.assertEqual(len(found), 1)
        cases = {   # name: (liblsx_base.asm, refused)
            "old": (text.replace(found[0].group(0), "LD A,$EE\n", 1), True),
            "spaces": (text.replace(found[0].group(0), "  ld  a , ( lsxwork+1 )\n", 1), False),
            "in an #if not taken": (text.replace(found[0].group(0), "#if exists NO_SUCH_NAME_X1\n"
                                                 + found[0].group(0) + "#endif\n", 1), True),
        }
        for case, (body, refused) in cases.items():
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="runtime-") as temp:
                copy = Path(temp) / "runtime"
                shutil.copytree(runtime, copy)
                (copy / "liblsx_base.asm").write_text(body, encoding="utf-8")
                if not refused:
                    build.check_x1_runtime(copy)
                    continue
                out = Path(temp) / "out"
                with self.assertRaisesRegex(ValueError, "INKEY\\(0\\) does not read a key held through LSXWORK"
                                            ".*older than SLANG-compiler 7ca81a4"):
                    build.build_x1("no-assembler", out, runtime=copy)
                self.assertFalse(out.exists())

    def test_x1_runtime_reading_0001h_stops_the_build(self):
        # While a program runs in the IDE, (0001H) is the IDE's gate: only the
        # pieces the IDE replaces (SLANGINIT, sGETL: lib/x1_ide.asm) may read
        # it. A piece the IDE takes as it is that reads it (to find LSX's work
        # area again, as WIDTH did before SLANG-compiler 7ca81a4) is refused
        runtime = libpack.runtime_dir()
        build.check_x1_runtime(runtime)
        print_asm = (runtime / "libx1_print.asm").read_text(encoding="utf-8")
        reads = list(re.finditer(r"^LD\s+HL\s*,\s*\(LSXWORK\)[^\n]*\n(?=LD\s+L\s*,\s*\$B0)", print_asm, re.M | re.I))
        self.assertEqual(len(reads), 1)                 # (WIDTH's, for LSX's CRTC table)
        cases = {   # name: (file, its text, refused)
            "WIDTH": ("libx1_print.asm", print_asm.replace(reads[0].group(0), "LD HL,($0001)\n", 1), True),
            "spaces, 0001H": ("libx1_print.asm", print_asm.replace(reads[0].group(0), "  ld  hl , ( 0001h )\n", 1),
                              True),
            "a write": ("libx1_print.asm", print_asm.replace(reads[0].group(0), "LD ($0001),HL\nLD HL,(LSXWORK)\n", 1),
                        False),
            "0010H": ("libx1_print.asm", print_asm.replace(reads[0].group(0), "LD HL,($0010)\nLD HL,(LSXWORK)\n", 1),
                      False),
            "in an #if not taken": ("libx1_print.asm", print_asm.replace(
                reads[0].group(0), "#if exists NO_SUCH_NAME_X1\nLD HL,($0001)\n#endif\n" + reads[0].group(0), 1), False),
        }
        for case, (file, body, refused) in cases.items():
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="runtime-") as temp:
                copy = Path(temp) / "runtime"
                shutil.copytree(runtime, copy)
                (copy / file).write_text(body, encoding="utf-8")
                if not refused:
                    build.check_x1_runtime(copy)
                    continue
                out = Path(temp) / "out"
                with self.assertRaisesRegex(ValueError, "libx1_print.asm: WIDTH reads 0001H, which is the IDE's gate"):
                    build.build_x1("no-assembler", out, runtime=copy)
                self.assertFalse(out.exists())

class L2HandChecked(unittest.TestCase):
    def test_relocations_of_a_small_fragment(self):
        library = small({"t.asm": """
            ; @name AA
            LD HL,.data
            LD DE,(.data)
            CALL EXT+3
            DW .data,EXT
            RET
            .data
            DB 1,2

            ; @name EXT
            RET
            """})
        a, ext = piece(library, "AA"), piece(library, "EXT")
        self.assertEqual(a.code[:3], bytes((0x21, 15, 0)))
        self.assertEqual(a.relocs, [1, 5, 10])
        self.assertEqual(sorted(a.externs), [(8, "piece", ext.index, 3), (12, "piece", ext.index, 0)])
        self.assertEqual(a.deps, {ext.index})
        code, place, _, _, _ = libpack.link(libpack.Slb(libpack.write_slb(library)), ["AA"],
                                            0x8000, 0xD000, LINKER, {})
        for at in (1, 5, 10):
            self.assertEqual(struct.unpack_from("<H", code, at)[0], 0x800F, at)
        self.assertEqual(struct.unpack_from("<H", code, 8)[0], place[ext.index] + 3)

    def test_jr_between_pieces(self):
        # B is not used: the JR from A to C is recomputed over the gap.
        library = small({"t.asm": """
            ; @name AA
            JR CC
            ; @name BB
            NOP
            NOP
            RET
            ; @name CC
            RET
            """})
        a, c = piece(library, "AA"), piece(library, "CC")
        self.assertEqual(a.externs, [(1, "rel8", c.index, 0)])
        code, place, _, _, _ = libpack.link(libpack.Slb(libpack.write_slb(library)), ["AA"],
                                            0x8000, 0xD000, LINKER, {})
        self.assertEqual(sorted(place), [a.index, c.index])
        self.assertEqual(code, bytes((0x18, 0x00, 0xC9)))


class L3Refused(unittest.TestCase):
    BASE = """
        ; @name EXT
        RET
        ; @name EXT2
        RET
        ; @name T
        {line}
        RET
        """

    def refused(self, line):
        with self.assertRaises(libpack.PackError) as caught:
            small({"t.asm": self.BASE.format(line=line)})
        return str(caught.exception)

    def test_forms(self):
        for line in ("LD A,HIGH(EXT)", "LD A,LOW(EXT)", "DB EXT", "DB LOW(EXT),HIGH(EXT)",
                     "LD HL,EXT+EXT2", "LD A,(EXT>>8)", "LD A,HIGH(EXT+0100H)",
                     "LD HL,EXT*2", "LD HL,-EXT", "CP LOW(.x)\n.x"):
            with self.subTest(line=line):
                self.assertIn("refused", self.refused(line))

    def test_accepted_forms(self):
        for line in ("LD HL,EXT", "LD HL,EXT+3", "LD HL,3+EXT", "LD (EXT-1),A", "LD IX,EXT",
                     "LD BC,(EXT)", "JP NZ,EXT", "DW EXT,EXT2+1", "LD A,HIGH(1234H)"):
            with self.subTest(line=line):
                small({"t.asm": self.BASE.format(line=line)})

    def test_jr_out_of_the_block(self):
        message = self.refused("JR MAIN")
        self.assertIn("E0003", message)              # out of range when assembled
        with self.assertRaises(libpack.PackError) as caught:
            small({"a.asm": "; @name AA\nJR BB\n", "b.asm": "; @name BB\nRET\n"})
        self.assertIn("across files", str(caught.exception))

    def test_disagreement_stops(self):
        # A scan that misses a word must be caught by the cross-check.
        original = libpack.scan_block

        def lossy(*args):
            expected, refusals, jumps = original(*args)
            if expected:
                expected.pop(min(expected))
            return expected, refusals, jumps

        libpack.scan_block = lossy
        try:
            message = self.refused("LD HL,EXT")
        finally:
            libpack.scan_block = original
        self.assertIn("disagree", message)

    def test_unresolved_symbol(self):
        with self.assertRaises(libpack.PackError) as caught:
            small({"t.asm": "; @name T\nCALL NOWHERE\nRET\n"})
        self.assertIn("NOWHERE", str(caught.exception))


class L4Override(unittest.TestCase):
    def test_ide_fragments_win(self):
        library, slb = full()
        fopen = piece(library, "FOPEN")
        orig = piece(library, "FOPEN__ORIG")
        self.assertEqual(fopen.fragment.file, "zxn_ide.asm")
        self.assertEqual(orig.fragment.file, "libzxn_file.asm")
        self.assertEqual(fopen.code[:2], bytes((0x3E, 0x01)))      # LD A,1 (RT_CRIT)
        self.assertIn(orig.index, fopen.deps)
        _, place, _, _, _ = libpack.link(slb, ["FOPEN"], 0x8000, 0xD000, LINKER, {})
        self.assertIn(orig.index, place)
        self.assertIn(piece(library, "__RTEXIT").index, place)

    def test_signature_is_inherited(self):
        # FOPEN in lib/zxn_ide.asm gives no @param_count: the original's
        # signature stays on the public name.
        library, slb = full()
        orig = piece(library, "FOPEN__ORIG").fragment
        entry = slb.lookup("FOPEN")
        self.assertEqual(entry[3], int(orig.meta.get("param_count", "0")))
        library = small({"t.asm": "; @name FUNF\n; @param_count 2\n; @function_type Machine\n"
                                  "; @stack_cleanup callee\n; @alias FUNA\nLD A,1\nRET\n"},
                        override="; @name FUNF\n; @calls FUNF__ORIG\nCALL FUNF__ORIG\nRET\n")
        slb = libpack.Slb(libpack.write_slb(library))
        for name in ("FUNF", "FUNA"):
            index, offset, flags, params = slb.lookup(name)
            self.assertEqual(index, piece(library, "FUNF").index, name)
            self.assertEqual(params, 2, name)
            self.assertTrue(flags & libpack.FLAG_MACHINE and flags & libpack.FLAG_CALLEE, name)

    def test_assembler_stems_are_unique(self):
        import concurrent.futures
        with tempfile.TemporaryDirectory() as tmp:
            asm = libpack.Assembler(build.find_assembler(None), tmp)
            stems = []
            original = libpack.subprocess.run

            def record(command, **kwargs):
                stems.append(command[2])
                return original(command, **kwargs)

            libpack.subprocess.run = record
            try:
                with concurrent.futures.ThreadPoolExecutor(4) as pool:
                    list(pool.map(lambda _: asm.run(" ORG 0\n NOP\n", {}), range(8)))
            finally:
                libpack.subprocess.run = original
            self.assertEqual(len(set(stems)), 8)

    def test_unused_original_is_dropped(self):
        library, _ = full()
        self.assertEqual(piece(library, "STOP").fragment.file, "zxn_ide.asm")
        self.assertNotIn("STOP__ORIG", library.names)

    def test_small_override(self):
        library = small({"t.asm": "; @name FUNF\nLD A,1\nRET\n; @name FUNG\nCALL FUNF\nRET\n"},
                        override="; @name FUNF\n; @calls FUNF__ORIG\nCALL FUNF__ORIG\nRET\n")
        f, orig, g = piece(library, "FUNF"), piece(library, "FUNF__ORIG"), piece(library, "FUNG")
        self.assertEqual(f.fragment.file, "ide.asm")
        self.assertEqual(orig.code, bytes((0x3E, 1, 0xC9)))
        self.assertIn(f.index, g.deps)                 # callers get the new F


class L4Variants(unittest.TestCase):
    """X__NOROM (CONST __NOROM = 1): the linker reads X from its record."""

    def test_pairs(self):
        library, slb = full()
        self.assertEqual([(library.pieces[x].name, library.pieces[v].name, bit) for x, v, bit in library.variants],
                         [("PRT", "PRT__NOROM", 1), ("GETC", "GETC__NOROM", 1),
                          ("SLANGINIT", "SLANGINIT__LOWRAM", 2),
                          ("SLANGINIT__NEX", "SLANGINIT__NEX__LOWRAM", 2)])
        self.assertNotIn("SLANGINIT__NOROM", library.names)        # the IDE's SLANGINIT wins
        self.assertEqual(piece(library, "SLANGINIT__LOWRAM").fragment.file, "zxn_ide.asm")
        self.assertEqual(piece(library, "ZXN_LOWRAM_RST8").fragment.file, "libzxn_norom.asm")  # slang #281
        self.assertEqual(slb.variants, [tuple(t) for t in library.variants])

    def test_link_puts_the_variant_in_place(self):
        library, slb = full()
        prt, new = piece(library, "PRT"), piece(library, "PRT__NOROM")
        for norom in (False, True):
            code, place, _, _, _ = libpack.link(slb, ["PCHR"], 0x8000, 0xD000, LINKER, {},
                                                variants=1 if norom else 0)
            order = sorted(place, key=place.get)
            after = order[order.index(prt.index) + 1] if order[-1] != prt.index else None
            end = place[after] if after is not None else 0x8000 + len(code)
            self.assertEqual(end - place[prt.index], len((new if norom else prt).code), norom)
            self.assertNotIn(new.index, place)
            self.assertEqual(piece(library, "ZXN_FONT").index in place, norom)
            self.assertEqual(piece(library, "GETLOCADR").index in place, not norom)

    def test_rules(self):
        with self.assertRaises(libpack.PackError) as caught:
            small({"t.asm": "; @name FUNF__NOROM\nRET\n"})
        self.assertIn("FUNF__NOROM has no FUNF", str(caught.exception))
        base = "; @name FUNF\nRET\nINNER:\nRET\n; @name FUNG\nCALL INNER\nRET\n"
        with self.assertRaises(libpack.PackError) as caught:
            small({"t.asm": base, "n.asm": "; @name FUNF__NOROM\nLD A,1\nRET\n"})
        self.assertIn("INNER points inside FUNF", str(caught.exception))
        with self.assertRaises(libpack.PackError) as caught:
            small({"t.asm": "; @name FUNF\n; @param_count 1\nRET\n",
                   "n.asm": "; @name FUNF__NOROM\nLD A,1\n; @name FUNH\nRET\n"})
        self.assertIn("FUNF__NOROM: not a block of its own", str(caught.exception))
        self.assertIn("FUNF__NOROM: called differently from FUNF", str(caught.exception))
        library = small({"t.asm": "; @name FUNF\nRET\n", "n.asm": "; @name FUNF__NOROM\nLD A,1\nRET\n"},
                        override="; @name FUNF\nLD A,2\nRET\n")
        self.assertNotIn("FUNF__NOROM", library.names)
        self.assertEqual(library.variants, [])


class L5Library(unittest.TestCase):
    def test_fallthrough(self):
        library, _ = full()
        falls = [f for f in library.fragments if library.falls[f.order]]
        empty = [f.name for f in falls if not any(libpack.parse_line(l).mnemonic for l in f.code)]
        self.assertEqual(len(falls) - len(empty), 17)                 # FLOGY no longer falls into FLOG
        self.assertEqual(sorted(empty), ["NOTHL", "SLSHIFTHLDE"])
        for fragment in falls:
            nxt = library.pieces[fragment.order + 1]
            self.assertIn(nxt.index, library.pieces[fragment.order].deps, fragment.name)
            block = next(b for b in library.blocks if fragment in b.fragments)
            self.assertIn(nxt.fragment, block.fragments)

    def test_cross_fragment_jr(self):
        library, _ = full()
        jumps = [(b, pos, ident, fr) for b in library.blocks for pos, ident, fr in getattr(b, "jumps", [])
                 if library.names[ident.upper()][0] != fr.order]
        self.assertEqual(len(jumps), 18)     # PCHR's JR NZ,PRT (17 while lib/zxn_ide.asm replaced PCHR)
        for block, _, ident, fragment in jumps:
            target = library.pieces[library.names[ident.upper()][0]].fragment
            self.assertIn(target, block.fragments)

    def test_user_symbol(self):
        library, slb = full()
        with self.assertRaises(libpack.PackError) as caught:
            libpack.link(slb, ["VSYNC_JP"], 0x8000, 0xD000, LINKER, {})
        self.assertIn("VSYNC_PROC", str(caught.exception))
        code, place, _, _, _ = libpack.link(slb, ["VSYNC_JP"], 0x8000, 0xD000, LINKER,
                                            {"VSYNC_PROC": 0x8123})
        self.assertEqual(code[:3], bytes((0xC3, 0x23, 0x81)))

    def test_labels_inside_other_pieces(self):
        # e.g. FCOS jumps into the middle of another piece: a dependency.
        library, _ = full()
        inner = [(p, t, a) for p in library.pieces for _, k, t, a in p.externs
                 if k == "piece" and a != 0]
        self.assertTrue(inner)
        for p, target, _ in inner:
            self.assertIn(target, p.deps)

    def test_if_exists(self):
        # Both f24add and f24mul carry return_CDE in their #else part: each
        # stays self-contained, and the second copy is renamed.
        library, _ = full()
        add, mul = piece(library, "f24add"), piece(library, "f24mul")
        self.assertNotIn(add.index, mul.deps)
        self.assertEqual(library.names["RETURN_CDE"][0], add.index)
        self.assertEqual(library.names["RETURN_CDE__F24MUL"][0], mul.index)

    def test_init_code(self):
        library, slb = full()
        code, place, works, inits, _ = libpack.link(slb, ["RND"], 0x8000, 0xD000, LINKER, {})
        init = piece(library, "RND_INITIALIZE")
        self.assertEqual(inits, [place[init.index]])
        self.assertEqual(init.code[-1], 0xC9)
        self.assertIn("RND_SEED1", works)

    @unittest.skipUnless(SLANGC.is_file(), "slangc (net8) not found")
    def test_sizes_against_slangc(self):
        library, slb = full()
        examples = SLANG_HOME / "examples/zxn"
        with tempfile.TemporaryDirectory(prefix="slangc-") as temp:
            work = Path(temp)
            shutil.copytree(examples, work / "zxn")
            (work / "zxn/HELLO.SL").write_text('MAIN()\nBEGIN\n  PRINT("HELLO",/);\nEND;\n')
            env = dict(os.environ, DOTNET_ROOT=os.environ.get("DOTNET_ROOT", str(Path.home() / ".dotnet")),
                       SLANG_HOME=str(SLANG_HOME))
            for name, source, limit in (("HELLO", "HELLO.SL", 0.10),
                                        ("GAME", "game_nomusic.sl", 0.10)):
                with self.subTest(program=name):
                    out = work / "zxn" / f"{name}.ASM"      # INCLUDEs are relative
                    result = subprocess.run([str(SLANGC), "-E", "zxn", "-o", str(out),
                                             str(work / "zxn" / source)], env=env,
                                            capture_output=True, text=True)
                    if result.returncode:
                        self.skipTest("slangc does not run: " + result.stderr[-200:])
                    subprocess.run([build.find_assembler(None), "-i", out.name, "-bin", "o.bin",
                                    "-sym", "o.sym", "-f"], cwd=out.parent, check=True,
                                   capture_output=True)
                    sym = {k.upper(): v for k, v in build.symbols(out.parent / "o.sym").items()}
                    theirs = sym["SLANG_PROG_END"] - sym["RUNTIME_INIT"]
                    text = out.read_text(encoding="utf-8")
                    section = text.split("=== Runtime Functions ===")[1].split("SLANG_PROG_END")[0]
                    names = [n for n in re.findall(r"^([A-Za-z_]\w*):", section, re.M)
                             if (slb.lookup(n) or (0, 0, 0, 0))[2] & libpack.FLAG_ENTRY]
                    code, _, _, inits, _ = libpack.link(slb, names, 0x8000, 0xD000, LINKER,
                                                        {"VSYNC_PROC": 0x8000})
                    ours = len(code) + 1 + 3 * len(inits)       # + RUNTIME_INIT
                    self.assertLessEqual(abs(ours - theirs), theirs * limit, (ours, theirs))


class L6SlangHome(unittest.TestCase):
    """Nothing is guessed: without $SLANG_HOME (or $SLANG_RUNTIME), or with
    one that is not there, the tools and the tests stop naming it."""

    def run_python(self, args, env):
        clean = {k: v for k, v in os.environ.items() if k not in ("SLANG_HOME", "SLANG_RUNTIME")}
        return subprocess.run([sys.executable, "-B", *args], env={**clean, **env}, cwd=ROOT,
                              capture_output=True, text=True)

    def test_stops_naming_it(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            cases = (({}, "SLANG_HOME is not set"),
                     ({"SLANG_HOME": str(out)}, f"SLANG_HOME is not a directory: {out}"),
                     ({"SLANG_HOME": temp}, f"SLANG_HOME: no runtime at {temp}/runtime"),
                     ({"SLANG_HOME": str(SLANG_HOME), "SLANG_RUNTIME": str(out)},
                      f"SLANG_RUNTIME: no runtime at {out}"))
            tools = (["tools/build.py", "--output", str(out)],
                     ["tools/libpack.py", "--output", str(out / "SLANGZXN.SLB")],
                     ["tools/dist.py", "--output", str(out)],
                     ["-c", "import sys; sys.path.insert(0, 'tests'); import harness; harness.setup()"])
            for tool in tools:
                for env, message in cases:
                    with self.subTest(tool="harness" if tool[0] == "-c" else tool[0], env=env):
                        result = self.run_python(tool, dict(env, SLANGIDE_BUILD=str(out)))
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(message, result.stderr)
                        self.assertFalse(out.exists())

    def test_relative_is_made_absolute(self):
        # the tests run slangc and slangbuild from other folders
        here = Path.cwd()
        relative = os.path.relpath(SLANG_HOME, here)
        with mock.patch.dict(os.environ, {"SLANG_HOME": relative, "SLANG_RUNTIME": ""}):
            self.assertEqual(libpack.slang_home(), SLANG_HOME)
            self.assertEqual(libpack.runtime_dir(), SLANG_HOME / "runtime")
        with mock.patch.dict(os.environ, {"SLANG_RUNTIME": os.path.join(relative, "runtime")}):
            self.assertEqual(libpack.runtime_dir(), SLANG_HOME / "runtime")
        result = self.run_python(["-c", "import sys; sys.path.insert(0, 'tests'); import harness; "
                                  "print(harness.SLANG_HOME, harness.SLANGC, sep='\\n')"],
                                 {"SLANG_HOME": os.path.relpath(SLANG_HOME, ROOT), "SLANGC": "x/slangc"})
        self.assertEqual(result.stdout.split(), [str(SLANG_HOME), str(ROOT / "x/slangc")], result.stderr)


class L7Conditions(unittest.TestCase):
    def test_a_name_both_branches_define(self):
        # #IF / #ELSE both define X: a later #IF sees the
        # taken branch's X, not the one written last
        source = """; @name FIRST
#IF ENV_TYPE == 1
X EQU 1
#ELSE
X EQU 2
#ENDIF
RET
; @name SECOND
#IF X == 1
LD A,1
#ELSE
LD A,2
#ENDIF
RET
"""
        with tempfile.TemporaryDirectory(prefix="libpack-if-") as temp:
            (Path(temp) / "T.ASM").write_text(source, encoding="utf-8")
            for env, want in (({"ENV_TYPE": 1}, "LD A,1"), ({"ENV_TYPE": 2}, "LD A,2")):
                with self.subTest(env=env):
                    fragments = libpack.load_library(Path(temp), ("T.ASM",), None, env)
                    second = next(f for f in fragments if f.name == "SECOND")
                    self.assertEqual([l.strip() for l in second.code if l.strip()], [want, "RET"])


    def test_if_exists_and_a_later_condition(self):
        # "#if exists" decides which X a later #IF sees, as it
        # decides the code
        source = """; @name Y
RET
; @name FIRST
#if exists Y
X EQU 1
#else
X EQU 2
#endif
RET
; @name SECOND
#IF X == 1
LD A,1
#ELSE
LD A,2
#ENDIF
RET
"""
        with tempfile.TemporaryDirectory(prefix="libpack-if-") as temp:
            (Path(temp) / "T.ASM").write_text(source, encoding="utf-8")
            fragments = libpack.load_library(Path(temp), ("T.ASM",), None, {"ENV_TYPE": 1})
            second = next(f for f in fragments if f.name == "SECOND")
            self.assertEqual([l.strip() for l in second.code if l.strip()], ["LD A,1", "RET"])

    def test_what_falls_into_a_left_out_fragment_is_left_out(self):
        # A runs on into B; B goes (ALIGN 3: not a power of 2): A goes too, not
        # on into C
        source = "; @name A\nLD A,1\n; @name B\nALIGN 3\nRET\n; @name C\nRET\n"
        with tempfile.TemporaryDirectory(prefix="libpack-fall-") as temp:
            (Path(temp) / "T.ASM").write_text(source, encoding="utf-8")
            bad = libpack.broken_fragments(libpack.load_library(Path(temp), ("T.ASM",), None, {}))
        self.assertEqual(sorted(bad), ["A", "B"])
        self.assertEqual(bad["A"], "falls into B")


    def pack_text(self, source):
        """SOURCE as an env's runtime file, through pack() -> the library."""
        with tempfile.TemporaryDirectory(prefix="libpack-env-") as temp:
            (Path(temp) / "T.ASM").write_text(source, encoding="utf-8")
            return libpack.pack(Path(temp), None, ("T.ASM",), None, env={"ENV_TYPE": 1})

    def test_an_equ_of_a_work(self):
        # (SOROBAN's SORO_HEIHOUKON EQU SORO_VAR_Y): the uses of
        # NAME EQU W [+ n] are W [+ n]; the linker fills them as W's
        library = self.pack_text("; @name U1\n; @works W0:2,W:8\nAW EQU W\nBW EQU W+2\n"
                                 "LD HL,AW\nLD DE,BW+1\nLD (AW),HL\nLD HL,AW+8-1\nLD BC,(BW)\nRET\n")
        slb = libpack.Slb(libpack.write_slb(library))
        code, place, works, _, _ = libpack.link(slb, ["U1"], 0x8000, 0xC000, {}, {})
        w = next(v for k, v in works.items() if k.upper() == "W")
        at = place[0] - 0x8000
        word = lambda i: code[at + i] | code[at + i + 1] << 8
        self.assertEqual((code[at], word(1)), (0x21, w))                  # LD HL,AW
        self.assertEqual((code[at + 3], word(4)), (0x11, w + 3))          # LD DE,BW+1
        self.assertEqual((code[at + 6], word(7)), (0x22, w))              # LD (A),HL
        self.assertEqual((code[at + 9], word(10)), (0x21, w + 7))         # LD HL,A+8-1
        self.assertEqual(code[at + 12:at + 14], b"\xED\x4B")             # LD BC,(B)
        self.assertEqual(word(14), w + 2)
        for name in ("AW", "BW"):
            self.assertNotIn(name, library.names)

    def test_an_equ_of_a_work_plus_a_number_not_added(self):
        # B EQU W+2 where B is not just added to (B*2): the fragment is left out
        # (and a caller of it, before the rest is packed)
        library = self.pack_text("; @name U0\nRET\n; @name U1\n; @works W:8\nBW EQU W+2\nLD HL,BW*2\nRET\n"
                                 "; @name U2\n; @calls U1\nCALL U1\nRET\n")
        self.assertIn("U0", library.names)
        self.assertNotIn("U1", library.names)
        self.assertNotIn("U2", library.names)
        # #if exists of an alias (read before the EQU goes); an
        # alias used by @init_code only
        library = self.pack_text("; @name U0\nRET\n; @name U1\n; @works W:8\nAW EQU W\nLD HL,AW\nRET\n"
                                 "; @name U2\n#if exists AW\nLD A,1\n#endif\nRET\n")
        for name in ("U0", "U1", "U2"):
            self.assertIn(name, library.names)
        library = self.pack_text("; @name U0\nRET\n; @name U1\n; @works W:8\n; @init_code\nLD HL,AW\nRET\n"
                                 "; @end_init\nAW EQU W\nRET\n")
        self.assertIn("U1", library.names)
        # an alias named as a register (LD A,1 is the register)
        library = self.pack_text("; @name U0\nRET\n; @name U1\n; @works W:8\nA EQU W\nLD HL,A\nLD A,1\nRET\n")
        self.assertIn("U0", library.names)
        self.assertNotIn("U1", library.names)

    def test_names_the_slb_keeps(self):
        # entries (and @alias), data labels (DB DW DS on the line
        # or the next instruction's line); not the other code labels
        library = self.pack_text("; @name U1\n; @alias Q1\nLD HL,BUF\nCALL INNER\nRET\nINNER:\nNOP\n"
                                 ".loc:\nRET\nBUF:\nDS 4\nTBL: DW BUF\nMSG:\n.x:\nDB 1\n"
                                 "CODE2:\nLD A,(BUF)\nRET\nK EQU 5\n")
        slb = libpack.Slb(libpack.write_slb(library))
        for name in ("U1", "Q1", "BUF", "TBL", "MSG"):
            self.assertIsNotNone(slb.lookup(name), name)
        for name in ("INNER", "CODE2"):
            self.assertIn(name, library.names)
            self.assertIsNone(slb.lookup(name), name)
        self.assertIsNone(slb.lookup("K"))
        self.assertEqual(slb.lookup("BUF")[:2], library.names["BUF"][:2])

    def test_align_in_a_piece(self):
        # ALIGN inside a piece (after data, before a label it
        # refers to): the piece starts at a multiple of its largest ALIGN, the
        # padding is kept from its start, its label and words follow it
        library = self.pack_text("; @name U1\nLD A,1\nRET\n"
                                 "; @name U2\nLD HL,TBL\nRET\nALIGN 256\nTBL:\nDB 1,2\nALIGN 4\nTB2:\nDW TB2\nRET\n"
                                 "; @name U3\n; @works BIG:300\n; @works_align 256\nLD HL,BIG\nRET\n")
        slb = libpack.Slb(libpack.write_slb(library))
        self.assertEqual(slb.piece(1)["align"], 256)
        code, place, works, _, _ = libpack.link(slb, ["U1", "U2", "U3"], 0x8001, 0xC001, {}, {})
        self.assertEqual(place[1] % 256, 0)
        self.assertGreater(place[1], place[0])
        p2 = code[place[1] - 0x8001:]
        tbl = place[1] + 256
        self.assertEqual(p2[0:3], bytes((0x21, tbl & 255, tbl >> 8)))       # LD HL,TBL
        self.assertEqual(p2[256:258], b"\x01\x02")
        self.assertEqual(p2[260:262], bytes(((tbl + 4) & 255, (tbl + 4) >> 8)))   # DW TB2
        self.assertEqual(set(code[place[0] - 0x8001 + 3:place[1] - 0x8001]), {0})   # the gap: 0
        self.assertEqual(works["BIG"] % 256, 0)
        self.assertEqual(slb.work(0)[2], 256)

    def test_high_byte_of_an_own_label(self):
        # LD H,TBL/256 and HIGH TBL in a piece: the linker writes the
        # high byte of where its label is (kind 6)
        library = self.pack_text("; @name U1\nLD A,1\nRET\n"
                                 "; @name U2\nLD H,TBL/256\nLD D,HIGH TBL\nLD E,LOW TB2\nLD L,A\nLD A,(HL)\nRET\n"
                                 "ALIGN 256\nTBL:\nDB 5,6\nTB2:\nDB 7\nDB TB2+2\n"
                                 "; @name U3\nLD DE,U2+SIX*2\nRET\nSIX EQU 6\n")
        slb = libpack.Slb(libpack.write_slb(library))
        code, place, _, _, _ = libpack.link(slb, ["U1", "U2", "U3"], 0x80F0, 0xC000, {}, {})
        tbl = place[1] + 256
        at = place[1] - 0x80F0
        self.assertEqual((code[at + 1], code[at + 3], code[at + 5]), (tbl >> 8, tbl >> 8, (tbl + 2) & 255))
        p3 = place[2] - 0x80F0                                   # (SYM + EQU*2: a word)
        self.assertEqual(code[p3 + 1] | code[p3 + 2] << 8, place[1] + 12)
        self.assertEqual(code[tbl - 0x80F0:tbl - 0x80F0 + 2], b"\x05\x06")
        self.assertEqual(code[tbl - 0x80F0 + 3], (tbl + 4) & 255)            # (DB TB2+2)
        self.assertIn(6, [k for _, k, _, _ in slb.piece(1)["externs"]])

    def test_two_high_bytes_of_an_own_label(self):
        # STICK's mark, $0101 * (((.L >> 8) + $80) & $FF): both
        # bytes the high byte of the local label + 8000H (kind 6, twice)
        mark = "$0101 * (((.MARK >> 8) + $80) & $FF)"
        library = self.pack_text("; @name U1\nLD A,1\nRET\n"
                                 f"; @name U2\nLD A,2\n.MARK\nLD DE,{mark}\nLD HL,{mark}\nRET\n"
                                 "; @name U3\n.MARK\nRET\nDW $0101 * (((.MARK >> 8) + 3) & $FF)\n")
        slb = libpack.Slb(libpack.write_slb(library))
        self.assertEqual([k for _, k, _, _ in slb.piece(1)["externs"]].count(6), 4)
        for at in (0x7EF0, 0x80F0, 0xBFFE):                       # (label + 8000H past FFFFH too)
            with self.subTest(at=hex(at)):
                code, place, _, _, _ = libpack.link(slb, ["U1", "U2", "U3"], at, 0xC000, {}, {})
                p2, p3 = place[1] - at, place[2] - at
                want = ((place[1] + 2) >> 8) + 0x80 & 0xFF
                self.assertEqual(code[p2:p2 + 9], bytes((0x3E, 2, 0x11, want, want, 0x21, want, want, 0xC9)))
                self.assertEqual(code[p3 + 1:p3 + 3], bytes(((place[2] >> 8) + 3 & 0xFF,) * 2))

    def test_two_high_bytes_of_a_label_in_the_next_piece(self):
        # U2 falls into U3 (one block, two pieces);
        # U2's mark names U3's label: kind 6 to U3, added its place + 8000H
        library = self.pack_text("; @name U1\nLD A,1\nRET\n"
                                 "; @name U2\nLD DE,$0101 * (((U3T >> 8) + $80) & $FF)\n"
                                 "; @name U3\nNOP\nU3T:\nRET\n")
        slb = libpack.Slb(libpack.write_slb(library))
        highs = [(t, a) for _, k, t, a in slb.piece(1)["externs"] if k == 6]
        self.assertEqual(highs, [(2, 0x8001)] * 2)
        code, place, _, _, _ = libpack.link(slb, ["U1", "U2", "U3"], 0x80FE, 0xC000, {}, {})
        want = ((place[2] + 1) >> 8) + 0x80 & 0xFF
        self.assertEqual(code[place[1] - 0x80FE + 1:place[1] - 0x80FE + 3], bytes((want, want)))

    def test_two_high_bytes_of_a_label_at_an_end(self):
        # the label's piece is the one that defines it: at the
        # end of a block (no byte there), at the end of a piece that falls
        # into the next
        library = self.pack_text("; @name U1\nLD A,1\nRET\n"
                                 "; @name U2\nLD DE,$0101 * (((U2E >> 8) + $80) & $FF)\nRET\nU2E:\n"
                                 "; @name U3\nLD DE,$0101 * (((U3E >> 8) + 1) & $FF)\nU3E:\n"
                                 "; @name U4\nRET\n")
        slb = libpack.Slb(libpack.write_slb(library))
        self.assertEqual([(t, a) for _, k, t, a in slb.piece(1)["externs"] if k == 6], [(0xFFFF, 0x8004)] * 2)
        self.assertEqual([(t, a) for _, k, t, a in slb.piece(2)["externs"] if k == 6], [(0xFFFF, 0x0103)] * 2)
        code, place, _, _, _ = libpack.link(slb, ["U1", "U2", "U3"], 0x80FB, 0xC000, {}, {})
        p2, p3 = place[1] - 0x80FB, place[2] - 0x80FB
        self.assertEqual(code[p2 + 1:p2 + 3], bytes((((place[1] + 4) >> 8) + 0x80 & 0xFF,) * 2))
        self.assertEqual(code[p3 + 1:p3 + 3], bytes((((place[2] + 3) >> 8) + 1 & 0xFF,) * 2))

    def test_two_high_bytes_of_a_variants_entry(self):
        # c * 256 is not a place inside the piece: a variant's
        # entry may be named (with the variant and without)
        library = small({"t.asm": "; @name FUNG\n; @calls FUNF\nLD DE,$0101 * (((FUNF >> 8) + $80) & $FF)\n"
                                  "; @name FUNF\nRET\n",
                         "n.asm": "; @name FUNF__NOROM\nLD A,1\nRET\n"})
        self.assertEqual(len(library.variants), 1)
        slb = libpack.Slb(libpack.write_slb(library))
        funf = library.names["FUNF"][0]
        for norom in (0, 1):
            with self.subTest(norom=norom):
                code, place, _, _, _ = libpack.link(slb, ["FUNG"], 0x80F0, 0xD000, {}, {}, variants=norom)
                at = place[library.names["FUNG"][0]] - 0x80F0
                self.assertEqual(code[at + 1:at + 3], bytes(((place[funf] >> 8) + 0x80 & 0xFF,) * 2))
                f = place[funf] - 0x80F0                                  # (the variant
                self.assertEqual(code[f:f + 3] if norom else code[f:f + 1],  #  is the one placed)
                                 b"\x3E\x01\xC9" if norom else b"\xC9")

    def test_two_high_bytes_only_in_that_form(self):
        # anything else stays refused
        library = self.pack_text("; @name U0\nRET\n; @name U1\nMARK EQU U2\nLD DE,$0101 * (((MARK >> 8) + 1) & $FF)\n"
                                 "; @name U2\nRET\n")                       # (an EQU alias)
        self.assertNotIn("U1", library.names)
        for mark in ("$0102 * (((.MARK >> 8) + $80) & $FF)", "$0101 * (((.MARK >> 8) + $80) & $7F)",
                     "$0101 * (((.MARK >> 7) + $80) & $FF)", "$0101 * (((.MARK >> 8) + $80) & $FF) + 1",
                     "$0101 * (((.MARK >> 8) + FOO) & $FF)"):
            with self.subTest(mark=mark):                           # (an env's pack leaves it out)
                library = self.pack_text(f"; @name U0\nRET\n; @name U1\n.MARK\nLD DE,{mark}\nRET\nFOO EQU 1\n")
                self.assertIn("U0", library.names)
                self.assertNotIn("U1", library.names)

    def test_align_in_an_init_code(self):
        # an @init_code with ALIGN: its own piece is aligned
        library = self.pack_text("; @name U1\nLD A,1\nRET\n"
                                 "; @name U2\n; @init_code\nJR .GO\nALIGN 16\n.IT\nDB 9\n.GO\nLD HL,.IT\nRET\n"
                                 "; @end_init\nRET\n")
        slb = libpack.Slb(libpack.write_slb(library))
        init = slb.piece(1)["init"]
        self.assertEqual(slb.piece(init)["align"], 16)
        code, place, _, inits, _ = libpack.link(slb, ["U1", "U2"], 0x8001, 0xC000, {}, {})
        self.assertEqual(place[init] % 16, 0)
        at = place[init] - 0x8001
        self.assertEqual(code[at + 16], 9)
        self.assertEqual(code[at + 18] | code[at + 19] << 8, place[init] + 16)

    def test_an_init_code_ending_in_jp(self):
        # RUNTIME_INIT CALLs each @init_code: one may end in a JP on to a
        # routine that returns (slang's VDPWORK: JP VDPEXITHOOK); a JP that
        # may not be taken, a JR, a RET with a condition, JP (HL) or no jump
        # at the end are refused, as an end without RET was
        library = self.pack_text("; @name U0\nRET\n"
                                 "; @name U1\n; @calls U0\nLD A,1\nRET\n; @init_code\nLD A,2\nJP U0\n; @end_init\n")
        slb = libpack.Slb(libpack.write_slb(library))
        init = slb.piece(1)["init"]
        code, place, _, inits, _ = libpack.link(slb, ["U1"], 0x8000, 0xC000, {}, {})
        self.assertIn(place[init], inits)
        at = place[init] - 0x8000
        self.assertEqual(code[at:at + 3], bytes([0x3E, 2, 0xC3]))
        self.assertEqual(code[at + 3] | code[at + 4] << 8, place[0])
        for end in ("JP NZ,U0", "JR U0", "RET Z", "JP (HL)", "DB 0C9H"):
            with self.subTest(end=end):
                with self.assertRaisesRegex(libpack.PackError, "U1: @init_code must end in RET or JP to a label"):
                    self.pack_text(f"; @name U0\nRET\n; @name U1\n; @calls U0\nRET\n; @init_code\nLD A,2\n{end}\n; @end_init\n")

    def test_works_align_not_a_power_of_2(self):
        with self.assertRaisesRegex(libpack.PackError, "works_align 3"):
            self.pack_text("; @name U1\n; @works BUF:4\n; @works_align 3\nLD HL,BUF\nRET\n")

    def test_macro_in_the_branch_taken(self):
        # a MACRO defined in both branches of #IF: the taken one
        source = ("; @name U1\n#IF ENV_TYPE == 1\nPUT MACRO\nLD A,1\nENDM\n#ELSE\nPUT MACRO\nLD A,2\nENDM\n"
                  "#ENDIF\nPUT\nRET\n")
        for env, byte in ((1, 1), (2, 2)):
            with self.subTest(env=env):
                with tempfile.TemporaryDirectory(prefix="libpack-env-") as temp:
                    (Path(temp) / "T.ASM").write_text(source, encoding="utf-8")
                    library = libpack.pack(Path(temp), None, ("T.ASM",), None, env={"ENV_TYPE": env})
                slb = libpack.Slb(libpack.write_slb(library))
                self.assertEqual(slb.piece(0)["code"][:2], bytes((0x3E, byte)))

    def test_low_and_high_side_by_side(self):
        # DB LOW T, DB HIGH T move like a word: two bytes still
        library = self.pack_text("; @name U1\nLD A,1\nRET\n"
                                 "; @name U2\nLD HL,PTR\nRET\nPTR:\nDB LOW T\nDB HIGH T\nT:\nDB 3\n")
        slb = libpack.Slb(libpack.write_slb(library))
        code, place, _, _, _ = libpack.link(slb, ["U1", "U2"], 0x8123, 0xC000, {}, {})
        at = place[1] - 0x8123
        self.assertEqual(code[at + 4] | code[at + 5] << 8, place[1] + 6)

    def test_a_jr_over_an_aligned_piece(self):
        # U1 JRs to U3 (one block, U2 in between: its own); U2
        # aligned would move U3: refused
        with self.assertRaisesRegex(libpack.PackError, "JR over an aligned piece"):
            self.pack_text("; @name U1\nJR U3\n; @name U2\nALIGN 256\nRET\n; @name U3\nRET\n")

    def test_an_init_with_align_after_a_fallthrough(self):
        # U1 falls into U2; only U2's @init_code has ALIGN: both
        # bodies stay (in a row), the init piece is aligned on its own
        library = self.pack_text("; @name U1\nLD A,1\n; @name U2\n; @init_code\nJR .GO\nALIGN 16\n.T\nDB 1\n"
                                 ".GO\nRET\n; @end_init\nRET\n")
        self.assertEqual(sorted(f.name for f in library.fragments), ["U1", "U2"])
        slb = libpack.Slb(libpack.write_slb(library))
        code, place, _, _, _ = libpack.link(slb, ["U1"], 0x8001, 0xC000, {}, {})
        self.assertEqual(place[1], place[0] + 2)
        self.assertEqual(place[slb.piece(1)["init"]] % 16, 0)

    def test_align_at_the_end_is_not_a_fallthrough(self):
        # RET then ALIGN, the last fragment of its file
        library = self.pack_text("; @name U1\nLD A,1\nRET\nALIGN 16\n")
        self.assertEqual([f.name for f in library.fragments], ["U1"])

    def test_a_jr_over_an_aligned_variant(self):
        # U2 itself has no ALIGN, its __NOROM variant does: the
        # JR from U1 to U3 over it is refused too
        with self.assertRaisesRegex(libpack.PackError, "JR over an aligned piece"):
            self.pack_text("; @name U1\nJR U3\n; @name U2\nRET\n; @name U2__NOROM\nALIGN 256\nRET\n"
                           "; @name U3\nRET\n")

    def test_align_after_code_that_runs_on(self):
        # LD A,1 then ALIGN: it still runs into U2
        library = self.pack_text("; @name U1\nLD A,1\nALIGN 16\n; @name U2\nRET\n")
        slb = libpack.Slb(libpack.write_slb(library))
        self.assertIn(1, slb.piece(0)["deps"])

    def test_an_aligned_variant_fallen_into(self):
        # U1 falls into U2; U2__NOROM is aligned: refused
        with self.assertRaisesRegex(libpack.PackError, "inside a block"):
            self.pack_text("; @name U1\nLD A,1\n; @name U2\nRET\n; @name U2__NOROM\nALIGN 16\nRET\n")

    def test_a_byte_into_a_replaced_piece(self):
        # LOW (U2+1) where U2 has a variant (its record may be
        # shorter): refused, as a word into it is
        with self.assertRaisesRegex(libpack.PackError, "points inside U2"):
            self.pack_text("; @name U1\nLD A,(T)\nJR U2\nT:\nDB U2+1\n; @name U2\nNOP\nRET\n"
                           "; @name U2__NOROM\nRET\n")

    def test_a_label_in_a_macro(self):
        # a label in a MACRO: refused (#if exists would see it
        # whether the MACRO is used or not)
        with self.assertRaisesRegex(libpack.PackError, "a label in MACRO"):
            self.pack_text("; @name U1\nPUT MACRO\nINS:\nNOP\nENDM\nRET\n")

    def test_align_inside_a_block_is_left_out(self):
        # a piece fallen into (or reached by a JR) is placed right after the
        # one before: it cannot have a gap, so its ALIGN is refused
        library = self.pack_text("; @name QA\nLD A,1\n; @name QB\nALIGN 16\nRET\n; @name QC\nRET\n")
        self.assertEqual(sorted(f.name for f in library.fragments), ["QC"])

    def test_what_uses_a_left_out_fragment_is_left_out(self):
        # U2 goes (ALIGN 3); U1 calls it without @calls, U3
        # asks "#if exists U2": both go too, and the pack is made
        library = self.pack_text("; @name U1\nCALL U2\nRET\n; @name U2\nALIGN 3\nRET\n"
                                 "; @name U3\n#if exists U2\nJP U2\n#else\nRET\n#endif\n"
                                 "; @name U4\nRET\n")
        self.assertEqual(sorted(f.name for f in library.fragments), ["U4"])

    def test_a_label_in_a_branch_not_taken_does_not_exist(self):
        # LBL is only in #IF 0: "#if exists LBL" takes its #else
        library = self.pack_text("; @name U1\n#IF 0\nLBL:\n#ENDIF\nRET\n"
                                 "; @name U2\n#if exists LBL\nLD A,1\n#else\nLD A,2\n#endif\nRET\n")
        b = next(f for f in library.fragments if f.name == "U2")
        self.assertEqual([l.strip() for l in b.code if l.strip()], ["LD A,2", "RET"])
        self.assertEqual(b.exists, [])


    def test_a_long_chain_of_labels_settles(self):
        # L0 is only in #IF 0, each Ln only if L(n-1) exists:
        # none of them is there, however long the chain
        source = "; @name Q0\n#IF 0\nL0:\n#ENDIF\nRET\n" + "".join(
            f"; @name Q{i}\n#if exists L{i - 1}\nL{i}:\n#endif\nRET\n" for i in range(1, 11)) + \
            "; @name LAST\n#if exists L10\nLD A,1\n#else\nLD A,2\n#endif\nRET\n"
        library = self.pack_text(source)
        last = next(f for f in library.fragments if f.name == "LAST")
        self.assertEqual([l.strip() for l in last.code if l.strip()], ["LD A,2", "RET"])

    def test_a_left_out_fragments_work_is_gone_with_it(self):
        # U1 (ALIGN 3) goes, with its @works BUFX: U2, which
        # uses BUFX, goes too; U3 uses BUFY that U4 (kept) gives as well
        library = self.pack_text("; @name U1\n; @works BUFX:4,BUFY:2\nALIGN 3\nRET\n"
                                 "; @name U2\nLD HL,BUFX\nRET\n"
                                 "; @name U3\nLD HL,BUFY\nRET\n"
                                 "; @name U4\n; @works BUFY:2\nRET\n")
        self.assertEqual(sorted(f.name for f in library.fragments), ["U3", "U4"])


    def test_a_jump_past_an_exported_local(self):
        # G.EXPORTED is named elsewhere; G jumps over it to
        # another local of G: the pack is made, the jump still lands there
        library = self.pack_text("; @name G\nJR .other\n.exported:\nNOP\n.other:\nRET\n"
                                 "; @name USER\nJP G.exported\n")
        g = next(f for f in library.fragments if f.name == "G")
        code = [l.strip() for l in g.code if l.strip()]
        self.assertEqual(code[0], "JR G__other")
        self.assertIn("G__other:", code)

    def test_if_expressions(self):
        # the grammar of #IF; what is not one stops
        class F:
            name = "T"
        values = {"X": 2, "Y": 3}
        for expr, want in (("X == 2", 1), ("(X + 1) * Y", 9), ("X << 2", 8), ("!X", 0),
                           ("X && !Y", 0), ("X > 1 && Y < 4 || 0", 1), ("-X + 5", 3),
                           ("$10 + 0x10 + 10H", 48), ("Y / X", 1), ("Y % X", 1), ("X <> 2", 0)):
            with self.subTest(expr=expr):
                self.assertEqual(libpack.if_value(expr, values, F), want)
        for expr in ("X Y == 23", "X * * Y", "(X", "X )", "", "X / 0", "+", "X 2"):
            with self.subTest(expr=expr), self.assertRaises(libpack.PackError):
                libpack.if_value(expr, values, F)


    def test_an_equ_that_never_settles_stops(self):
        # N EQU N + 1 in the branch taken: a PackError,
        # not a pack that never ends
        with self.assertRaises(libpack.PackError) as caught:
            self.pack_text("; @name U1\n#IF 0\nN EQU 0\n#ELSE\nN EQU N + 1\n#ENDIF\nRET\n"
                           "; @name U2\n#IF N == 1\nLD A,1\n#ENDIF\nRET\n")
        self.assertIn("N", str(caught.exception))


    def test_the_same_local_in_two_namespaces(self):
        # G.LOCAL1 in NS1 and in NS2: two names, the pack
        # is made
        library = self.pack_text("; @name A1\n; @lib NS1\nJP G.local1\nG:\nNOP\n.local1:\nRET\n"
                                 "; @name A2\n; @lib NS2\nJP G.local1\nG:\nNOP\n.local1:\nRET\n")
        code = {f.name: [l.strip() for l in f.code if l.strip()] for f in library.fragments}
        self.assertIn("JP NS1__G__local1", code["A1"])
        self.assertIn("NS1__G__local1:", code["A1"])
        self.assertIn("JP NS2__G__local1", code["A2"])
        self.assertIn("NS2__G__local1:", code["A2"])

    def test_equ_numbers_in_every_form(self):
        # an EQU's number as the assembler writes it
        for literal, value in (("%10", 2), ("10B", 2), ("EEC0H", 0xEEC0), ("0EEC0H", 0xEEC0), ("$1F", 31)):
            with self.subTest(literal=literal), tempfile.TemporaryDirectory(prefix="libpack-equ-") as temp:
                (Path(temp) / "T.ASM").write_text(
                    f"; @name U1\nN EQU {literal}\nRET\n; @name U2\n#IF N == {value}\nLD A,1\n#ELSE\nLD A,2\n#ENDIF\nRET\n",
                    encoding="utf-8")
                fragments = libpack.load_library(Path(temp), ("T.ASM",), None, {})
                p2 = next(f for f in fragments if f.name == "U2")
                self.assertEqual([l.strip() for l in p2.code if l.strip()], ["LD A,1", "RET"])


    def test_the_same_local_in_the_default_namespace_and_another(self):
        # GLOBAL.loop outside any @lib and in NS: two names
        library = self.pack_text("; @name D1\nJP GLOBAL.loop\nGLOBAL:\nNOP\n.loop:\nRET\n"
                                 "; @name N1\n; @lib NS\nJP GLOBAL.loop\nGLOBAL:\nNOP\n.loop:\nRET\n")
        code = {f.name: [l.strip() for l in f.code if l.strip()] for f in library.fragments}
        self.assertIn("JP GLOBAL__loop", code["D1"])
        self.assertIn("GLOBAL__loop:", code["D1"])
        self.assertIn("JP NS__GLOBAL__loop", code["N1"])
        self.assertIn("NS__GLOBAL__loop:", code["N1"])

    def test_an_equ_a_namespace_has_too(self):
        # WIDTH is 1 outside, 2 in NS: each #IF sees its own
        source = ("; @name D1\nWIDTH EQU 1\nRET\n; @name N1\n; @lib NS\nWIDTH EQU 2\nRET\n"
                  "; @name D2\n#IF NAME_SPACE_DEFAULT.WIDTH == 1\nLD A,1\n#ELSE\nLD A,2\n#ENDIF\nRET\n"
                  "; @name N2\n; @lib NS\n#IF WIDTH == 2\nLD A,3\n#ELSE\nLD A,4\n#ENDIF\nRET\n"
                  "; @name D3\n#IF WIDTH == 1\nLD A,5\n#ELSE\nLD A,6\n#ENDIF\nRET\n")
        with tempfile.TemporaryDirectory(prefix="libpack-ns-") as temp:
            (Path(temp) / "T.ASM").write_text(source, encoding="utf-8")
            fragments = libpack.load_library(Path(temp), ("T.ASM",), None, {})
        code = {f.name: [l.strip() for l in f.code if l.strip()] for f in fragments}
        self.assertEqual(code["D2"][0], "LD A,1")
        self.assertEqual(code["N2"][0], "LD A,3")
        self.assertEqual(code["D3"][0], "LD A,5")
        self.assertEqual(code["D1"][0].split()[0], "WIDTH")
        self.assertEqual(code["N1"][0].split()[0], "NS__WIDTH")


    def test_if_exists_in_namespaces(self):
        # "#if exists NS.HELPER" finds NS's HELPER; a bare
        # HELPER asked outside NS does not; inside NS it does: the pack is
        # made, the dependency is on NS__HELPER
        library = self.pack_text(
            "; @name N1\n; @lib NS\nRET\nHELPER:\nRET\n"
            "; @name D1\n#if exists NS.HELPER\nJP NS.HELPER\n#else\nRET\n#endif\n"
            "; @name D2\n#if exists HELPER\nJP HELPER\n#else\nLD A,2\nRET\n#endif\n"
            "; @name N2\n; @lib NS\n#if exists HELPER\nJP HELPER\n#else\nRET\n#endif\n")
        code = {f.name: [l.strip() for l in f.code if l.strip()] for f in library.fragments}
        self.assertEqual(code["D1"], ["JP NS__HELPER"])
        self.assertEqual(code["D2"], ["LD A,2", "RET"])
        self.assertEqual(code["N2"], ["JP NS__HELPER"])
        exists = {f.name: [e.upper() for e in f.exists] for f in library.fragments}
        self.assertEqual(exists["D1"], ["NS__HELPER"])
        self.assertEqual(exists["D2"], [])

    def test_works_of_a_namespace(self):
        # (MSX's spdrv: '; @lib MSXSPDRV', '; @works sprite_page:1',
        # MSXSPDRV.sprite_page in its code): NS.W is the work W, inside NS,
        # bare inside NS, and from outside any namespace; the pack is made and
        # the link puts W's address in each
        library = self.pack_text(
            "; @name NW\n; @lib NS\n; @works W1:1,W2:4\nRET\n"
            "; @name N1\n; @lib NS\n; @calls NW\nLD A,(NS.W1)\nLD HL,NS.W2+1\nRET\n"
            "; @name N2\n; @lib NS\n; @calls NW\nLD (W1),A\nRET\n"
            "; @name D1\n; @calls NW\nLD HL,NS.W2\nRET\n")
        for name in ("NW", "N1", "N2", "D1"):
            self.assertIn(name, library.names)
        self.assertEqual(sorted(w[0].upper() for w in library.works), ["W1", "W2"])
        slb = libpack.Slb(libpack.write_slb(library))
        code, place, works, _, _ = libpack.link(slb, ["N1", "N2", "D1"], 0x8000, 0xC000, {}, {})
        w1 = next(v for k, v in works.items() if k.upper() == "W1")
        w2 = next(v for k, v in works.items() if k.upper() == "W2")
        word = lambda at: code[at - 0x8000] | code[at - 0x8000 + 1] << 8
        at = {name: place[library.names[name][0]] for name in ("N1", "N2", "D1")}
        self.assertEqual(word(at["N1"] + 1), w1)              # LD A,(W1)
        self.assertEqual(word(at["N1"] + 4), w2 + 1)          # LD HL,W2+1
        self.assertEqual(word(at["N2"] + 1), w1)              # LD (W1),A
        self.assertEqual(word(at["D1"] + 1), w2)              # LD HL,W2

    def test_a_work_declared_twice_with_two_sizes(self):
        # (spdrv's sprite_attribute: 128 in SPDRV_WORK, 256 in SPDRV2_WORK):
        # one work of the larger size, whichever is first, and a warning
        for first, second in ((128, 256), (256, 128)):
            with self.subTest(first=first):
                library = self.pack_text(
                    f"; @name U_A\n; @works W:{first}\nLD HL,W\nRET\n"
                    f"; @name U_B\n; @works W:{second}\nLD HL,W\nRET\n")
                self.assertEqual([(w[0].upper(), w[1]) for w in library.works], [("W", 256)])
                self.assertTrue(any(w.startswith("@works W:") and "largest" in w for w in library.warnings),
                                library.warnings)
        library = self.pack_text("; @name U_A\n; @works W:8\nRET\n; @name U_B\n; @works W:8\nRET\n")
        self.assertFalse([w for w in library.warnings if w.startswith("@works")])

    def test_a_label_two_fragments_define(self):
        # (spdrv's vram_sprite_attribute1 EQU in SPDRV_INITIALIZE and
        # SPDRV2_INITIALIZE, two values in one namespace): the later
        # fragment and what calls it are left out; the pack is made
        library = self.pack_text(
            "; @name U_A\n; @lib NS\nK EQU 1\nLD A,K\nRET\n"
            "; @name U_B\n; @lib NS\nK EQU 2\nLD A,K\nRET\n"
            "; @name U_C\n; @calls U_B\nCALL U_B\nRET\n"
            "; @name U_D\nRET\n")
        self.assertIn("U_A", library.names)
        self.assertIn("U_D", library.names)
        self.assertNotIn("U_B", library.names)
        self.assertNotIn("U_C", library.names)
        fragments = libpack.load_library(Path(self.temp_runtime(
            "; @name U_A\n; @lib NS\nK EQU 1\nRET\n; @name U_B\n; @lib NS\nK EQU 2\nRET\n")), ("T.ASM",), None, {})
        self.assertEqual(libpack.broken_fragments(fragments),
                         {"U_B": "NS__K is also defined by U_A"})

    def test_a_label_whose_first_owner_is_left_out(self):
        # the first to define K is left out for its own reason (a name nothing
        # defines): the second keeps K, and what calls it stays
        fragments = libpack.load_library(Path(self.temp_runtime(
            "; @name U_A\n; @lib NS\nK EQU 1\nLD HL,UNKNOWN\nRET\n"
            "; @name U_B\n; @lib NS\nK EQU 2\nLD A,K\nRET\n"
            "; @name U_C\n; @calls U_B\nCALL U_B\nRET\n")), ("T.ASM",), None, {})
        self.assertEqual(libpack.broken_fragments(fragments), {"U_A": "UNKNOWN is not defined"})

    def test_a_fragment_left_out_for_one_label_keeps_none_of_its_others(self):
        # U_B is left out for K (U_A's): its AUX does not keep U_C's AUX out,
        # nor U_D, which calls U_C
        fragments = libpack.load_library(Path(self.temp_runtime(
            "; @name U_A\n; @lib NS\nK EQU 1\nRET\n"
            "; @name U_B\n; @lib NS\nK EQU 2\nAUX EQU 3\nRET\n"
            "; @name U_C\n; @lib NS\nAUX EQU 4\nRET\n"
            "; @name U_D\n; @calls U_C\nCALL U_C\nRET\n")), ("T.ASM",), None, {})
        self.assertEqual(libpack.broken_fragments(fragments), {"U_B": "NS__K is also defined by U_A"})

    def test_a_work_of_one_namespace_named_from_another_with_the_name(self):
        # NS1's work W written NS1.W in NS2, which has a W EQU of its own: the
        # work's address, not NS2's 7
        library = self.pack_text(
            "; @name N1\n; @lib NS1\n; @works W:8\nRET\n"
            "; @name N2\n; @lib NS2\n; @calls N1\nW EQU 7\nLD HL,NS1.W\nLD DE,W\nRET\n")
        code = {f.name: [l.strip() for l in f.code if l.strip()] for f in library.fragments}
        self.assertIn("LD HL,W", code["N2"])
        self.assertIn("LD DE,NS2__W", code["N2"])
        slb = libpack.Slb(libpack.write_slb(library))
        linked, place, works, _, _ = libpack.link(slb, ["N2"], 0x8000, 0xC000, {}, {})
        w = next(v for k, v in works.items() if k.upper() == "W")
        at = place[library.names["N2"][0]] - 0x8000
        self.assertEqual(linked[at + 1] | linked[at + 2] << 8, w)
        self.assertEqual(linked[at + 4] | linked[at + 5] << 8, 7)

    def test_a_work_of_a_namespace_and_a_name_outside_any(self):
        # NS1's work W and a W EQU 7 outside any namespace: NS1.W is not
        # resolved to that W (it would load 7); the fragment is left out, as
        # before NS.W was read
        library = self.pack_text(
            "; @name N1\n; @lib NS1\n; @works W:8\nRET\n"
            "; @name D0\nW EQU 7\nRET\n"
            "; @name N2\n; @lib NS2\n; @calls N1\nLD HL,NS1.W\nRET\n")
        self.assertIn("N1", library.names)
        self.assertIn("D0", library.names)
        self.assertNotIn("N2", library.names)

    def test_a_work_of_a_namespace_and_an_entry_of_another(self):
        # NS1's work W and a fragment (entry) named W in NS2: NS1.W is not
        # resolved to the entry (it would load a code address)
        library = self.pack_text(
            "; @name NW\n; @lib NS1\n; @works W:8\nRET\n"
            "; @name W\n; @lib NS2\nRET\n"
            "; @name USE\n; @calls NW\nLD HL,NS1.W\nRET\n")
        self.assertIn("NW", library.names)
        self.assertNotIn("USE", library.names)

    def test_a_work_of_a_namespace_and_a_name_made_by_flattening(self):
        # NS1's work NS2__K and NS2's K EQU 7, which becomes NS2__K: NS1.NS2__K
        # is not resolved to it (it would load 7); the fragment is left out
        library = self.pack_text(
            "; @name N1\n; @lib NS1\n; @works NS2__K:8\nRET\n"
            "; @name N2\n; @lib NS2\nK EQU 7\nRET\n"
            "; @name USE\n; @calls N1\n; @calls N2\nLD HL,NS1.NS2__K\nRET\n")
        self.assertIn("N1", library.names)
        self.assertIn("N2", library.names)
        self.assertNotIn("USE", library.names)

    def test_a_work_of_a_namespace_and_a_promoted_local(self):
        # NS1's work G__L and G's local .L written G.L elsewhere, which becomes
        # the label G__L: NS1.G__L is not resolved to it
        library = self.pack_text(
            "; @name N1\n; @lib NS1\n; @works G__L:8\nRET\n"
            "; @name G\n.L:\nRET\n"
            "; @name USE\n; @calls N1\n; @calls G\nJP G.L\nLD HL,NS1.G__L\nRET\n")
        self.assertIn("G", library.names)
        self.assertNotIn("USE", library.names)

    def temp_runtime(self, source):
        temp = tempfile.TemporaryDirectory(prefix="libpack-dup-")
        self.addCleanup(temp.cleanup)
        (Path(temp.name) / "T.ASM").write_text(source, encoding="utf-8")
        return temp.name

    def test_a_local_in_the_init_code_is_its_own(self):
        # PRIMARY.again is named elsewhere; @init_code has
        # its own .again: one PRIMARY__again, the pack is made
        library = self.pack_text("; @name PRIMARY\n; @init_code\n.again:\nDJNZ .again\nRET\n"
                                 "; @end_init\n.again:\nDJNZ .again\nRET\n"
                                 "; @name USER\nJP PRIMARY.again\n")
        primary = next(f for f in library.fragments if f.name == "PRIMARY")
        lines = [l.strip() for l in primary.code + primary.init]
        self.assertEqual(lines.count("PRIMARY__again:"), 1)


    def test_a_ds_at_the_end_of_a_block_is_its_own(self):
        # FPUTC's .fputbuf (DS 1 after its RET): the assembler leaves
        # a trailing DS out of its binary; the piece keeps the bytes, so the
        # next piece is not where the DS is
        library = self.pack_text("; @name U1\nLD HL,.buf\nLD (HL),A\nRET\n.buf:\nDS 2\n"
                                 "; @name U2\nRET\n")
        slb = libpack.Slb(libpack.write_slb(library))
        piece = slb.piece(slb.lookup("U1")[0])
        self.assertEqual(len(piece["code"]), 3 + 1 + 1 + 2)

    def test_x1_keeps_every_original(self):
        # the x1's stand-alone link (ESC C, ESC W) reads NAME__ORIG
        # in NAME's place; an original's JR to a replaced name is a JP (to the
        # piece in that place: PCHR's JR PRT); the others are as they were
        with tempfile.TemporaryDirectory(prefix="libpack-keep-") as temp:
            (Path(temp) / "T.ASM").write_text("; @name PRT\nRET\n; @name PCHR\nJR PRT\n"
                                              "; @name B1\nCALL PRT\nRET\n", encoding="utf-8")
            (Path(temp) / "O.ASM").write_text("; @name PRT\nNOP\nRET\n; @name PCHR\nJP PRT\n",
                                              encoding="utf-8")

            def load(keep):
                return {f.name: [l.strip() for l in f.code if l.strip()] for f in libpack.load_library(
                    Path(temp), ("T.ASM",), Path(temp) / "O.ASM", {}, keep_originals=keep)}
            self.assertEqual(set(load(False)), {"PRT", "PCHR", "B1"})
            kept = load(True)
            self.assertEqual(set(kept), {"PRT", "PCHR", "B1", "PRT__ORIG", "PCHR__ORIG"})
            self.assertEqual(kept["PCHR__ORIG"], ["JP PRT"])
            self.assertEqual(kept["PCHR"], ["JP PRT"])
            self.assertEqual(kept["B1"], ["CALL PRT", "RET"])

    def test_x1_a_fallthrough_into_a_replaced_one_is_a_jp(self):
        # the x1's PHEX runs on into PRT: a JP PRT, to the piece in PRT's place
        with tempfile.TemporaryDirectory(prefix="libpack-keep-") as temp:
            (Path(temp) / "T.ASM").write_text("; @name PHEX\nNOP\n; @name PRT\nRET\n", encoding="utf-8")
            (Path(temp) / "O.ASM").write_text("; @name PRT\nNOP\nRET\n", encoding="utf-8")
            fragments = libpack.load_library(Path(temp), ("T.ASM",), Path(temp) / "O.ASM", {},
                                             keep_originals=True)
            phex = next(f for f in fragments if f.name == "PHEX")
            self.assertEqual([l.strip() for l in phex.code if l.strip()], ["NOP", "JP PRT"])

    def test_x1_refuses_a_pack_that_lost_an_original(self):
        # an original left out (here: an ALIGN 3 it uses) while the IDE's
        # stays: a stand-alone link would take the IDE's
        with tempfile.TemporaryDirectory(prefix="libpack-keep-") as temp:
            (Path(temp) / "T.ASM").write_text("; @name STOP\nALIGN 3\nRET\n; @name U1\nRET\n",
                                              encoding="utf-8")
            (Path(temp) / "O.ASM").write_text("; @name STOP\nNOP\nRET\n", encoding="utf-8")
            libpack.pack(Path(temp), None, ("T.ASM",), Path(temp) / "O.ASM", env={"ENV_TYPE": 1})
            with self.assertRaisesRegex(libpack.PackError, "original is left out for STOP"):
                libpack.pack(Path(temp), None, ("T.ASM",), Path(temp) / "O.ASM", env={"ENV_TYPE": 1},
                             host="x1")

    def test_x1_refuses_a_djnz_to_a_replaced_one(self):
        with tempfile.TemporaryDirectory(prefix="libpack-keep-") as temp:
            (Path(temp) / "T.ASM").write_text("; @name PRT\nRET\n; @name PCHR\nDJNZ PRT\nRET\n", encoding="utf-8")
            (Path(temp) / "O.ASM").write_text("; @name PRT\nNOP\nRET\n; @name PCHR\nRET\n", encoding="utf-8")
            with self.assertRaises(libpack.PackError):
                libpack.load_library(Path(temp), ("T.ASM",), Path(temp) / "O.ASM", {}, keep_originals=True)

    def test_x1_refuses_an_alias_of_a_replaced_one(self):
        # a stand-alone link of the alias would take the IDE's
        with tempfile.TemporaryDirectory(prefix="libpack-keep-") as temp:
            (Path(temp) / "T.ASM").write_text("; @name PRT\n; @alias PRINTC\nRET\n", encoding="utf-8")
            (Path(temp) / "O.ASM").write_text("; @name PRT\nNOP\nRET\n", encoding="utf-8")
            libpack.load_library(Path(temp), ("T.ASM",), Path(temp) / "O.ASM", {})
            with self.assertRaises(libpack.PackError):
                libpack.load_library(Path(temp), ("T.ASM",), Path(temp) / "O.ASM", {}, keep_originals=True)


class L8Cache(unittest.TestCase):
    def test_an_entry_it_cannot_read_is_packed_again(self):
        # an entry another program wrote (a class of
        # __main__) or a broken one: packed again, written whole
        made = []
        def stub(*args, **kwargs):
            made.append(1)
            return {"pack": len(made)}
        old = libpack.pack
        libpack.pack = stub
        try:
            with tempfile.TemporaryDirectory(prefix="libpack-cache-") as temp:
                self.assertEqual(libpack.pack_cached(temp, env="x1"), {"pack": 1})
                self.assertEqual(libpack.pack_cached(temp, env="x1"), {"pack": 1})   # (read)
                [entry] = Path(temp).glob("libpack-x1-*.pickle")
                for bad in (b"c__main__\nLibrary\n.", b"\x80\x04 broken"):
                    entry.write_bytes(bad)
                    self.assertEqual(libpack.pack_cached(temp, env="x1"), {"pack": len(made)})
                self.assertEqual(len(made), 3)
                self.assertEqual(sorted(p.name for p in Path(temp).iterdir()), [entry.name])
        finally:
            libpack.pack = old


class EnvX1(unittest.TestCase):
    """The x1 env's SLB: its files pack; what is left out is
    said."""

    @classmethod
    def setUpClass(cls):
        cls.library = libpack.pack_cached(libpack.ROOT / "build/cache", env="x1")
        cls.slb_bytes = libpack.write_slb(cls.library)
        cls.slb = libpack.Slb(cls.slb_bytes)

    def test_fits_its_pages(self):
        # 8 pages (64K, as far as the compiler's 16-bit offsets reach)
        self.assertLessEqual(len(self.slb_bytes), 8 * 0x2000)

    def test_left_out(self):
        # what libpack still refuses: MAGBASE's EQU of a link value
        # (and MAGLOAD with it); SOROBAN (an EQU of a work); LINE and the ones with LINECOMMON
        # are in (ALIGN, its own labels' bytes), and STICK
        # (its mark: two high bytes of its own label)
        names = {f.name for f in self.library.fragments}
        for name in ("MAGBASE", "MAGLOAD"):
            self.assertNotIn(name, names)
        for name in ("LINECOMMON", "LINE", "XLINE", "GRPSETUP", "ARKOS_INIT", "BANJO_INIT", "M8ALOAD", "STICK",
                     "SOROBAN", "SOROBANWORK"):
            self.assertIn(name, names)
        for name in ("SLANGINIT", "PRT", "sINKBF", "X1_CTC_VEC", "PSG_INIT", "__IYCHK",
                     "sMSX", "sMSG", "sNL", "sPAUSE"):
            self.assertIn(name, names)

    def test_the_ides_fragments(self):
        # lib/x1_ide.asm (ESC R) and, for every fragment it replaces,
        # the original as NAME__ORIG (the stand-alone link); __IYCHK__ORIG
        names = {n.upper() for n in self.slb.names()}
        for name in ("SLANGINIT", "STOP", "__IYCHK", "__IYCHK__ORIG", "__RTEXIT", "__RTBRK",
                     "__RTCLOSE", "__RTFCLOSE", "FOPEN", "PRT", "INKEY", "WIDTH", "SGETL"):
            self.assertIn(name, names)
        for name in ("SLANGINIT", "STOP", "FOPEN", "FCLOSE", "FREAD", "FWRITE", "FSEEK", "FGETC",
                     "FPUTC", "FDELETE", "FRENAME", "FFIRST", "FNEXT", "INKEY", "VSYNC", "PRT",
                     "PCHR", "CRDISP", "SGETL"):
            self.assertIn(name + "__ORIG", names)
        self.assertNotIn("WIDTH__ORIG", names)          # (the runtime's own, from LSXWORK: SLANG-compiler 7ca81a4)

    def test_a_stand_alone_link_has_no_ides_piece(self):
        # each replaced X is read as X__ORIG (bit 4) wherever the runtime
        # calls it by its index (PSTR -> PRT): nothing of lib/x1_ide.asm's
        # own, no JP RT_RETURN; without the bit, the IDE's
        lay = build.layout("x1")
        jp_return = bytes([0xC3, lay["RT_RETURN"] & 0xFF, lay["RT_RETURN"] >> 8])
        replaced = {"SLANGINIT", "STOP", "__IYCHK", "FOPEN", "FCLOSE", "FREAD", "FWRITE", "FSEEK", "FGETC",
                    "FPUTC", "FDELETE", "FRENAME", "FFIRST", "FNEXT", "INKEY", "VSYNC", "PRT", "PCHR",
                    "CRDISP", "SGETL"}
        index = {n.upper(): self.slb.lookup(n)[0] for n in self.slb.names()}
        pairs = {(x, v) for x, v, bit in self.slb.variants if bit == 4}
        self.assertEqual(pairs, {(index[n], index[n + "__ORIG"]) for n in replaced})
        ide_own = {index[n] for n in ("__RTEXIT", "__RTBRK", "__RTCLOSE", "__RTFCLOSE")}
        used = ["SLANGINIT", "STOP", "__IYCHK", "PSTR", "PHEX", "FOPEN", "FCLOSE", "INKEY", "VSYNC", "WIDTH", "SGETL"]
        linker = {n: 0 for n in libpack.LINKER_SYMBOLS}
        user = {"VSYNC_PROC": 0x2000}                      # (VSYNC calls the program's)
        code, place, _, _, _ = libpack.link(self.slb, used, 0x1000, 0x4000, linker, user, variants=4)
        self.assertFalse(ide_own & set(place))
        self.assertNotIn(jp_return, code)
        code, place, _, _, _ = libpack.link(self.slb, used, 0x1000, 0x4000, linker, user)
        self.assertTrue(ide_own <= set(place))
        self.assertIn(jp_return, code)

    def test_reserved_names_from_the_x1_layout(self):
        # STOP: LD A,RR_STOP / JP RT_RETURN, from src/x1/layout.inc
        lay = build.layout("x1")
        linker = {n: 0 for n in libpack.LINKER_SYMBOLS}
        code, place, _, _, _ = libpack.link(self.slb, ["STOP"], 0x1000, 0x4000, linker, {})
        at = place[self.slb.lookup("STOP")[0]] - 0x1000
        self.assertEqual(code[at:at + 5], bytes([0x3E, lay["RR_STOP"], 0xC3,
                                                 lay["RT_RETURN"] & 0xFF, lay["RT_RETURN"] >> 8]))

    def test_names_of_namespaces_and_locals(self):
        # @lib NS: the entry keeps its name, the other labels are NS__X; a
        # local written G.L elsewhere is G__L
        self.assertIsNotNone(self.slb.lookup("PSG_INIT"))
        self.assertIsNotNone(self.slb.lookup("SETPCGCELLS__GCG_ATTR"))

    def test_a_work_symbols_high_byte(self):
        # sINKBF: LD H,sSUBBF/256 -> kind 5, the linker writes the high byte
        piece = self.slb.lookup("sINKBF")[0]
        kinds = [k for _, k, _, _ in self.slb.piece(piece)["externs"]]
        self.assertIn(libpack.KIND_CODES["workhi"], kinds)
        linker = {n: 0 for n in libpack.LINKER_SYMBOLS}
        code, place, works, _, _ = libpack.link(self.slb, ["sINKBF"], 0x1000, 0x4000, linker, {})
        rec = self.slb.piece(piece)
        p = next(p for p, k, _, _ in rec["externs"] if k == libpack.KIND_CODES["workhi"])
        sub = next(v for k, v in works.items() if k.upper() == "SSUBBF")
        self.assertEqual(code[place[piece] - 0x1000 + p], sub >> 8)


if __name__ == "__main__":
    unittest.main()
