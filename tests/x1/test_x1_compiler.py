"""x1 host: the compiler on the X1. ESC C compiles, ESC W
writes NAME.COM; the COM runs in the model as slangc's (-E x1) does: the
same text on the screen when it is back in LSX."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from harness import SLANG_HOME, SLANGC
from x1.harness_x1 import BUILD, TPA_TOP, setup
from x1.test_x1_editor import X1Editor
import build

COMPILE_STEPS = 400_000_000
RUN_STEPS = 200_000_000


def setUpModule():
    setup()


def slangc_com(source, extra=None):
    """The source through slangc -E x1 and the assembler -> the COM's bytes."""
    if not SLANGC.is_file():
        raise unittest.SkipTest("slangc (net8) not found")
    with tempfile.TemporaryDirectory(prefix="slangc-x1-") as work:
        work = Path(work)
        (work / "T.SL").write_bytes(source)
        for name, data in (extra or {}).items():
            (work / name).write_bytes(data)
        env = dict(os.environ, DOTNET_ROOT=os.environ.get("DOTNET_ROOT", str(Path.home() / ".dotnet")),
                   SLANG_HOME=str(SLANG_HOME))
        result = subprocess.run([str(SLANGC), "-E", "x1", "-o", str(work / "T.ASM"), str(work / "T.SL")],
                                env=env, capture_output=True, text=True)
        if result.returncode:
            raise AssertionError("slangc: " + result.stdout + result.stderr)
        subprocess.run([build.find_assembler(None), "-i", "T.ASM", "-bin", "T.BIN", "-f"],
                       cwd=work, check=True, capture_output=True)
        return (work / "T.BIN").read_bytes()


class X1Compiler(X1Editor):

    def ide(self):
        blk = self.ksym["K_IDEBLK"]
        return bytes(self.m.x1_peek(blk + i) for i in range(self.lay["IDE_SIZE"]))

    def compile(self, source, key="C", name="SOURCE.SL"):
        """The source loaded in the editor, then EXTEND key; back in the editor."""
        self.start(source, name)
        self.cmd(key)
        try:
            self.wait_editor(COMPILE_STEPS)
        except AssertionError:
            self.fail("not back in the editor:\n" + "\n".join(self.copy()))
        return self.screen()[23].rstrip()

    def copy(self):
        """The screen copy (3000H: character, attribute) as the compiler wrote it
        (its C_ROWS rows: its stack is in the rest)."""
        rows = (bytes(self.m.x1_peek(0x3000 + (r * 80 + c) * 2) for c in range(80)).decode("latin-1")
                for r in range(self.lay["C_ROWS"]))
        return [r.rstrip() for r in rows if r.strip()]

    def run_com(self, com, disk=None, cmdline=b""):
        """A COM run in a fresh model from LSX (on DISK, else the test's
        disks) -> the text screen (rows, NUL as a blank) when it is back in LSX."""
        self.m.x1_init(TPA_TOP, 1)
        self.m.x1_vram_fill(0x20, 0x07)                     # a clear screen (the run does not clear it)
        self.m.x1_disk(str(disk or self.disk).encode())
        self.m.x1_load(0x0100, com, len(com))
        self.m.x1_cmdline(cmdline)
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1, f"not back in LSX (PC {self.m.x1_reg(0):04X})")
        rows = [bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)).decode("latin-1") for r in range(25)]
        return [r.replace("\0", " ").rstrip() for r in rows]

    def run_both(self, ours, theirs, cmdline=b""):
        """Both COMs, each on its own copy of the disks as they are now ->
        [(screen, {file: bytes}) of ours, of theirs]."""
        if not hasattr(self, "runs"):                         # (beside the disks, not in them)
            self.runs = tempfile.TemporaryDirectory(prefix="slangide-x1-run-")
            self.addCleanup(self.runs.cleanup)
        out = []
        for n, com in enumerate((ours, theirs)):
            disk = Path(self.runs.name) / f"run{n}"
            shutil.rmtree(disk, ignore_errors=True)
            shutil.copytree(self.disk, disk)
            screen = self.run_com(com, disk, cmdline)
            files = {str(p.relative_to(disk)): p.read_bytes() for p in sorted(disk.rglob("*")) if p.is_file()}
            out.append((screen, files))
        return out

    def same_as_slangc(self, source, extra=None):
        for name, data in (extra or {}).items():
            (self.home / name).write_bytes(data)
        status = self.compile(source, "W")
        self.assertIn("Wrote SOURCE.COM", status)
        ours = (self.home / "SOURCE.COM").read_bytes()
        theirs = slangc_com(source, extra)
        (screen, files), (their_screen, their_files) = self.run_both(ours, theirs)
        self.assertEqual(screen, their_screen)
        self.assertEqual(files, their_files)
        return screen


def crlf(text):
    return text.replace("\n", "\r\n").encode("latin-1")


class SameAsSlangc(X1Compiler):
    """The IDE's COM shows what slangc's shows."""

    def test_hello(self):
        screen = self.same_as_slangc(crlf('MAIN()\nBEGIN\n  PRINT("HI", /, "X1");\nEND;\n'))
        self.assertEqual(screen[:2], ["HI", "X1"])         # (the new line by LSX: BDOS 06H)

    def test_statements(self):
        self.same_as_slangc(crlf("""CONST N = 5;
VAR G, BYTE B;
MAIN()
BEGIN
  VAR I, J;
  G = 3; B = 200;
  FOR I = 1 TO N [ PRINT(I, " "); ];
  PRINT(/);
  J = ADDW(G, 4) * 2 - 1;
  IF J > 10 THEN PRINT("BIG", /) ELSE PRINT("SMALL", /);
  WHILE J <> 0 [ J = J - 1; G = G + B; ];
  PRINT(G, /, J == 0, /);
  G = 1234;
  PRINT(G * 3 / 2 MOD 5, " ", (G << 2) >> 1, " ", G AND $FF OR 1 XOR 2, " ", -G, /);
END;
ADDW(X, Y)
BEGIN
  RETURN(X + Y);
END;
"""))

    def test_second_group(self):
        # the second group's functions (libm8a, libx1_magic) and
        # LINE (in now: ALIGN and its own labels' bytes) linked from the SLB,
        # whose pieces run past 256: LINE runs (draws in G-RAM, then PRINT),
        # as slangc's COM does; in the map, the pieces are there, LINECOMMON
        # on a 256
        self.same_as_slangc(crlf("""VAR A;
MAIN()
BEGIN
  A = 0;
  LINE(0, 0, 10, 10);
  IF A <> 0 THEN [ M8ALOAD(0, 0); CALLMAGIC(0); ];
  PRINT("OK", /);
END;
"""))
        pieces, functions = {}, {}
        for line in (self.home / "SOURCE.MAP").read_bytes().decode("latin-1").replace("\r\n", "\r").split("\r"):
            fields = line.split()
            if len(fields) >= 3 and fields[0] in ("P", "F"):
                (pieces if fields[0] == "P" else functions)[fields[-1]] = int(fields[1], 16)
        for name in ("LINE", "LINECOMMON", "M8ALOAD", "CALLMAGIC"):
            self.assertIn(name, pieces)
        self.assertEqual(pieces["LINECOMMON"] % 256, 0)
        # the bytes the linker wrote, against the SLB's records and the map
        #: each relocated word, each byte of its own labels
        import struct
        import sys
        from pathlib import Path
        from x1.harness_x1 import BUILD
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
        import libpack
        slb = libpack.Slb((BUILD / "SLANGX1.SLB").read_bytes())
        com = (self.home / "SOURCE.COM").read_bytes()
        checked = 0
        for name in ("LINECOMMON", "M8ALOAD", "CALLMAGIC"):
            index, offset, _, _ = slb.lookup(name)
            record, base = slb.piece(index), pieces[name] - offset
            got = com[base - 0x100:base - 0x100 + len(record["code"])]
            for p in record["relocs"]:
                word = struct.unpack_from("<H", record["code"], p)[0]
                self.assertEqual(struct.unpack_from("<H", got, p)[0], (word + base) & 0xFFFF, (name, p))
                checked += 1
            for p, kind, ident, addend in record["externs"]:
                if kind in (6, 7) and ident == 0xFFFF:
                    value = base + addend
                    self.assertEqual(got[p], (value >> 8 if kind == 6 else value) & 0xFF, (name, p))
                    checked += 1
        self.assertGreater(checked, 10)
        main = functions["MAIN"]                                  # the calls in MAIN
        end = min(a for a in list(functions.values()) + list(pieces.values()) if a > main)
        body = com[main - 0x100:end - 0x100]
        for name in ("M8ALOAD", "CALLMAGIC", "LINE"):
            self.assertEqual(body.count(bytes((0xCD, pieces[name] & 0xFF, pieces[name] >> 8))), 1, name)

    def test_the_hardware_check_samples(self):
        # the programs docs/x1-hw-manual-check.md asks to type in compile
        import re
        from pathlib import Path
        doc = Path(__file__).resolve().parents[2] / "docs/x1-hw-manual-check.md"
        if not doc.exists():
            self.skipTest("the machine check's guide is not in this checkout")
        text = doc.read_text(encoding="utf-8")
        blocks = [b for b in re.findall(r"```\n(.*?)```", text, re.S) if "MAIN()" in b]
        self.assertEqual(len(blocks), 3)
        for block in blocks:
            with self.subTest(block=block.splitlines()[2]):
                self.assertEqual(self.compile(crlf(block)), "Compiled. No errors.")

    def test_functions_with_frames(self):
        # parameters and locals: a frame and CALL __IYCHK (a RET in the COM)
        self.same_as_slangc(crlf("""MAIN()
BEGIN
  VAR I;
  FOR I = 0 TO 12 [ PRINT(FIB(I), " "); ];
  PRINT(/, FACT(7), /);
END;
FACT(N) BEGIN IF N <= 1 THEN RETURN 1; RETURN N * FACT(N - 1); END;
FIB(N)
BEGIN
  VAR A, B;
  IF N < 2 THEN RETURN(N);
  A = FIB(N - 1); B = FIB(N - 2);
  RETURN(A + B);
END;
"""))

    def test_arrays(self):
        self.same_as_slangc(crlf("""ARRAY A[5], BYTE BB[3], INIT[4] = {10, 20, WORD, 30};
MAIN()
BEGIN
  VAR I;
  FOR I = 0 TO 4 [ A[I] = I * 100; ];
  FOR I = 0 TO 4 [ PRINT(A[I], " "); ];
  BB[1] = 300;
  PRINT(/, BB[1], " ", INIT[0], " ", INIT[3], /);
END;
"""))

    def test_float(self):
        # FLOAT: the FLOAT page through C_FLOATOP
        self.same_as_slangc(crlf("""VAR FLOAT F, FLOAT G, W, I;
MAIN()
BEGIN
  F = 1.23; G = F * 2.0 + 1.0; PRINT(FL$(G), " ", FL$(F / 3.0), " ", FL$(F - 2.5), /);
  W = G; PRINT(W, " ", F < G, " ", F == 1.23, /);
  F = -2.7; W = F; I = FTOI(F); PRINT(W, " ", I, " ", FL$(-F), /);
END;
"""))

    def test_asm(self):
        self.same_as_slangc(crlf("""VAR R;
MAIN()
BEGIN
#ASM
 LD HL,5*3
 LD (_V_R),HL
#END
  PRINT(R, /);
END;
"""))

    def test_stick(self):
        # STICK in the SLB (its mark: two high bytes of an own
        # label, SLB kind 6 twice); with interrupts off it takes the mark's way
        screen = self.same_as_slangc(crlf("""VAR A, B, C, D;
MAIN()
BEGIN
  A = STICK(0); B = STICK(1); C = STICK(2);
#ASM
 DI
#END
  D = STICK(1);
#ASM
 EI
#END
  PRINT(A, " ", B, " ", C, " ", D, /);
END;
"""))
        self.assertIn("254 253 255 253", "\n".join(screen))
        com = (self.home / "SOURCE.COM").read_bytes()
        at = re.search(rb"\x11(.)\1\xD5\xD1\xED\x57", com, re.S)          # LD DE,mark: PUSH, POP, LD A,I
        self.assertIsNotNone(at)
        mark = ((0x100 + at.start() + 5) >> 8) + 0x80 & 0xFF
        self.assertEqual(com[at.start() + 1], mark)
        self.assertIn(bytes((0x21, mark, mark)), com[at.start():at.start() + 32])   # LD HL,mark
        self.run_com(com)                                                    # ours alone:
        self.assertEqual(self.m.x1_psg(7) & 0xC0, 0xC0)                     #  register 7 as it was,
        self.assertEqual(self.m.x1_psg7_at_read() & 0xC0, 0x40)             #  port B input to read it

    def test_at_and_caret_names(self):
        # @ starts a name, @ and ^ in one (slangc's Lexer); ^HL
        # stays the register variable
        screen = self.same_as_slangc(crlf("""VAR @C, B@D;
@F(X) BEGIN RETURN X + 1; END;
MAIN()
BEGIN
  B@D = 3; @C = @F(B@D);
  ^HL = 5;
  PRINT(B@D, " ", @C, /);
END;
"""))
        self.assertIn("3 4", "\n".join(screen))

    def test_arrays_at_runtime_names(self):
        # an array at a runtime name (A^B: the library's A__B),
        # 2 indices too; constant and variable indices
        screen = self.same_as_slangc(crlf("""ARRAY WORD P[8]:MAGIC^CX, BYTE W[255][1]:MAGIC^LINE_BUF,
      WORD Z[255][2]:MAGIC^OBJ_BUF;
MAIN()
BEGIN
  VAR I;
  Z[2][0] = 7; Z[2][1] = 555; Z[2][2] = 9; Z[3][0] = 11;
  P[3] = 1234; W[5][1] = 77; W[5][0] = 66;
  I = 2;
  PRINT(P[3], " ", Z[I][1], " ", Z[2][0], " ", Z[I][2], " ", Z[I + 1][0], " ", W[5][1], " ", W[5][0], /);
  PRINT(&Z[1][0] - &Z[0][0], " ", &W[1][0] - &W[0][0], /);
  IF I == 100 THEN CALLMAGIC();       // (slangc links MAGIC when the code calls it)
END;
"""))
        self.assertIn("1234 555 7 9 11 77 66", "\n".join(screen))
        self.assertIn("6 2", "\n".join(screen))

    def test_an_array_alone_links_its_runtime(self):
        # the runtime piece is linked for the array alone (no
        # call of it): IDE only (slangc links MAGIC for a call only)
        self.assertIn("Wrote SOURCE.COM", self.compile(crlf("""ARRAY WORD Z[255][2]:MAGIC^OBJ_BUF;
MAIN()
BEGIN
  Z[3][1] = 4321; Z[3][2] = 5;
  PRINT(Z[3][1], " ", Z[3][2], " ", &Z[1][0] - &Z[0][0], /);
END;
"""), "W"))
        com = (self.home / "SOURCE.COM").read_bytes()
        self.assertGreater(len(com), 7843)                       # (MAGICBASE is in)
        self.assertIn("4321 5 6", "\n".join(self.run_com(com)))

    def test_graphf(self):
        # GRAPHF.LIB (@ names, arrays at MAGIC^..., CALLMAGIC):
        # a box drawn, then back as slangc's
        graphf = (SLANG_HOME / "include" / "GRAPHF.LIB").read_bytes()
        screen = self.same_as_slangc(crlf("""CONST _PLOTSW=0,_THREE=0,_FLOAT=0,_SINCOS=1,_TILESW=1,_GHIN=$FFFF,_KPRINTF=0,_COLOR=1;
#INCLUDE GRAPHF.LIB
MAIN()
{
  @INIT();
  @BOXC(10,10,100,50,3);
  @FULLC(20,20,60,40,5);
  PRINT("DONE",/);
}
"""), {"GRAPHF.LIB": graphf})
        self.assertIn("DONE", "\n".join(screen))

    def test_magicsmpl_compiles(self):
        # the sample (it waits for keys: compiled, not run)
        (self.home / "GRAPHF.LIB").write_bytes((SLANG_HOME / "include" / "GRAPHF.LIB").read_bytes())
        self.assertEqual(self.compile((SLANG_HOME / "examples" / "MAGICSMPL.SL").read_bytes()),
                         "Compiled. No errors.")

    def test_runtime_names_too_long(self):
        # A^B looked up as A__B, whole: 32 at most
        for name, error in (("Q" * 14 + "^" + "R" * 16, "Undefined name"),        # 32: not in the library
                            ("Q" * 14 + "^" + "R" * 17, "Name longer than 32")):  # 33
            with self.subTest(name=name):
                self.start(crlf(f"ARRAY A[1]:{name};\nMAIN()\nBEGIN\nEND;\n"))
                self.cmd("C")
                with self.assertRaises(AssertionError):
                    self.wait_editor(COMPILE_STEPS)
                self.assertIn(f"Line 1: {error}", "\n".join(self.copy()))

    def test_large_arrays_work_after_the_code(self):
        # FURUI (10,000 bytes) and slcopy (about 34KB of arrays) did
        # not fit WORK at A000H: compiled again with WORK after the code (as
        # slangc places it); the COM as slangc's
        for name in ("FURUI.SL", "slcopy.sl"):
            with self.subTest(name=name):
                source = (SLANG_HOME / "examples" / name).read_bytes()
                (self.home / "SOURCE.COM").unlink(missing_ok=True)
                self.assertIn("Wrote SOURCE.COM", self.compile(source, "W"))
                mapped = (self.home / "SOURCE.MAP").read_bytes()
                work = re.search(rb"\nWORK +([0-9A-F]{4}) ", mapped)
                runtime = re.search(rb"\nRUNTIME +[0-9A-F]{4} ([0-9A-F]{4})", mapped)
                self.assertEqual(work.group(1), runtime.group(1))        # (right after the runtime)
                self.assertLess(int(work.group(1), 16), 0xA000)
                self.assertEqual(self.ide()[self.lay["IDE_WORKAT"]:self.lay["IDE_WORKAT"] + 2], b"\0\0")
                ours = (self.home / "SOURCE.COM").read_bytes()
                cmdline, data = b"", None
                if name == "slcopy.sl":                     # (a copy through its 32K buffer,
                    data = bytes((i * 7 + 3) & 255 for i in range(40000))   #  after the code)
                    (self.disk / "A" / "IN.DAT").write_bytes(data)
                    cmdline = b" IN.DAT OUT.DAT"
                (screen, files), (their_screen, their_files) = self.run_both(ours, slangc_com(source), cmdline)
                self.assertEqual(screen, their_screen)
                if data:
                    self.assertEqual(files["A/OUT.DAT"], data)
                    self.assertEqual(their_files["A/OUT.DAT"], data)

    def test_work_written_or_still_too_big(self):
        # WORK written, another error, or too big
        # after the code too: no second compile (or one only): the error
        big = "ARRAY BYTE A[60000];\nMAIN()\nBEGIN\n  A[1] = 1;\nEND;\n"
        for source, second in (("WORK $A000;\nARRAY BYTE A[12000];\nMAIN()\nBEGIN\n  A[1] = 1;\nEND;\n", False),
                               ("ARRAY BYTE A[12000];\nMAIN()\nBEGIN\n  A[1] = ;\nEND;\n", False),
                               (big, True)):
            with self.subTest(source=source):
                self.start(crlf(source))
                self.cmd("C")
                with self.assertRaises(AssertionError):
                    self.wait_editor(COMPILE_STEPS * 2)
                copy = "\n".join(self.copy())
                self.assertEqual("The arrays did not fit" in copy, second)
                self.assertTrue("Areas overlap" in copy or "Syntax error" in copy or "Expression" in copy, copy)
                self.assertEqual(self.ide()[self.lay["IDE_WORKAT"]:self.lay["IDE_WORKAT"] + 2], b"\0\0")
                self.assertIn("Compile failed. Press a key.", copy)      # (at the end: no loop)
                self.key(ord(" "))
                self.wait_editor(COMPILE_STEPS)
                self.assertIn("Errors:", self.screen()[23])

    def test_mandel(self):
        # the sample (SOROBAN.LIB: CONST @@@=SOROBAN, %@@@+$02 in
        # CONST lists and CODE, MACHINE @SWAP(2):@@@+$05, MACHINE with no
        # address): the same screen as slangc's
        lib = (SLANG_HOME / "include" / "SOROBAN.LIB").read_bytes()
        screen = self.same_as_slangc((SLANG_HOME / "examples" / "MANDEL.SL").read_bytes(), {"SOROBAN.LIB": lib})
        self.assertEqual(screen[0], "000001111111111111111122222222333557BF754332222111110000000000000000000"
                                    "00000000")

    def test_the_runtime_reaches_a_label(self):
        # a runtime piece uses the program's name (libx1_arkos: JP
        # !ARKOS_BASE + $0C for ARKOS_BGM_RESUME): a #ASM label, or an EQU
        # of one, is linked as slangc links it (+ $0C added); here a stand-in
        # for the player sets R and returns
        player = """ DS 12
 LD HL,7
 LD (_V_R),HL
 RET
"""
        for form, asm in (("label", "ARKOS_BASE:\n" + player),
                          ("EQU", "PLAYER:\n" + player + "ARKOS_BASE EQU PLAYER\n")):
            with self.subTest(form):
                (self.home / "SOURCE.COM").unlink(missing_ok=True)
                screen = self.same_as_slangc(crlf("VAR R;\nMAIN()\nBEGIN\n  ARKOS_BGM_RESUME();\n"
                                                  "  PRINT(R, /);\nEND;\n#ASM\n" + asm + "#END\n"))
                self.assertEqual(screen[0], "7")

    def test_the_runtime_reaches_no_other_name(self):
        # not defined, a VAR, a CONST ASM (slang's examples write CONST ASM
        # ARKOS_BASE = $8000; the IDE does not link it): refused at the link
        for first in ("", "VAR ARKOS_BASE;\n", "CONST ASM ARKOS_BASE = $8000;\n"):
            with self.subTest(first):
                self.start(crlf(first + "MAIN()\nBEGIN\n  ARKOS_BGM_RESUME();\nEND;\n"))
                self.cmd("C")
                with self.assertRaises(AssertionError):
                    self.wait_editor(COMPILE_STEPS)
                self.assertIn("The runtime needs a function that is not defined", "\n".join(self.copy()))

    def test_a_const_of_a_runtime_name_with_a_caret(self):
        # CONST x = A^B (the library's A__B, a data label)
        screen = self.same_as_slangc(crlf("""CONST M = MAGIC^CX, L = [%M, %MAGIC^CX+2];
ARRAY WORD P[8]:MAGIC^CX;
MAIN()
BEGIN
  PRINT(L[1] - L[0], " ", &P[0] - L[0], /);
  IF L[0] == 1 THEN CALLMAGIC();       // (slangc links MAGIC when the code calls it)
END;
"""))
        self.assertIn("2 0", "\n".join(screen))

    def test_code_labels_are_not_names(self):
        # the SLB keeps the entries and the data labels only
        self.start(crlf("ARRAY A[1]:ABSNEGCALL;\nMAIN()\nBEGIN\nEND;\n"))
        self.cmd("C")
        with self.assertRaises(AssertionError):
            self.wait_editor(COMPILE_STEPS)
        self.assertIn("Line 1: Undefined name", "\n".join(self.copy()))

    def test_include_and_if(self):
        extra = {"LIB.SL": crlf("CONST LK = 40;\nTWICE(X) BEGIN RETURN X + X; END;\n")}
        self.same_as_slangc(crlf("""#INCLUDE "LIB.SL"
MAIN()
BEGIN
#IF OS_TYPE == 0
  PRINT("LSX", /);
#ELSE
  PRINT("OTHER", /);
#ENDIF
  PRINT(TWICE(LK), /);
END;
"""), extra)


class Counts(X1Compiler):
    """A compile's overlay reads, window maps and time
    (4MHz), counted and kept under a limit. The overlays are 8K copies
    (K_SREAD)."""

    LIMITS = {  # sample: (overlay reads, window maps, seconds at 4MHz); measured 14/5/5.5,
        "hello": (18, 8, 7.0),          # 16/5/7.0, 54/5/12.0
        "statements": (20, 8, 9.0),
        "float": (66, 8, 15.0),
    }

    def counted(self, source):
        csym = build.symbols(BUILD / "COMP.sym")
        self.start(source)
        self.m.x1_prof(1)
        c0 = self.m.x1_cycles()
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        seconds = (self.m.x1_cycles() - c0) / 4e6
        reads = self.m.x1_prof_at(csym["X_OVERLAY_READ"]) // 4
        maps = self.m.x1_prof_at(csym["X_WIN_MAP"]) // 11
        self.m.x1_prof(0)
        self.assertIn("Compiled. No errors.", self.screen()[23])
        return reads, maps, seconds

    def test_counts(self):
        sources = {
            "hello": crlf('MAIN()\nBEGIN\n  PRINT("HI");\nEND;\n'),
            "statements": crlf("""CONST N = 5;
VAR G;
MAIN()
BEGIN
  VAR I;
  FOR I = 1 TO N [ PRINT(ADDW(I, G), " "); ];
  IF G > 10 THEN PRINT("BIG", /) ELSE PRINT("SMALL", /);
END;
ADDW(X, Y) BEGIN RETURN(X + Y); END;
"""),
            "float": crlf("""VAR FLOAT F, FLOAT G;
MAIN()
BEGIN
  F = 1.23; G = F * 2.0 + 1.0; PRINT(FL$(G), " ", FL$(F / 3.0), /);
END;
"""),
        }
        for name, source in sources.items():
            with self.subTest(name):
                reads, maps, seconds = self.counted(source)
                print(f"\n[x1] compile {name}: {reads} overlay reads, {maps} window maps, {seconds:.2f} s at 4MHz")
                limit = self.LIMITS[name]
                self.assertLessEqual(reads, limit[0])
                self.assertLessEqual(maps, limit[1])
                self.assertLessEqual(seconds, limit[2])


class IncludePool(X1Compiler):
    """The #INCLUDE pool's 5 pages (the last is the filer's)."""

    def test_up_to_the_pool(self):
        from test_language import big_include, INCLUDE_POOL
        for size, ok in ((32856, True), (INCLUDE_POOL, True), (INCLUDE_POOL + 1, False)):
            with self.subTest(size=size):
                (self.home / "BIG.SL").write_bytes(big_include(size))
                (self.home / "SOURCE.COM").unlink(missing_ok=True)
                source = crlf('#INCLUDE "BIG.SL"\nMAIN()\nBEGIN\n  PRINT(F(), /);\nEND;\n')
                if ok:
                    self.assertIn("Wrote SOURCE.COM", self.compile(source, "W"))
                    self.assertIn("7", self.run_com((self.home / "SOURCE.COM").read_bytes()))
                else:
                    self.start(source)
                    self.cmd("C")
                    self.to_key_wait(COMPILE_STEPS)
                    self.assertIn("Line 1: #INCLUDE file not found, too big or nested too deeply",
                                  "\n".join(self.copy()))

    def test_filer_after_a_full_pool(self):
        from test_language import big_include, INCLUDE_POOL
        (self.home / "BIG.SL").write_bytes(big_include(INCLUDE_POOL))
        status = self.compile(crlf('#INCLUDE "BIG.SL"\nMAIN()\nBEGIN\nEND;\n'))
        self.assertIn("Compiled", status)
        self.cmd("L")
        self.wait_editor()
        names = [row[:64].rstrip() for row in self.screen()[:22] if row.strip()]
        self.assertIn("BIG.SL", names)
        self.assertIn("SOURCE.SL", names)


class NotOnTheX1(X1Compiler):
    """The Next's features are errors on the X1."""

    def test_features(self):
        cases = {
            "#MODULE": (crlf("MAIN()\nBEGIN\nEND;\n#MODULE $C000 PAGE 30\nF() BEGIN END;\n#END\n"), 4),
            "__NOROM": (crlf("CONST __NOROM = 1;\nMAIN()\nBEGIN\nEND;\n"), 1),
            "__RAM2MB": (crlf("CONST __RAM2MB = 1;\nMAIN()\nBEGIN\nEND;\n"), 1),
            "Z80N": (crlf("MAIN()\nBEGIN\n#ASM\n MUL D,E\n#END\nEND;\n"), 4),
        }
        for name, (source, line) in cases.items():
            with self.subTest(name):
                self.start(source)
                self.cmd("C")
                self.to_key_wait(COMPILE_STEPS)
                text = "\n".join(self.copy())
                self.assertIn(f"Line {line}: Not available on this target", text)

    def test_stacktop_is_a_plain_const(self):
        # as slangc on a target without it: the COM is the same
        # as without it (LSX's stack), the name a CONST
        coms = []
        for name, head in (("NO", ""), ("ST", "CONST __STACKTOP = $B000;\n")):
            status = self.compile(crlf(head + "MAIN()\nBEGIN\n  PRINT(1);\nEND;\n"), "W", name + ".SL")
            self.assertIn(f"Wrote {name}.COM", status)
            coms.append((self.home / f"{name}.COM").read_bytes())
        self.assertEqual(coms[0], coms[1])
        status = self.compile(crlf("CONST __STACKTOP = $D000;\nMAIN()\nBEGIN\n  PRINT(__STACKTOP, /);\nEND;\n"), "W", "SV.SL")
        self.assertIn("Wrote SV.COM", status)
        self.assertIn("53248", self.run_com((self.home / "SV.COM").read_bytes()))

    def test_zero_is_not_a_use(self):
        status = self.compile(crlf("CONST __NOROM = 0;\nCONST __RAM2MB = 0;\nCONST __STACKTOP = 0;\n"
                                   "MAIN()\nBEGIN\nEND;\n"))            # (__STACKTOP too)
        self.assertIn("Compiled. No errors.", status)


class Edges(X1Compiler):
    """The x1's edges: the output across its 256-byte copies and
    8K pages, #ASM INCLUDE ,B across a page and at the stack (C900H), the
    areas, ESC E, the map."""

    def outcome(self, source, extra=None):
        """ESC C -> (IDE_RESULT, the compiler's screen); back in the editor."""
        for name, data in (extra or {}).items():
            (self.home / name).write_bytes(data)
        csym = build.symbols(BUILD / "COMP.sym")
        self.start(source)
        self.cmd("C")
        self.m.x1_break_at(csym["C_RESULT"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3, "no result")
        self.m.x1_break_at(65536)
        result = self.m.x1_reg(2) >> 8
        if result == 2:                                     # IR_ERRORS: "Press a key."
            self.to_key_wait(COMPILE_STEPS)
            screen = self.copy()
            self.shown = [r.rstrip() for r in self.screen()]    # (the text VRAM)
            self.key(ord(" "))
        else:
            screen = self.copy()
        self.wait_editor(COMPILE_STEPS)
        return result, screen

    def test_output_across_pages(self):
        body = "".join(f'  PRINT("{i:04d}");\n' for i in range(1100))
        self.same_as_slangc(crlf("MAIN()\nBEGIN\n" + body + "END;\n"))
        self.assertGreater(len((self.home / "SOURCE.COM").read_bytes()), 0x2000)

    def test_binary_include_across_a_page(self):
        data = bytes((i * 7) & 0xFF for i in range(9000))
        self.same_as_slangc(crlf("""CONST D0 = DATA, D1 = AFTER;
MAIN()
BEGIN
  PRINT(MEM[D0], " ", MEM[D0 + 8999], " ", MEM[D1], " ", D1 - D0, /);
END;
#ASM
DATA: include "DATA.BIN",B
AFTER: DB 99
#END
"""), {"DATA.BIN": data})
        self.assertIn(data, (self.home / "SOURCE.COM").read_bytes())

    def test_up_to_the_stack(self):
        # the program may end right at C900H (the stack below RT_BASE);
        # one byte more is an error
        source = crlf('ORG $8000;\nWORK $0200;\nMAIN() BEGIN END;\n#ASM\n include "D.BIN",B\n#END\n')
        (self.home / "D.BIN").write_bytes(bytes(16))
        self.assertEqual(self.outcome(source)[0], 1)
        ide = self.ide()
        size = 16 + 0xC900 - (ide[36] | ide[37] << 8)
        for n, ok in ((size, True), (size + 1, False)):
            with self.subTest(n=n):
                result, screen = self.outcome(source, {"D.BIN": bytes(n)})
                self.assertEqual(result, 1 if ok else 2, "\n".join(screen))
                if ok:
                    ide = self.ide()
                    self.assertEqual(ide[36] | ide[37] << 8, 0xC900)
                else:
                    self.assertTrue(any("Areas overlap or leave 0100H-CCFFH" in r for r in screen), screen)

    def test_areas(self):
        for head, ok in (("ORG $C900;\n", False),          # code into the stack
                         ("WORK $C880;\n", False),         # the IY area into the stack
                         ("WORK $0000;\n", False),         # below 0100H
                         ("WORK $B000;\n", True),
                         ("ORG $8000;\nWORK $0200;\n", True)):
            with self.subTest(head=head):
                result, screen = self.outcome(crlf(head + "MAIN() BEGIN PRINT(1); END;\n"))
                self.assertEqual(result, 1 if ok else 2, "\n".join(screen))
                # (not a WORK's error alone, or WORK written: not compiled again)
                self.assertNotIn("The arrays did not fit", "\n".join(screen))

    MAP_SOURCE = crlf("VAR G;\nMAIN()\nBEGIN\n  G = 1;\nEND;\n")

    def map_compile(self, fail=None):
        """ESC C with the map's writing disturbed: fail = (BDOS function, nth)
        -> the compiler's screen; back in the editor."""
        self.start(self.MAP_SOURCE)
        if fail:
            self.m.x1_bdos_fail(fail[0], fail[1], 1)
        before = self.m.x1_bdos_count(0x16)                 # (after the start: the compile's own)
        self.cmd("C")
        self.m.x1_break_at(build.symbols(BUILD / "COMP.sym")["C_RESULT"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3, "no result")
        self.m.x1_break_at(65536)
        screen = self.copy()
        self.map_creates = self.m.x1_bdos_count(0x16) - before
        self.wait_editor(COMPILE_STEPS)
        if fail:
            self.m.x1_bdos_fail(fail[0], 1, 0)
        return screen

    def work_files(self):
        return sorted(p.name.upper() for p in self.home.glob("~*"))

    def test_the_map_is_made_again_in_place(self):
        # SOURCE.MAP is made again by each compile with 16H, as the Next's
        # (no work files: the editor's safe steps read the folder many times,
        # slow on a floppy); a failed 16H or write leaves a warning, and the
        # compile is done
        old = b"the old map"
        (self.home / "SOURCE.MAP").write_bytes(old)
        screen = self.map_compile()
        self.assertEqual(self.map_creates, 1)
        self.assertTrue((self.home / "SOURCE.MAP").read_bytes().startswith(b"SLANG map\r\n"))
        self.assertEqual(self.work_files(), [])
        self.assertNotIn("Warning: SOURCE.MAP was not written.", screen)
        self.assertEqual(self.screen()[23].rstrip(), "Compiled. No errors.")
        for fail in ((0x16, 1), (0x26, 1)):
            with self.subTest(fail=hex(fail[0])):
                (self.home / "SOURCE.MAP").write_bytes(old)
                screen = self.map_compile(fail=fail)
                self.assertIn("Warning: SOURCE.MAP was not written.", screen)
                # (that screen is gone at once: the editor's message says it)
                self.assertEqual(self.screen()[23].rstrip(), "Compiled. No errors. (SOURCE.MAP not written)")
                self.assertEqual(self.work_files(), [])
                if fail[0] == 0x16:
                    self.assertEqual((self.home / "SOURCE.MAP").read_bytes(), old)

    def test_a_source_named_as_the_map_is_read(self):
        # #INCLUDE of a SOURCE.MAP (here or in a folder):
        # read as any include; the map is then not written to the disk
        kept = crlf("CONST K = 1;\n")
        for source in (crlf('#INCLUDE "SOURCE.MAP"\nMAIN() BEGIN PRINT(K); END;\n'),
                       crlf('MAIN() BEGIN END;\n#ASM\n include "source.map",B\n#END\n')):
            with self.subTest(source=source):
                result, screen = self.outcome(source, {"SOURCE.MAP": kept})
                self.assertEqual(result, 1, "\n".join(screen))
                self.assertEqual((self.home / "SOURCE.MAP").read_bytes(), kept)
                self.assertIn("Warning: SOURCE.MAP was not written.", screen)

    def test_a_dat_without_the_compiler(self):
        # the compiler's pages (by their names) and the SLB's
        # left out: EXTEND C gives the editor again, with no result
        from x1.test_x1_dat import dat_items
        lay = self.lay
        compiler = {lay[f"PG_COMP{i}"] for i in range(5)} | {lay["PG_COMPX"]} | \
            {lay["PG_SLB0"] + i for i in range(lay["PG_SLBN"])} | \
            {lay["PG_LIBB"] + i for i in range(lay["PG_LIBBN"])}    # (the built libraries)
        items = [i for i in dat_items(setup()["editor_dat"]) if i[0] not in compiler]
        self.assertEqual(len(items), 3)                     # the editor's two pages, EX1
        (self.home / "SLANGIDE.DAT").write_bytes(build.make_dat(items, build.version()))
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        status = self.status()
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(self.status(), status)
        self.assertEqual(self.ide()[2], 0)                  # IR_NONE
        self.assertNotIn("Compiled", self.screen()[23])

    def test_error_line_and_map(self):
        result, screen = self.outcome(crlf("MAIN()\nBEGIN\n  X = 1;\nEND;\n"))
        self.assertEqual(result, 2)
        self.assertIn("Line 3: Undefined name", screen)
        self.assertIn("Line 3: Undefined name", self.shown)   # (on the screen: CSCP)
        self.cmd("E")
        self.assertEqual(self.status()["line"], 3)
        result, _ = self.outcome(crlf("VAR G;\nMAIN()\nBEGIN\n  G = 1;\nEND;\n"))
        self.assertEqual(result, 1)
        text = (self.home / "SOURCE.MAP").read_bytes().decode("latin-1")
        self.assertTrue(text.startswith("SLANG map\r\n"), text[:40])     # (CR LF: LSX's TYPE)
        self.assertEqual(text.count("\r"), text.count("\r\n"))
        self.assertIn("MAIN", text)
        self.cmd("M")                                       # EXTEND M: PG_MAP's lines as they were
        self.wait_editor()
        self.assertTrue(any(r.startswith("F ") and r.rstrip().endswith(" MAIN") for r in self.screen()),
                        self.screen())


class ReadAgain(X1Compiler):
    """SLANGIDE.DAT read 8K at a time; the compiler's
    pages without their trailing zeros in it."""

    def page_at(self, page):
        pt = self.ksym["EM_PT"] + 3 * page
        return self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16

    def test_few_reads_at_the_start(self):
        # was 27H 256 bytes at a time: about 614 calls each of two passes;
        # now 8K at a time, read once (3 more for the built
        # libraries' pages)
        self.start(crlf("MAIN() BEGIN END;\n"))
        reads = self.m.x1_bdos_count(0x27)
        print(f"\n[x1] start-up: {reads} BDOS 27H reads")
        self.assertLessEqual(reads, 23)

    def test_a_page_read_again_is_whole(self):
        # a compiler page's tail (not in the DAT: its zeros) is 0
        # again after the DAT is read again; with a DAT that fails its CRC,
        # the IDE stops (the DAT is read once: the components' pages may be
        # half written), and the text's page is as it was
        source = crlf("MAIN() BEGIN END;\n")
        self.start(source)
        comp2, comp0 = self.page_at(self.lay["PG_COMP2"]), self.page_at(self.lay["PG_COMP0"])
        text = self.page_at(self.lay["PG_TEXT"])
        self.m.x1_emm_poke(comp2 + 0x1FFF, 0x55)
        self.m.x1_emm_poke(comp0 + 3, ord("X"))                 # the compiler's mark: read again
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Compiled. No errors.", self.screen()[23])
        self.assertEqual(self.m.x1_emm_peek(comp2 + 0x1FFF), 0)
        self.m.x1_emm_poke(comp2 + 0x1FFF, 0x55)
        self.m.x1_emm_poke(comp0 + 3, ord("X"))
        data = bytearray((self.home / "SLANGIDE.DAT").read_bytes())
        data[-1] ^= 0xFF                                        # the last entry's CRC is wrong
        (self.home / "SLANGIDE.DAT").write_bytes(bytes(data))
        self.cmd("C")
        self.run_to_lsx(COMPILE_STEPS)
        self.assertIn("damaged", self.console())
        self.assertEqual(self.emm_bytes(text, len(source)), source)


class WriteAgain(X1Compiler):
    """EXTEND W writes the last compile's output when
    it was a success, the text has not changed and it read no other file."""

    SOURCE = crlf('MAIN()\nBEGIN\n  PRINT("HI");\nEND;\n#ASM\n DB 1\n DS 300\n DB 2\n#END\n')

    def write(self):
        """EXTEND W -> the seconds it took (4MHz), the COM's bytes."""
        (self.home / "SOURCE.COM").unlink(missing_ok=True)
        c0 = self.m.x1_cycles()
        self.cmd("W")
        self.wait_editor(COMPILE_STEPS)
        seconds = (self.m.x1_cycles() - c0) / 4e6
        self.assertIn("Wrote SOURCE.COM", self.screen()[23])
        return seconds, (self.home / "SOURCE.COM").read_bytes()

    def dirty_pages(self):
        """The output pages full of an earlier compile's bytes (not 0)."""
        pt = self.ksym["EM_PT"]
        for i in range(7):
            n = self.lay["PG_OUT0"] + i
            at = self.m.x1_peek(pt + 3 * n) | self.m.x1_peek(pt + 3 * n + 1) << 8 | self.m.x1_peek(pt + 3 * n + 2) << 16
            for j in range(0x2000):
                self.m.x1_emm_poke(at + j, 0xAA)

    def test_after_a_compile_no_compile_again(self):
        self.start(self.SOURCE)
        _, fresh = self.write()                             # (it compiles: nothing before)
        self.dirty_pages()
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        seconds, again = self.write()
        self.assertLess(seconds, 1.0)                       # (a compile: about 5 s)
        self.assertEqual(again, fresh)
        self.assertNotIn(b"\xaa", again)                    # (nothing of the earlier compile)

    def test_a_change_compiles_again(self):
        self.start(self.SOURCE)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.ed_keys("DOWN")
        self.ed_keys("DOWN")
        self.ed_type(" ")                                   # (a space in PRINT's line)
        seconds, _ = self.write()
        self.assertGreater(seconds, 2.0)

    def test_after_errors_it_compiles(self):
        self.start(crlf("MAIN()\nBEGIN\n  X = 1;\nEND;\n"))
        self.cmd("C")
        self.to_key_wait(COMPILE_STEPS)
        self.key(ord(" "))
        self.wait_editor(COMPILE_STEPS)
        self.cmd("W")
        self.to_key_wait(COMPILE_STEPS)                     # (compiled again: the errors again)
        self.assertTrue(any("Undefined name" in r for r in self.copy()))
        self.key(ord(" "))
        self.wait_editor(COMPILE_STEPS)

    def test_an_include_is_taken_as_it_was(self):
        # the text alone decides; an #INCLUDE file
        # changed outside the IDE after ESC C is not seen (ESC C once again)
        (self.home / "LIB.SL").write_bytes(crlf("CONST K = 1;\n"))
        self.start(crlf('#INCLUDE "LIB.SL"\nMAIN() BEGIN PRINT(K); END;\n'))
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        (self.home / "LIB.SL").write_bytes(crlf("CONST K = 7;\n"))
        seconds, first = self.write()
        self.assertLess(seconds, 2.0)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        seconds, second = self.write()
        self.assertLess(seconds, 2.0)                       # (ESC C's output: not compiled again)
        self.assertEqual(self.run_com(first)[0], "1")       # (run_com: a fresh model)
        self.assertEqual(self.run_com(second)[0], "7")

    def test_saved_as_the_map_then_w(self):
        # compiled, then saved as SOURCE.MAP: EXTEND W
        # refuses it as a fresh one does (not the last compile's output)
        self.start(self.SOURCE)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.cmd("A")
        self.answer("SOURCE.MAP")
        self.wait_editor()
        if "Overwrite" in self.screen()[23]:
            self.ed_keys("Y")
            self.wait_editor()
        self.cmd("W")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("SOURCE.MAP is the compiler's map", self.screen()[23])
        # saved again with a name EXTEND W takes: the
        # last compile's output is whole (the refusal cleared nothing)
        self.cmd("A")
        self.answer("OK.SL")
        self.wait_editor()
        self.cmd("W")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Wrote OK.COM", self.screen()[23])
        self.start(self.SOURCE)
        _, fresh = self.write()
        self.assertEqual((self.home / "OK.COM").read_bytes(), fresh)

    def test_an_include_starts_a_block_of_0(self):
        # INCLUDE ,B at a 256-byte boundary, over 0AAH of
        # an earlier compile: right after the read, its block holds the file's
        # bytes and 0 (made 0 before the read), not 0AAH
        (self.home / "D.BIN").write_bytes(b"\x11\x22\x33")
        source = crlf('MAIN() BEGIN END;\n#ASM\n DB 5\n DS 0100H - ($ & 0FFH)\n include "D.BIN",B\n DB 6\n#END\n')
        csym = build.symbols(BUILD / "COMP.sym")
        self.start(source)
        self.dirty_pages()
        self.cmd("C")
        self.m.x1_break_at(csym["A_INCLUDE_GOT"])
        for _ in range(1000):                               # (the address in the #ASM page)
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
            if self.m.x1_peek(csym["CV_OVL"]) == self.lay["PG_COMP3"] and \
                    self.m.x1_peek(self.ksym["K_RUNNING"]) == self.lay["COMP_COMPILER"]:
                break
            self.m.x1_break_at(65536)
            self.m.x1_run(1)
            self.m.x1_break_at(csym["A_INCLUDE_GOT"])
        self.m.x1_break_at(65536)
        pc = self.m.x1_peek(csym["CV_PC"]) | self.m.x1_peek(csym["CV_PC"] + 1) << 8
        self.assertEqual(pc & 0xFF, 0)                      # (at a boundary)
        pt = self.ksym["EM_PT"] + 3 * (self.lay["PG_OUT0"] + (pc >> 13))
        page = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        block = self.emm_bytes(page + (pc & 0x1FFF), 0x100)
        self.assertEqual(block, b"\x11\x22\x33" + bytes(0xFD))
        self.wait_editor(COMPILE_STEPS)

    def test_a_part_of_a_block_by_include(self):
        # over 0AAH of an earlier compile, the
        # blocks the output starts are 0 where nothing is written (seen in
        # the pages after ESC C: past the output's end in its last block);
        # a file read by INCLUDE ,B that changes after ESC C is taken as it
        # was (the text alone decides), ESC C reads it again
        (self.home / "D.BIN").write_bytes(b"\x11\x22\x33")
        source = crlf('MAIN() BEGIN END;\n#ASM\n DB 5\n include "D.BIN",B\n DB 6\n#END\n')
        self.start(source)
        self.dirty_pages()
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        ide = self.ide()
        end = ide[36] | ide[37] << 8
        pt = self.ksym["EM_PT"] + 3 * (self.lay["PG_OUT0"] + (end >> 13))
        page = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        tail = self.emm_bytes(page + (end & 0x1FFF), 0x100 - (end & 0xFF))
        self.assertEqual(tail, bytes(len(tail)))            # (not 0AAH)
        (self.home / "D.BIN").write_bytes(b"\x44\x55\x66")
        seconds, com = self.write()
        self.assertLess(seconds, 2.0)                       # (the last output as it is)
        self.assertIn(b"\x05\x11\x22\x33\x06", com)
        self.assertNotIn(b"\xaa", com)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        seconds, com = self.write()
        self.assertLess(seconds, 2.0)                       # (ESC C's output: not compiled again)
        self.assertIn(b"\x05\x44\x55\x66\x06", com)
        self.assertNotIn(b"\xaa", com)


class WriteCom(X1Compiler):
    """EXTEND W: NAME.COM by the safe steps."""

    def test_written_and_sized(self):
        status = self.compile(crlf('MAIN()\nBEGIN\n  PRINT("HI");\nEND;\n'), "W", "HELLO.SL")
        com = (self.home / "HELLO.COM").read_bytes()
        ide = self.ide()
        self.assertEqual(len(com), (ide[36] | ide[37] << 8) - 0x100)
        self.assertIn(f"Wrote HELLO.COM ({len(com)} bytes).", status)
        self.assertEqual(com[0], 0xC3)                         # JP: the start

    def test_not_the_ide(self):
        status = self.compile(crlf("MAIN()\nBEGIN\nEND;\n"), "W", "SLANGIDE.SL")
        self.assertIn("The COM would be SLANGIDE.COM", status)

    def test_only_from_0100h(self):
        # a COM starts at 0100H; another ORG is not written
        status = self.compile(crlf("ORG $8000;\nWORK $0200;\nMAIN()\nBEGIN\nEND;\n"), "W", "O.SL")
        self.assertIn("A COM starts at 0100H", status)
        self.assertFalse((self.home / "O.COM").exists())

    def test_both_files_kept_are_named(self):
        # the new COM cannot take the name and the old one
        # cannot get it back: both stay, and the message says where
        (self.home / "HELLO.COM").write_bytes(b"OLD")
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("HI");\nEND;\n'), "HELLO.SL")
        self.cmd("W")
        self.assertEqual(self.run_editor_to("E_WRITENEX", COMPILE_STEPS), 3)   # (the map renames too)
        self.m.x1_bdos_fail(0x17, 2, 2)                     # the install, then the putting back
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Overwrite HELLO.COM", self.screen()[23])
        self.ed_keys("Y")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("The old COM is in ~SLB0.TMP, the new in ~SLC0.TMP", self.screen()[23])
        self.assertEqual((self.home / "~SLB0.TMP").read_bytes(), b"OLD")
        self.assertFalse((self.home / "HELLO.COM").exists())

    def test_the_look_for_the_com_gives_its_handle_back(self):
        # the open that sees HELLO.COM is there is closed
        # with its own handle (the prompt answered N); a file open before
        # keeps its handle
        used = self.ksym["F_USED"]
        (self.home / "HELLO.COM").write_bytes(b"OLD")
        for keep in (False, True):
            with self.subTest(keep=keep):
                self.start(crlf('MAIN()\nBEGIN\n  PRINT("HI");\nEND;\n'), "HELLO.SL")
                if keep:
                    self.m.x1_load(0xC100, b"HELLO.SL\0", 9)
                    a, cf, *_ = self.call("K_FOPEN", bc=self.lay["FA_READ"] << 8, hl=0xC100)
                    self.assertEqual((a, cf), (0, 0))
                self.cmd("W")
                self.wait_editor(COMPILE_STEPS)
                self.assertIn("Overwrite HELLO.COM", self.screen()[23])
                self.ed_keys("N")
                self.wait_editor()
                self.assertEqual([self.m.x1_peek(used + i) != 0 for i in range(4)], [keep, False, False, False])
                self.assertEqual((self.home / "HELLO.COM").read_bytes(), b"OLD")

    def test_a_com_not_seen_is_not_replaced(self):
        # EXTEND W's look for the COM fails (so it asks
        # nothing) though the COM is there: the save does not replace it
        (self.home / "HELLO.COM").write_bytes(b"OLD")
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("HI");\nEND;\n'), "HELLO.SL")
        self.cmd("W")
        self.assertEqual(self.run_editor_to("E_WRITENEX", COMPILE_STEPS), 3)
        self.m.x1_bdos_fail(0x0F, 1, 1)                     # the look: "not there"
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Writing HELLO.COM failed", self.screen()[23])
        self.assertEqual((self.home / "HELLO.COM").read_bytes(), b"OLD")
        self.assertEqual(sorted(p.name for p in self.home.glob("~*")), [])

    def test_a_text_named_as_the_map_is_not_compiled(self):
        # SOURCE.MAP would be written over by the compiler
        text = crlf("MAIN()\nBEGIN\nEND;\n")
        status = self.compile(text, "C", "SOURCE.MAP")
        self.assertIn("SOURCE.MAP is the compiler's map", status)
        self.assertEqual((self.home / "SOURCE.MAP").read_bytes(), text)

    def test_a_later_shorter_program_leaves_nothing_of_the_earlier(self):
        long = crlf('MAIN()\nBEGIN\n' + '  PRINT("ABCDEFGHIJ");\n' * 40 + 'END;\n')
        self.compile(long, "W", "P.SL")
        first = (self.home / "P.COM").read_bytes()
        (self.home / "P.SL").write_bytes(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.load("P.SL")
        self.wait_editor()
        self.cmd("W")
        self.wait_editor(COMPILE_STEPS)
        if "Overwrite" in self.screen()[23]:
            self.ed_keys("Y")
            self.wait_editor(COMPILE_STEPS)
        second = (self.home / "P.COM").read_bytes()
        self.assertLess(len(second), len(first))
        self.assertEqual(self.run_com(second), self.run_com(slangc_com(crlf("MAIN()\nBEGIN\nEND;\n"))))


if __name__ == "__main__":
    unittest.main()
