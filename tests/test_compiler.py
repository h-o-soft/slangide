"""Tests for the compiler component (tests C1-C7, R11).

The source is written as SOURCE.SL on the model's card; L loads it as the
text and C compiles and runs it, as a person would until the editor exists.
C1 runs the same source compiled by the net8 slangc (tests/README.md) as RUN.BIN and
compares what both runs hand to the runtime's PRT, one character at a time.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from harness import KEYS, SLANG_HOME, SLANGC, Machine, build, setup

STEPS = 400_000_000


def setUpModule():
    setup()


def parse_map(text):
    """SOURCE.MAP -> {'areas': {...}, 'F'/'V'/'C'/'R'/'P': {name: fields}}."""
    result = {"areas": {}}
    for line in text.replace("\r\n", "\r").split("\r"):
        fields = line.split()
        if not fields or line.startswith("SLANG map"):
            continue
        if len(fields[0]) > 1:
            result["areas"][fields[0]] = (int(fields[1], 16), int(fields[2], 16))
        else:
            result.setdefault(fields[0], {})[fields[-1]] = [int(f, 16) for f in fields[1:-1]]
    return result


class Run:
    def __init__(self, compiled, output, screen, map_text):
        self.compiled, self.output, self.screen = compiled, output, screen
        self.map = parse_map(map_text) if map_text else None

    @property
    def text(self):
        return self.output.decode("latin-1")


class CompilerMachine(Machine):
    def hold(self, ch):
        row, bit = KEYS[ch]
        self.m.nx_keys(row, 0xFF ^ (1 << bit))
        self.assertEqual(self.run_to(self.k("K_KEY_GOT")), 3)
        self.m.nx_keys(8, 0)

    def compile_run(self, source, keys=(), on_launch=None):
        """Compile SOURCE.SL in the IDE and run it, KEYS ((row, bit) pairs)
        held from its start; on_launch(map) as the program is about to start
        (the compiler, which runs at the same addresses, done). Returns a Run."""
        (self.root / "SOURCE.SL").write_bytes(source.encode("latin-1"))
        self.boot()
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.m.nx_break_also(self.k("K_KEY_IDLE"))
        result = self.run_to(self.k("K_RUNIMAGE"), STEPS)
        self.m.nx_break_also(65536)
        self.assertEqual(result, 3, f"compiler stuck at {self.m.nx_reg(0):04x}")
        compiled = self.m.nx_reg(0) == self.k("K_RUNIMAGE")
        self.image = self.output_pages() if compiled and getattr(self, "keep_image", False) else None
        map_path = self.root / "SOURCE.MAP"
        map_text = map_path.read_bytes().decode("latin-1") if compiled and map_path.exists() else ""
        if compiled:
            # watch PRT only once the program starts: the gate runs at the
            # same MMU4 addresses while the kernel prepares the run
            self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3)
            for row, bit in keys:
                self.m.nx_key_add(row, 0xFF ^ (1 << bit))
            if on_launch:
                on_launch(parse_map(map_text))
            prt = parse_map(map_text).get("P", {}).get("PRT")
            self.m.nx_watch(prt[0] if prt else 65536)
            self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3, "the program did not return")
            self.m.nx_keys(8, 0)
            output = bytes(self.m.nx_watched(i) for i in range(self.m.nx_watch_len()))
            self.m.nx_watch(65536)
            self.wait_key(STEPS)
        else:
            output = b""
        return Run(compiled, output, self.text(), map_text)

    def slangc_run(self, source):
        """The same source through slangc (zxn) as RUN.BIN. Returns the PRT output."""
        if not SLANGC.is_file():
            self.skipTest("slangc (net8) not found")
        work = Path(self.temp.name) / "slangc"
        work.mkdir(exist_ok=True)
        (work / "T.SL").write_bytes(source.encode("latin-1"))
        for name, data in getattr(self, "extra", {}).items():     # #INCLUDE files
            (work / name).write_bytes(data)
        env = dict(os.environ, DOTNET_ROOT=os.environ.get("DOTNET_ROOT", str(Path.home() / ".dotnet")),
                   SLANG_HOME=str(SLANG_HOME))
        result = subprocess.run([str(SLANGC), "-E", "zxn", "-o", str(work / "T.ASM"), str(work / "T.SL")],
                                env=env, capture_output=True, text=True)
        if result.returncode:
            self.fail("slangc: " + result.stdout + result.stderr)
        subprocess.run([build.find_assembler(None), "-i", "T.ASM", "-bin", "T.BIN", "-sym", "T.SYM", "-f"],
                       cwd=work, check=True, capture_output=True)
        sym = {k.upper(): v for k, v in build.symbols(work / "T.SYM").items()}
        shutil.copyfile(work / "T.BIN", self.root / "RUN.BIN")
        self.boot()
        self.m.nx_natural_frames(0)              # its own start-up does EI without a table
        self.hold("R")
        self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3)
        self.m.nx_watch(sym["PRT"])
        self.assertEqual(self.m.nx_run(STEPS, 1), 1, "the slangc program did not reach its HALT")
        return bytes(self.m.nx_watched(i) for i in range(self.m.nx_watch_len()))

    def same_as_slangc(self, source):
        ours = self.compile_run(source)
        self.assertTrue(ours.compiled, "\n".join(ours.screen.splitlines()[:12]))
        self.power_on()
        theirs = self.slangc_run(source)
        self.assertEqual(ours.text, theirs.decode("latin-1"))
        return ours


class Component(CompilerMachine):
    def test_hello(self):
        run = self.compile_run('MAIN() BEGIN PRINT("HI",/); END;\n')
        self.assertTrue(run.compiled)
        self.assertEqual(run.text, "HI\r")
        self.assertIn("Last run: END", run.screen)


class C1Baseline(CompilerMachine):
    def test_t1(self):
        self.same_as_slangc("""CONST N = 5;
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
END;
ADDW(X, Y)
BEGIN
  RETURN(X + Y);
END;
""")

    def test_operators(self):
        self.same_as_slangc("""VAR G, A, BYTE BB;
MAIN()
BEGIN
  G = 1234;
  A = G * 3 / 2 MOD 5; PRINT(A, " ");
  A = G / 7; PRINT(A, " "); A = G MOD 7; PRINT(A, " ");
  A = (G << 2) >> 1; PRINT(A, " ");
  A = G AND $FF OR 1 XOR 2; PRINT(A, " ");
  A = NOT G; PRINT(A, " "); A = NOT 0; PRINT(A, " ");
  A = CPL G; PRINT(A, " "); A = -G; PRINT(A, " ");
  A = HIGH G + LOW G; PRINT(A, /);
  PRINT(G < 3, G <= 1234, G >= 1235, G > 2, G == 1234, G <> 1234, G != 1, /);
  PRINT(3 < G, 1234 <= G, 1235 >= G, 2 > G, 1234 == G, /);
  BB = 300; PRINT(BB, " "); BB = BB + 250; PRINT(BB, /);
  PRINT(65535 + 1, " ", 0 - 1, " ", 7 / 0, " ", 7 MOD 0, /);
  PRINT(-3 * 4, " ", 100 / 7 * 7 + 100 MOD 7, " ", 1 << 15, " ", 32768 >> 15, /);
END;
""")

    def test_constant_shifts(self):
        # by the low 4 bits of the count, folded or not (slang #259)
        self.same_as_slangc("""VAR N, M;
MAIN() BEGIN N = 16; M = 17;
  PRINT(1 << 16, " ", 32768 >> 17, " ", 3 << 15, " ", 1 << N, " ", 1 << 15, /);
  PRINT(1 << 17, " ", 1 << M, " ", 32768 >> 16, " ", 32768 >> N, " ", -1 >> 20, " ", 5 << 256, /);
END;
""")

    def test_mixed_comparisons_and_escapes(self):
        self.same_as_slangc(r"""VAR A;
MAIN()
BEGIN
  A = 2;
  PRINT(0 == 1 < 2, " ", 1 == A > 1, " ", A < 3 == 1, " ", 0 != A >= 2, /);
  PRINT("\x41\X42\x4", "[\N\0\q\"]", "\c\R\L\u\D", /);
  PRINT('\x30', " ", 'A', " ", '\/', /);
END;
""")

    def test_number_forms(self):
        self.same_as_slangc("""CONST H = 0x1F, B = 1010B;
VAR X;
MAIN() BEGIN X = 0X10 + $20 + 30H + 0FFH; PRINT(X, " ", H, " ", B, " ", 0x0, " ", 'A', /); END;
""")

    def test_parenthesized_targets(self):
        self.same_as_slangc("""VAR G;
MAIN()
BEGIN
  VAR X, Y;
  (X) = 3;
  ((Y)) = X + 1;
  (G) = (X) * Y;
  PRINT(X, " ", Y, " ", G, " ", (G) = 7, " ", G, /);
END;
""")

    def test_loops_and_labels(self):
        self.same_as_slangc("""VAR G, N;
MAIN()
BEGIN
  VAR I, J;
  G = 3; N = 0;
  FOR I = 6 DOWNTO G [ PRINT(I, " "); ];
  PRINT(/);
  FOR I = 1 TO G * 2 DO [ PRINT(I, " "); ]
  PRINT(/);
  FOR I = 65533 TO 65534 [ N = N + 1; ];
  PRINT(N, " ", I, /);
  J = 0;
  AGAIN:
  J = J + 1;
  IF J < 5 THEN GOTO AGAIN;
  PRINT(J, /);
  GOTO SKIP;
  PRINT("NOT HERE", /);
  SKIP:
  I = 10;
  WHILE I > 2 DO
    I = I - 3;
    PRINT(I, " ");
  WEND;
  PRINT(/);
  I = 0;
  WHILE I < 3 [ I = I + 1; IF I == 2 THEN PRINT("two ") ELSEIF I == 3 THEN PRINT("three") ELSE PRINT("one "); ];
  PRINT(/);
END;
""")

    def test_functions(self):
        self.same_as_slangc("""VAR DEPTH;
MAIN()
BEGIN
  VAR S;
  S = "TEXT";
  PRINT(FACT(7), " ", FIB(15), " ", SUM3(1, 2, 3), " ", TWICE(SUM3(4, 5, 6)), /);
  PRINT(NOARG(), " ", PEEKC(S) - S, " ", PEEKC(S + 3) - S, /);
  PRINT(MANY(1, 2, 3, 4, 5, 6, 7, 8), /);
  DEPTH = 0;
  DEEP(20);
  PRINT(DEPTH, /);
END;
FACT(N) BEGIN IF N <= 1 THEN RETURN 1; RETURN N * FACT(N - 1); END;
FIB(N)
BEGIN
  IF N < 2 THEN RETURN(N);
  RETURN FIB(N - 1) + FIB(N - 2);
END;
SUM3(A, B, C) BEGIN VAR T; T = A + B; T = T + C; END(T);
TWICE(X) BEGIN RETURN X + X; END;
NOARG() BEGIN RETURN 42; END;
PEEKC(P) BEGIN RETURN P; END;
MANY(A, B, C, D, E, F, G, H) BEGIN RETURN A + B * 10 + H * 100; END;
DEEP(N) BEGIN IF N == 0 THEN RETURN; DEPTH = DEPTH + 1; DEEP(N - 1); END;
""")


def errors(run):
    """'Line n: message' lines from the compiler's screen -> [(n, message)]."""
    return [(int(m.group(1)), m.group(2)) for m in re.finditer(r"^Line (\d+): (.*)$", run.screen, re.M)]


class C2Forward(CompilerMachine):
    def test_undefined_function(self):
        run = self.compile_run("MAIN()\nBEGIN\n  NOPE(1);\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run), [(3, "Undefined name")])

    def test_undefined_label(self):
        run = self.compile_run("MAIN()\nBEGIN\n  GOTO NOWHERE;\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual([m for _, m in errors(run)], ["Label used but not defined"])

    def test_typed_forward(self):
        # C2b within WORD/BYTE: typed parameters and results, called before
        # the definition
        self.same_as_slangc("""MAIN()
BEGIN
  PRINT(FA(1, 300), " ", FB(2), " ", FC(), /);
END;
FA(WORD A, BYTE B) BEGIN RETURN A + B; END;
FB:WORD(X) BEGIN RETURN X * 3; END;
FC:BYTE() BEGIN RETURN 7; END;
""")

    def test_byte_locals_are_words(self):
        self.same_as_slangc("""VAR V;
MAIN()
BEGIN
  VAR BYTE LB, W;
  LB = 300;
  W = LB;
  V = FB(300);
  PRINT(LB, " ", W, " ", V, /);
END;
FB(BYTE P) BEGIN VAR BYTE Q; Q = P; RETURN Q; END;
""")

    def test_typed_count(self):
        run = self.compile_run("MAIN()\nBEGIN\n  F(1);\nEND;\nF(WORD A, WORD B) BEGIN END;\n")
        self.assertEqual(errors(run), [(3, "Wrong number of arguments")])
        self.power_on()
        run = self.compile_run("MAIN() BEGIN F(1); END;\nF(A, B) BEGIN END;\n")
        self.assertTrue(run.compiled)                # untyped: not checked (as slangc)


class CodePages(CompilerMachine):
    def test_damaged_compiler_and_library_pages(self):
        # a program that maps the compiler or library pages and writes there:
        # the kernel finds them by CRC and reads them again from the NEX
        (self.root / "SOURCE.SL").write_bytes(HELLO.encode())
        self.boot()
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3)
        pages = self.pages()
        for name, offset in (("PG_COMP0", 0x0100), ("PG_COMP1", 0x1000), ("PG_COMP2", 0x0200),
                             ("PG_SLB2", 0x1FF0)):
            for i in range(16):
                self.m.nx_phys_poke(pages[self.lay[name]], offset + i, 0xEE)
        self.wait_key(STEPS)
        self.assertIn("DEMO-RELOADED", self.text())
        nex = (self.root / "SLANGIDE.NEX").read_bytes()
        for name, base in (("PG_COMP0", self.lay["OFF_COMP"]), ("PG_COMP1", self.lay["OFF_COMP"] + 0x2000),
                           ("PG_COMP2", self.lay["OFF_COMP"] + 0x4000), ("PG_SLB2", self.lay["OFF_SLB"] + 0x4000)):
            self.assertEqual(self.phys_bytes(pages[self.lay[name]], 0, 0x2000), nex[base:base + 0x2000], name)
        # and the next compile works
        self.hold("C")
        self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3)
        self.wait_key(STEPS)
        self.assertIn("Last run: END, files closed 0", self.text())
        self.assertNotIn("DEMO-RELOADED", self.text())


class IdeBlock(CompilerMachine):
    def ide(self, field, size=1):
        at = self.k("K_IDE") + self.lay[field]
        return self.m.nx_peek(at) | (self.m.nx_peek(at + 1) << 8 if size == 2 else 0)

    def test_result_and_first_error(self):
        run = self.compile_run("MAIN()\nBEGIN\n  VAR A;\n  A = ;\n  A = (;\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual(self.ide("IDE_RESULT"), self.lay["IR_ERRORS"])
        self.assertEqual(self.ide("IDE_ERRORS"), 2)
        self.assertEqual(self.ide("IDE_ERRLINE", 2), 4)
        self.power_on()
        run = self.compile_run(HELLO)
        self.assertEqual(self.ide("IDE_RESULT"), self.lay["IR_OK"])
        self.assertEqual(self.ide("IDE_ERRORS"), 0)

    def test_compile_only(self):
        (self.root / "SOURCE.SL").write_bytes(HELLO.encode())
        self.boot()
        self.press("L")
        self.wait_key()
        self.m.nx_poke(self.k("K_IDE") + self.lay["IDE_MODE"], self.lay["IDE_COMPILEONLY"])
        self.hold("C")
        self.m.nx_break_also(self.lay["RT_LAUNCH"])
        self.assertEqual(self.run_to(self.k("K_KEY_IDLE"), STEPS), 3)
        self.m.nx_break_also(65536)
        self.assertEqual(self.m.nx_reg(0), self.k("K_KEY_IDLE"))        # never launched
        self.assertEqual(self.ide("IDE_RESULT"), self.lay["IR_OK"])
        self.assertIn("R: run RUN.BIN", self.text())
        self.assertTrue((self.root / "SOURCE.MAP").exists())

    def test_user_screen_is_kept(self):
        run = self.compile_run(HELLO)
        self.assertEqual(run.text, "HI\r")
        kept = self.phys_bytes(self.pages()[self.lay["PG_USCREEN"]], 0, 0x1B00)
        # "HI" at the top left: PRT drew 8 pixel rows of each glyph
        self.assertTrue(any(kept[0x100 * row] for row in range(1, 7)))
        self.assertTrue(any(kept[0x100 * row + 1] for row in range(1, 7)))


class LongText(CompilerMachine):
    def test_text_over_several_pages(self):
        # the text spans PG_TEXT.. (8K a page); the compiler, the
        # autosave and its read-back follow it across the pages
        filler = "".join(f"// filler line {i:05d} " + "x" * 40 + "\r\n" for i in range(300))
        source = filler + 'MAIN() BEGIN PRINT("LONG", /); END;\r\n' + filler
        self.assertGreater(len(source), 3 * 8192)
        run = self.compile_run(source)
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "LONG\r")
        saved = [p.read_bytes() for p in self.root.iterdir() if p.name.upper().startswith("AUTO")]
        self.assertIn(source.encode(), saved)

    def test_text_too_long(self):
        (self.root / "SOURCE.SL").write_bytes(b"x" * 65536)
        self.boot()
        self.press("L")
        self.wait_key()
        self.assertEqual(self.m.nx_peek(self.k("K_TEXTLEN")) | self.m.nx_peek(self.k("K_TEXTLEN") + 1) << 8, 0)


class TextLoad(CompilerMachine):
    def test_flags(self):
        self.boot()
        name = self.lay["K_DATA"] - 0x80
        for i, ch in enumerate(b"SOURCE.SL\0"):
            self.m.nx_poke(name + i, ch)
        (self.root / "SOURCE.SL").write_bytes(b"MAIN() BEGIN END;\n")
        _, carry = self.call("K_TEXTLOAD", hl=name)
        self.assertEqual(carry, 0)
        self.assertEqual(self.m.nx_peek(self.k("K_TEXTLEN")), 18)
        (self.root / "SOURCE.SL").unlink()
        _, carry = self.call("K_TEXTLOAD", hl=name)
        self.assertEqual(carry, 1)
        self.assertEqual(self.m.nx_peek(self.k("K_TEXTLEN")), 0)


class Names(CompilerMachine):
    def test_runtime_names_are_separate(self):
        # user names equal to runtime helpers neither hide nor clash with them
        run = self.compile_run("VAR MPRNT;\nMAIN() BEGIN VAR P10, MULHLDE; MULHLDE = 6; P10 = 7;\n"
                               "  MPRNT = P10 * MULHLDE; PRINT(\"=\", MPRNT, /); END;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "=42\r")
        self.assertIn("P10", run.map["R"])

    def test_headers_and_labels_across_lines(self):
        run = self.compile_run("MAIN\n()\nBEGIN\n  VAR I;\n  I = F /* c */ (2);\n  L1\n  :\n"
                               "  I = I + 1;\n  IF I < 5 THEN GOTO L1;\n  PRINT(I, /);\nEND;\n"
                               "F /* comment */ (X)\nBEGIN RETURN X; END;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "5\r")


class C2cConstForward(CompilerMachine):
    def test_forward_values(self):
        self.same_as_slangc("""CONST A = B + 1, B = 2;
CONST C = D * 2 + A;
CONST D = 7;
VAR V;
MAIN()
BEGIN
  V = A;
  PRINT(A, " ", B, " ", C, " ", D, " ", V, /);
END;
""")

    def test_chains(self):
        # the prescan resolves chains in rounds (slangc since slang #257)
        run = self.same_as_slangc("CONST X = Y * 2;\nCONST Y = Z + 1;\nCONST Z = 3;\n"
                                  "MAIN() BEGIN PRINT(X, \" \", Y, \" \", Z, /); END;\n")
        self.assertEqual(run.text, "8 4 3\r")

    def test_local_const(self):
        # CONST inside a function (slangc since slang #261)
        run = self.same_as_slangc("CONST X = 2;\nMAIN()\nBEGIN\n  CONST L = X + 100;\n  PRINT(L, /);\nEND;\n")
        self.assertEqual(run.text, "102\r")

    def test_local_const_limits(self):
        # as slangc: not with a global's name; a local is not a name #IF knows
        # (slangc refuses that too; here it is just unknown, so 0)
        run = self.compile_run("CONST K = 1;\nMAIN()\nBEGIN\n  CONST K = 2;\n  PRINT(K, /);\nEND;\n")
        self.assertEqual(errors(run), [(4, "Name already defined")])
        self.power_on()
        run = self.compile_run("MAIN()\nBEGIN\n  CONST FL = 1;\n#IF FL\n  PRINT(1, /);\n#ENDIF\n"
                               "  PRINT(2, /);\nEND;\n")
        self.assertEqual(run.text, "2\r")

    def test_reserved_function_names(self):
        # functions named as Z80 instructions and registers (slangc since slang #260)
        run = self.same_as_slangc("MAIN() BEGIN PRINT(ADD(2, 3), \" \", F(), \" \", H(1), /); END;\n"
                                  "ADD(X, Y) BEGIN RETURN X + Y; END;\nF() BEGIN RETURN 7; END;\n"
                                  "H(X) BEGIN RETURN ADD(X, F()); END;\n")
        self.assertEqual(run.text, "5 7 8\r")

    def test_malformed_const(self):
        run = self.compile_run("CONST X;\nCONST Y = 2;\nMAIN() BEGIN PRINT(Y, /); END;\n")
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run), [(1, "'=' expected")])

    def test_cycle_and_unknown(self):
        run = self.compile_run("CONST P = Q;\nCONST Q = P;\nCONST R = NOPE + 1;\nMAIN() BEGIN END;\n")
        self.assertFalse(run.compiled)
        self.assertEqual(sorted(errors(run)), [(1, "CONST depends on itself or is undefined"),
                                               (2, "CONST depends on itself or is undefined"),
                                               (3, "CONST depends on itself or is undefined")])


class C3Limits(CompilerMachine):
    def locals_source(self, count):
        lines = ["MAIN()", "BEGIN"] + [f"  VAR L{i};" for i in range(count)] + ["  L0 = 1;", "END;"]
        return "\n".join(lines) + "\n"

    def test_top_level_without_semicolons(self):
        run = self.compile_run("WORK $D000\nVAR X\nCONST K = 4\nCONST L = K + 1 ORG $8000\n"
                               "MAIN() BEGIN X = L; PRINT(X, /); END;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "5\r")

    def test_declarations_without_semicolons(self):
        run = self.compile_run("MAIN() BEGIN VAR X VAR Y; X=1; Y=2; PRINT(X+Y,/); END;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "3\r")

    def test_locals(self):
        self.assertTrue(self.compile_run(self.locals_source(120)).compiled)     # 240 bytes
        self.power_on()
        run = self.compile_run(self.locals_source(121))
        self.assertEqual([m for _, m in errors(run)], ["More than 240 bytes of locals"])

    def test_parameters(self):
        run = self.compile_run("MAIN() BEGIN END;\nF(A,B,C,D,E,F,G,H,I) BEGIN END;\n")
        self.assertEqual([m for _, m in errors(run)], ["More than 8 parameters"])

    def test_nesting(self):
        def nested(n):
            return ("MAIN()\nBEGIN\n  VAR I;\n" + "  WHILE I [\n" * n + "  I = 0;\n" + "  ]\n" * n
                    + "END;\n")
        self.assertTrue(self.compile_run(nested(16)).compiled)
        self.power_on()
        run = self.compile_run(nested(17))
        self.assertIn("Loops nested deeper than 16", [m for _, m in errors(run)])

    def test_line_length(self):
        pad = "MAIN() BEGIN END; //"
        self.assertTrue(self.compile_run(pad + "x" * (255 - len(pad)) + "\n").compiled)
        self.power_on()
        run = self.compile_run(pad + "x" * (256 - len(pad)) + "\n")
        self.assertEqual(errors(run), [(1, "Line longer than 255 characters")])

    def test_name_length(self):
        self.assertTrue(self.compile_run("VAR " + "N" * 32 + ";\nMAIN() BEGIN END;\n").compiled)
        self.power_on()
        run = self.compile_run("VAR " + "N" * 33 + ";\nMAIN() BEGIN END;\n")
        self.assertEqual(errors(run)[0], (1, "Name longer than 32 characters"))

    def test_deep_nesting(self):
        for body in ("[" * 1000 + "]" * 1000, "X = " + "(" * 1000 + "1" + ")" * 1000 + ";"):
            with self.subTest(body=body[:6]):
                self.power_on()
                run = self.compile_run("VAR X;\nMAIN()\nBEGIN\n" + "\n".join(
                    body[i:i + 200] for i in range(0, len(body), 200)) + "\nEND;\n")
                self.assertFalse(run.compiled)
                self.assertEqual([m for _, m in errors(run)], ["Nested too deeply"])
        self.power_on()
        run = self.compile_run("VAR X;\nMAIN() BEGIN X = " + "(" * 30 + "1" + ")" * 30 + "; [[[[[[[[[[ ]]]]]]]]]] END;\n")
        self.assertTrue(run.compiled, run.screen)

    def test_symbol_table_full(self):
        for form in ("VAR {name};", "CONST {name} = 1;", "{name}() BEGIN END;"):
            with self.subTest(form=form):
                self.power_on()
                names = "\n".join(form.format(name=f"V{i:03d}") for i in range(400))
                run = self.compile_run(names + "\nMAIN() BEGIN END;\n")
                self.assertFalse(run.compiled)
                self.assertIn("Symbol table full", [m for _, m in errors(run)])
                self.assertIn("Compile failed", run.screen)


class C4Errors(CompilerMachine):
    def test_lines_and_limit(self):
        source = "MAIN()\nBEGIN\n  VAR A;\n  A = ;\n  A = 1;\n  A = (2;\nEND;\n"
        run = self.compile_run(source)
        self.assertEqual([n for n, _ in errors(run)], [4, 6])
        self.power_on()
        source = "MAIN()\nBEGIN\n" + "  1 = ;\n" * 15 + "END;\n"
        run = self.compile_run(source)
        self.assertEqual(len(errors(run)), 10)
        self.assertIn("Too many errors.", run.screen)

    def test_again_after_errors(self):
        run = self.compile_run("MAIN() BEGIN X = 1; END;\n")
        self.assertFalse(run.compiled)
        self.press(" ")
        self.wait_key()
        (self.root / "SOURCE.SL").write_bytes(b'MAIN() BEGIN PRINT("OK",/); END;\n')
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3)
        self.wait_key(STEPS)
        self.assertIn("Last run: END", self.text())


HELLO = 'MAIN() BEGIN PRINT("HI",/); END;\n'


class C5Link(CompilerMachine):
    def test_only_used_pieces(self):
        run = self.compile_run(HELLO)
        self.assertNotIn("MULHLDE", run.map["P"])
        self.assertIn("PRT", run.map["P"])
        self.power_on()
        run = self.compile_run("VAR A;\nMAIN() BEGIN A = 3; PRINT(A * A, /); END;\n")
        self.assertIn("MULHLDE", run.map["P"])
        self.assertEqual(run.text, "9\r")

    def test_fallthrough_order(self):
        run = self.compile_run(HELLO)
        p = run.map["P"]
        for first, second in (("PCRONE", "PCR"), ("PCR", "PCR1"), ("PCR1", "PSTR")):
            self.assertEqual(p[first][0] + p[first][1], p[second][0], (first, second))

    def test_works_and_closure(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import libpack
        slb = libpack.Slb((Path(os.environ.get("SLANGIDE_BUILD", Path(__file__).resolve().parent.parent
                                               / "build/test")) / "SLANGZXN.SLB").read_bytes())
        run = self.compile_run(HELLO)
        areas = run.map["areas"]
        placed = {slb.lookup(name)[0] for name in run.map["P"]}
        for piece in placed:
            for dep in slb.piece(piece)["deps"]:
                self.assertIn(dep, placed)
        work, works, iy = areas["WORK"], areas["WORKS"], areas["IY"]
        self.assertEqual(works[0], work[0])                 # no user globals here
        self.assertLessEqual(works[1], iy[0])
        self.assertEqual(iy, (work[0] + 0x100, work[0] + 0x200))
        self.assertEqual(areas["RUNTIME"][0], areas["CODE"][1])


class C6Areas(CompilerMachine):
    def check(self, head, ok):
        run = self.compile_run(head + HELLO)
        if ok:
            self.assertTrue(run.compiled, run.screen)
        else:
            self.assertFalse(run.compiled)
            self.assertTrue(errors(run), run.screen)
        return run

    def test_overlaps_and_limits(self):
        for head, ok in (("ORG $D000;\n", False),          # code over WORK
                         ("WORK $DB80;\n", False),         # IY area into the stack
                         ("WORK $FC00;\n", False),         # into the reserved area
                         ("ORG $7000;\n", False),          # below U4
                         ("WORK $DA00;\n", True),          # IY area ends right at the stack
                         ("WORK $DA01;\n", False),
                         ("CONST __STACKTOP = $F000;\n", True)):
            with self.subTest(head=head):
                self.power_on()
                self.check(head, ok)


    def test_wrapping_iy_area(self):
        run = self.compile_run("CONST __IYSIZE = $3000;\nMAIN() BEGIN END;\n")
        self.assertFalse(run.compiled)
        self.assertIn("Areas overlap or leave 8000H-FCFFH", [m for _, m in errors(run)])

    def test_iy_area_wrapping_to_work(self):
        run = self.compile_run("CONST __IYSIZE = $FF00;\nMAIN() BEGIN END;\n")
        self.assertFalse(run.compiled)
        self.assertIn("Areas overlap or leave 8000H-FCFFH", [m for _, m in errors(run)])

    def test_work_wrapping_before_iy(self):
        funcs = "".join(f"F{n}()\n" + "".join(f"VAR S{n}_{i};\n" for i in range(128)) + "BEGIN END;\n"
                        for n in range(4))
        run = self.compile_run("WORK $FC00;\nCONST __IYSIZE = $FB00;\n" + funcs + "MAIN() BEGIN END;\n")
        self.assertFalse(run.compiled)
        self.assertIn("Areas overlap or leave 8000H-FCFFH", [m for _, m in errors(run)])

    def test_code_full_in_prologue(self):
        run = self.compile_run("ORG $FCFC;\nMAIN() BEGIN VAR X; X = 1; END;\n")
        self.assertFalse(run.compiled)
        self.assertIn("Code does not fit", [m for _, m in errors(run)])
        self.assertIn("Compile failed", run.screen)
        self.press(" ")
        self.wait_key()
        self.assertIn("R: run RUN.BIN", self.text())

    def test_unaligned_stack_top(self):
        # the guard is rounded down to 16 bytes: that byte belongs to WORK here
        run = self.compile_run("CONST __STACKTOP = $E001;\nWORK $DA01;\nMAIN() BEGIN END;\n")
        self.assertFalse(run.compiled)
        self.power_on()
        run = self.compile_run("CONST __STACKTOP = $E001;\nWORK $DA00;\nMAIN() BEGIN END;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertIn("Last run: END", run.screen)
        self.assertNotIn("STACK-GUARD", run.screen)
        self.assertEqual(run.map["areas"]["STACK"], (0xDC00, 0xE001))

    def test_stack_top(self):
        run = self.compile_run("CONST __STACKTOP = $F000;\nVAR D;\n"
                               "MAIN() BEGIN DEEP(10); PRINT(D, /); END;\n"
                               "DEEP(N) BEGIN IF N == 0 THEN RETURN; D = D + 1; DEEP(N - 1); END;\n")
        self.assertEqual(run.text, "10\r")
        u = [self.pages()[self.lay["PG_U4"] + i] for i in range(4)]

        def peek(address):
            return self.m.nx_phys(u[(address >> 13) - 4], address & 0x1FFF)

        # the calls left return addresses just below F000H, none below E000H
        self.assertTrue(any(peek(a) for a in range(0xEFE0, 0xF000)))
        self.assertFalse(any(peek(a) for a in range(0xDFE0, 0xE000)))
        self.assertIn("Last run: END", run.screen)
        self.assertNotIn("STACK-GUARD", run.screen)      # the guard moved with the stack


class C7Map(CompilerMachine):
    SOURCE = """VAR G, BYTE B;
CONST K = 77;
MAIN()
BEGIN
  G = 1234; B = 56;
  PRINT(F(), /);
END;
F() BEGIN VAR X; X = K; RETURN X; END;
"""

    def test_addresses(self):
        run = self.compile_run(self.SOURCE)
        self.assertEqual(run.text, "77\r")
        u = [self.pages()[self.lay["PG_U4"] + i] for i in range(4)]

        def peek(address):
            return self.m.nx_phys(u[(address >> 13) - 4], address & 0x1FFF)

        g, b = run.map["V"]["G"], run.map["V"]["B"]
        self.assertEqual((g[1], b[1]), (2, 1))
        self.assertEqual(peek(g[0]) | peek(g[0] + 1) << 8, 1234)
        self.assertEqual(peek(b[0]), 56)
        self.assertEqual(run.map["C"]["K"], [77, 2])                      # value, line
        self.assertEqual(run.map["F"]["F"][1], 8)
        self.assertEqual(run.map["V"]["G"][2], 1)
        f = run.map["F"]["F"][0]
        self.assertEqual([peek(f + i) for i in range(3)], [0xFD, 0xE5, 0x01])   # PUSH IY / LD BC
        self.assertEqual([peek(0x8000), peek(0x8001) | peek(0x8002) << 8],
                         [0xC3, run.map["P"]["SLANGINIT"][0]])
        mapping = self.lay["PG_MAP"]
        length = self.m.nx_phys(self.pages()[mapping], 0) | self.m.nx_phys(self.pages()[mapping], 1) << 8
        memory = bytes(self.m.nx_phys(self.pages()[mapping], 2 + i) for i in range(length))
        self.assertEqual(memory, (self.root / "SOURCE.MAP").read_bytes())
        self.assertEqual(self.m.nx_unsynced_kernel_closes(), 0)        # synced before the close

    def test_map_short_write(self):
        (self.root / "SOURCE.SL").write_bytes(HELLO.encode())
        self.boot()
        self.press("L")
        self.wait_key()
        self.m.nx_fail_hook(0x9E, 1, 1)                      # the next F_WRITE is short
        self.hold("C")
        self.assertEqual(self.run_to(self.k("K_RUNIMAGE"), STEPS), 3)
        self.assertIn("Warning: SOURCE.MAP was not written.", self.text())
        self.wait_key(STEPS)
        self.assertIn("Last run: END", self.text())

    def test_here_in_const(self):
        run = self.compile_run("ORG $9000;\nCONST HERE = $;\nMAIN() BEGIN PRINT(HERE, /); END;\n")
        self.assertFalse(run.compiled)
        self.assertEqual([n for n, _ in errors(run)], [2])     # rejected by the prescan

    def test_map_file_failure(self):
        (self.root / "SOURCE.SL").write_bytes(HELLO.encode())
        self.boot()
        self.press("L")
        self.wait_key()
        self.m.nx_fail_hook(0x9A, 1, 0)                      # the next F_OPEN fails
        self.hold("C")
        self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3)
        self.wait_key(STEPS)
        self.assertIn("Last run: END", self.text())
        self.assertFalse((self.root / "SOURCE.MAP").exists())


class R11Frames(CompilerMachine):
    SOURCE = """{head}VAR D;
MAIN() BEGIN DEEP({depth}); PRINT(D, /); END;
DEEP(N) BEGIN VAR P; IF N == 0 THEN RETURN; D = D + 1; DEEP(N - 1); END;
"""

    def test_overflow_returns(self):
        run = self.compile_run(self.SOURCE.format(head="", depth=20))
        self.assertEqual(run.text, "20\r")
        self.power_on()
        run = self.compile_run(self.SOURCE.format(head="", depth=200))
        self.assertIn("Last run: FRAME", run.screen)
        self.power_on()
        run = self.compile_run(self.SOURCE.format(head="CONST __IYSIZE = 1024;\n", depth=200))
        self.assertEqual(run.text, "200\r")



class TargetLine(CompilerMachine):
    """targets/targets.json: the target is the host's first row, or the one a
    "// target: name" line names among the lines the text starts with."""
    HELLO = 'MAIN() BEGIN PRINT("HI",/); END;\n'

    def test_zxn_is_the_default(self):
        self.keep_image = True          # the output pages before the run
        self.compile_run(self.HELLO)
        plain = self.image
        self.power_on()
        named = self.compile_run("// target: zxn\n" + self.HELLO)
        self.assertTrue(named.compiled)
        self.assertEqual(named.text, "HI\r")
        self.assertEqual(self.image, plain)

    def test_case_spaces_and_other_head_comments(self):
        run = self.compile_run("// a program\r\n\r\n//   TARGET:   ZXN  \r\n// more\r\n" + self.HELLO)
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertEqual(run.text, "HI\r")

    def test_spaces_after_the_slashes(self):
        # not the default target, so a line that was not read would compile
        run = self.compile_run("//   TARGET:   X1\n" + self.HELLO)
        self.assertFalse(run.compiled)
        self.assertIn("Line 1: // target: not for this IDE", run.screen)
        self.power_on()
        run = self.compile_run("//target:x1\n" + self.HELLO)
        self.assertFalse(run.compiled)
        self.assertIn("Line 1: // target: not for this IDE", run.screen)

    def test_another_hosts_target_is_an_error(self):
        run = self.compile_run("// x\n// target: x1\n" + self.HELLO)
        self.assertFalse(run.compiled)
        self.assertIn("Line 2: // target: not for this IDE", run.screen)

    def test_a_row_after_another_hosts_row(self):
        # x1native_hufs is found by stepping past the x1 row (not "no such")
        run = self.compile_run("// target: x1native_hufs\n" + self.HELLO)
        self.assertFalse(run.compiled)
        self.assertIn("Line 1: // target: not for this IDE", run.screen)

    def test_unknown_target(self):
        run = self.compile_run("// target: spectrum\n" + self.HELLO)
        self.assertFalse(run.compiled)
        self.assertIn("Line 1: // target: no such target", run.screen)

    def test_two_lines(self):
        run = self.compile_run("// target: zxn\n// target: zxn\n" + self.HELLO)
        self.assertFalse(run.compiled)
        self.assertIn("Line 2: Two // target: lines", run.screen)

    def test_only_the_head_of_the_text(self):
        # after the first line of code a // target: line is an ordinary comment
        run = self.compile_run(self.HELLO + "// target: x1\n")
        self.assertTrue(run.compiled)
        self.assertEqual(run.text, "HI\r")

    def test_if_sees_the_targets_values(self):
        # ENV_TYPE and OS_TYPE are names only in #IF (test_language)
        run = self.compile_run("// target: zxn\n#IF ENV_TYPE == 6 AND OS_TYPE == 5\n"
                               'MAIN() BEGIN PRINT("ZXN",/); END;\n#ELSE\n'
                               'MAIN() BEGIN PRINT("NO",/); END;\n#ENDIF\n')
        self.assertTrue(run.compiled)
        self.assertEqual(run.text, "ZXN\r")


class C8WordsAtNames(CompilerMachine):
    """SOROBAN.LIB's forms, as slangc: CONST x = a runtime name
    [+ n]; a word item name +/- n in a CONST list and CODE; MACHINE f with no
    address (its body later), at a CONST list, at label + n, at an alias of
    a runtime name; #ASM with such an alias."""

    SOURCE = """CONST RT = MULHLDE, R2 = RT + 3, K1 = 10;
ARRAY BYTE T[4];
CONST L = [%MULHLDE, %MULHLDE+3, %RT, %R2+1, %T+1, %K1-1];
CONST C = [$21, %T+1, $36, $2A, $C9], D = [$C9, $21, $2A, $00, $C9];
MACHINE SETT(0):C, FORTYTWO(0):D+1, MUL(2):RT, MULW(2);
MULW(2)[CODE($CD,%MULHLDE);]
ADDR()[CODE($21,%RT+2);]
MAIN()
BEGIN
  SETT();
  PRINT(L[1]-L[0], " ", L[2]-L[0], " ", L[3]-L[0], " ", L[5], /);
  PRINT(T[1], " ", FORTYTWO(), " ", MUL(6,7), " ", MULW(5,6), /);
  PRINT(ADDR()-L[0], /);
END;
"""

    def test_same_as_slangc(self):
        run = self.same_as_slangc(self.SOURCE)
        self.assertEqual(run.text, "3 0 4 9\r42 42 42 30\r2\r")

    def test_asm_with_an_alias_of_a_runtime_name(self):
        # (the IDE's #ASM reads a CONST; slangc's assembler does not have it)
        run = self.compile_run("""CONST RT = MULHLDE, L = [%MULHLDE];
#ASM
LAR: LD HL,RT+2
 RET
LAQ: LD HL,RT
 RET
LAV: LD HL,(LAW)
 RET
LAW: DW RT+5
LAF: LD HL,(LAG)
 RET
LAG: DW MF+2
#END
MACHINE AR(0):LAR, AQ(0):LAQ, AV(0):LAV, AF(0):LAF, MF(2):RT+1;
MAIN()
BEGIN
  PRINT(AR()-L[0], " ", AQ()-L[0], " ", AV()-L[0], " ", AF()-L[0], /);
END;
""")
        self.assertEqual(run.text, "2 0 5 3\r", run.screen)   # (MF+2)

    def test_main_with_a_code_body(self):
        # MAIN(0)[CODE(...)] as before (only a MAIN at a runtime
        # name is refused)
        run = self.compile_run("MAIN(0)[CODE($00);]\n")
        self.assertTrue(run.compiled, run.screen)

    def test_a_name_after_a_machine_declaration_without_a_semicolon(self):
        # the hidden alias keeps the next token's name (MAIN)
        run = self.compile_run("MACHINE F(2):MULHLDE\nMAIN() BEGIN PRINT(F(6,7),/); END;\n")
        self.assertEqual(run.text, "42\r", run.screen)

    def test_an_alias_alone_links_its_piece(self):
        # no other use of MULHLDE; the alias's address in the map
        run = self.compile_run("CONST R = MULHLDE;\nMAIN() BEGIN PRINT(1,/); END;\n")
        self.assertEqual(run.text, "1\r")
        self.assertIn("MULHLDE", run.map["P"])
        self.assertEqual(run.map["C"]["R"][0], run.map["P"]["MULHLDE"][0])

    def test_the_programs_name_first(self):
        # a CONST of the program's of a runtime name's spelling, even after
        run = self.compile_run("CONST X = MULHLDE + 1;\nCONST MULHLDE = 5;\n"
                               "MAIN() BEGIN PRINT(X,/); END;\n")
        self.assertEqual(run.text, "6\r")
        self.assertNotIn("MULHLDE", run.map["P"])

    def test_errors(self):
        for source, expected in (
                ("MAIN() BEGIN VAR V; CODE($21,%V); END;\n", (1, "Constant expression expected")),
                ("CONST L = [%MULHLDE*2];\nMAIN() BEGIN END;\n",
                 (1, "A #ASM label may only have a constant added")),
                ("CONST L = [$CD,%NO_SUCH_NAME];\nMAIN() BEGIN END;\n", (1, "Undefined name")),
                ("CONST R = MULHLDE;\nARRAY X[2]:R;\nMAIN() BEGIN X[0] = 1; END;\n",
                 (2, "Not supported yet")),
                ("MACHINE F(0);\nMAIN() BEGIN F(); END;\n", (2, "Function used but not defined")),
                ("CONST RT = MULHLDE;\n#ASM\n LD A,LOW RT\n#END\nMAIN() BEGIN END;\n", None),
                # a ^ name 32 long, 33 as A__B, in a CONST (the prescan:
                # not copied past the name's room, the CONST left undefined)
                ("CONST X = " + "Q" * 14 + "^" + "R" * 17 + ";\nMAIN() BEGIN END;\n",
                 (1, "CONST depends on itself or is undefined")),
                # not a function's name; the declaration's count and the body's
                ("CONST F = 1;\nMACHINE F;\nMAIN() BEGIN END;\n", (2, "Name already defined")),
                ("MACHINE F(1);\nF(2)[CODE($00);]\nMAIN() BEGIN F(1); END;\n",
                 (2, "Wrong number of arguments")),
                # () is 0; a definition at an address too
                ("MACHINE F(1);\nF()[CODE($00);]\nMAIN() BEGIN F(1); END;\n",
                 (2, "Wrong number of arguments")),
                ("MACHINE F(1);\nF:$C108(2);\nMAIN() BEGIN F(1); END;\n",
                 (2, "Wrong number of arguments")),
                ("MACHINE F(1);\nF:$C108;\nMAIN() BEGIN F(1); END;\n",       # (no () is 0)
                 (2, "Wrong number of arguments")),
                # MAIN is not at a runtime name (no start-up code)
                ("MACHINE MAIN(0):MULHLDE;\n", (1, "MAIN() is not defined")),
                # with #MODULE, MACHINE f is not at a CONST list (its page)
                ("WORK $A000;\nMACHINE F(0):HANDLER;\nMAIN() BEGIN END;\n#MODULE $C000 PAGE 40\n"
                 "CONST HANDLER = [$C9];\n#END\n", (2, "Not supported yet")),
                ("WORK $A000;\nMACHINE F(0):HANDLER+1;\nMAIN() BEGIN END;\n#MODULE $C000 PAGE 40\n"
                 "CONST HANDLER = [$C9, $C9];\n#END\n", (2, "Not supported yet")),   #
                # a FLOAT CONST added to a name
                ("CONST PI = 3.5;\nCONST L = [%MULHLDE+PI];\nMAIN() BEGIN END;\n",
                 (2, "A #ASM label may only have a constant added")),
                # #MODULE: an alias of a runtime name; MACHINE f: label + n in a module
                ("WORK $A000;\nCONST RT = MULHLDE;\nMAIN() BEGIN END;\n#MODULE $C000 PAGE 40\n"
                 "F() BEGIN RETURN 1; END;\n#END\n", (2, "Not supported yet")),
                ("WORK $A000;\nMAIN() BEGIN END;\n#MODULE $C000 PAGE 40\n#ASM\nLB: RET\n#END\n"
                 "MACHINE F(0):LB+1;\n#END\n", (7, "Not supported yet"))):
            with self.subTest(source=source):
                self.power_on()
                run = self.compile_run(source)
                self.assertFalse(run.compiled)
                if expected:
                    self.assertIn(expected, errors(run))


if __name__ == "__main__":
    unittest.main()
