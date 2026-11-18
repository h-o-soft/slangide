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
        self.assertEqual(len(library.fragments), 217)                  # #MODULE: + ZXN_MODULE; NEX: + SLANGINIT__NEX, STOP__NEX, __IYCHK__NEX; __NOROM: + PRT__NOROM, GETC__NOROM, ZXN_NOROM_ISR, ZXN_FONT, ZXN_KEYMAP; __LOWRAM: + the IDE's SLANGINIT__LOWRAM, slang's ZXN_LOWRAM_RST8, SLANGINIT__NEX__LOWRAM, __LOWRAMON, __START, __NEXSTART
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
        library, slb = full()
        for name, (index, offset, fragment) in library.names.items():
            entry = slb.lookup(name)
            self.assertIsNotNone(entry, name)
            self.assertEqual(entry[:2], (index, offset), name)
            self.assertEqual(bool(entry[2] & libpack.FLAG_ENTRY), fragment is not None, name)
        self.assertIsNone(slb.lookup("NO_SUCH_NAME"))

    def test_slb_pieces_match(self):
        library, slb = full()
        for p in library.pieces:
            read = slb.piece(p.index)
            self.assertEqual(read["code"], p.code)
            self.assertEqual(list(read["relocs"]), p.relocs)
            self.assertEqual(set(read["deps"]), p.deps)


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


if __name__ == "__main__":
    unittest.main()
