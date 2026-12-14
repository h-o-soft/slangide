"""#MODULE $addr PAGE n (docs/memory-map.md, docs/pages.md).

A module's code is compiled at its window's addresses into its 8K page;
ZXN_MODULE(n) maps module n's page into its window. The chains of forward
references are kept apart per module and filled at the link with the
module's page mapped (src/common/compiler/MODULE.ASM).
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness import build, setup
from test_nex import NexBase
from test_editor import STEPS
from harness import SLANG_HOME, SLANGC, dotnet_tool
from test_compiler import CompilerMachine, errors, parse_map

SLANGBUILD = dotnet_tool("SLANGCompiler.Build", "slangbuild")


def setUpModule():
    setup()


# Two modules in one window (C000H), the main program's WORK and stack moved
# out of it; TENX's CNT stays across the swaps.
BASIC = """CONST __STACKTOP = $C000;
WORK $A000;
VAR R;
MAIN()
BEGIN
  ZXN_MODULE(0); R = TENX(3); PRINT("T", R, /);
  ZXN_MODULE(1); R = HUNDX(3); PRINT("H", R, /);
  ZXN_MODULE(0); R = TENX(5); PRINT("T", R, " ", TENCALLS(), /);
END;
#MODULE $C000 PAGE 40
VAR CNT;
TENX(X) BEGIN CNT++; RETURN X * 10 + 1; END;
TENCALLS() BEGIN RETURN CNT; END;
#END
#MODULE $C000 PAGE 41 RESIDENT
HUNDX(X) BEGIN RETURN X * 100 + 2; END;
#END
"""

# slang's examples/zxn/MODULE.SL without its endless loop and screen: 0000H-
# 3FFFH as RAM, two modules at C000H and one at 0010H (the __LOWRAM page),
# one at 2000H (another page).
LOWRAM = """CONST __NOROM = 1;
CONST __LOWRAM = 30;
CONST __STACKTOP = $C000;
WORK $A000;
VAR R;
MAIN()
BEGIN
  ZXN_MODULE(0); R = TENX(3); PRINT("TENX(3)=", R, /);
  ZXN_MODULE(1); R = HUNDX(3); PRINT("HUNDX(3)=", R, /);
  ZXN_MODULE(0); R = TENX(5); PRINT("TENX(5)=", R, " CALLS=", TENCALLS(), /);
  ZXN_MODULE(2); R = LOWX(7); PRINT("LOWX(7)=", R, /);
  ZXN_MODULE(3); R = MIDX(7); PRINT("MIDX(7)=", R, /);
END;
#MODULE $C000 PAGE 40
VAR CNT;
TENX(X) BEGIN CNT++; RETURN X * 10 + 1; END;
TENCALLS() BEGIN RETURN CNT; END;
#END
#MODULE $C000 PAGE 41
HUNDX(X) BEGIN RETURN X * 100 + 2; END;
#END
#MODULE $0010 PAGE 30
LOWX(X) BEGIN RETURN X * 1000 + 3; END;
#END
#MODULE $2000 PAGE 33
MIDX(X) BEGIN RETURN X * 2000 + 4; END;
#END
"""

# Windows at A000H and 8000H (ORG moved up), PAGE as a CONST expression.
WINDOWS = """ORG $C000;
WORK $D800;
CONST P = 44;
VAR R;
MAIN()
BEGIN
  ZXN_MODULE(1); ZXN_MODULE(0);
  R = AX(2); PRINT(R, /);
  R = BX(2); PRINT(R, /);
END;
#MODULE $A000 PAGE P
AX(X) BEGIN RETURN BX(X) + 1; END;
#END
#MODULE $8000 PAGE P + 1
BX(X) BEGIN RETURN X * 3; END;
#END
"""

# A module using names the main program decides: ^HL (the work area), a
# variable at a main #ASM label (slangbuild links these from slang ea11082).
BORROWED = """CONST __STACKTOP = $C000;
WORK $A000;
VAR AV:ASMV;
MAIN()
BEGIN
  ZXN_MODULE(0);
  PRINT(F(2), " ", G(2), /);
END;
#MODULE $C000 PAGE 40
F(X) BEGIN ^HL = X; RETURN ^HL + 1; END;
G(X) BEGIN RETURN X + AV; END;
#END
#ASM
ASMV: DW 1000
#END
"""

# The chains: modules in one window referring to what comes later (a main
# function, the runtime, ^HL, #ASM labels, a variable at a #ASM label), the
# main program calling them before they are defined, a call to a module in
# another window.
CHAINS = """ORG $8000;
WORK $9800;
CONST __STACKTOP = $A000;
VAR R;
VAR AV:ASMV;
MAIN()
BEGIN
  ZXN_MODULE(0); ZXN_MODULE(2);
  PRINT(FA(2), /);
  ZXN_MODULE(1);
  PRINT(FB(3), /);
END;
#MODULE $C000 PAGE 40
FA(X) BEGIN PRINT("A"); R = LATER(X) * 3; ^HL = R; RETURN FC(^HL); END;
#END
#MODULE $C000 PAGE 41
FB(X)
BEGIN
  PRINT("B");
#ASM
 LD HL,ASMTAB+1
 LD A,(HL)
 LD L,A
 LD H,0
 LD (_V_R),HL
 CALL ASMLATER
#END
  RETURN LATER(X) * 5 + R + AV;
END;
#END
#MODULE $A000 PAGE 42
FC(X) BEGIN RETURN X + 1; END;
#END
LATER(X) BEGIN RETURN X * 7; END;
#ASM
ASMLATER:
 LD HL,(_V_R)
 INC HL
 LD (_V_R),HL
 RET
ASMTAB: DB 0,9
ASMV: DW 1000
#END
"""


class ModuleRun(CompilerMachine):
    def phys(self, page, offset, n):
        return bytes(self.m.nx_phys(page, offset + i) for i in range(n))

    def test_swap(self):
        run = self.compile_run(BASIC)
        self.assertEqual(run.text, "T31\rH302\rT51 2\r")
        # M lines: address, end, page, line; the functions at the window's addresses
        self.assertEqual(run.map["M"]["00"][2:], [40, 10])
        self.assertEqual(run.map["M"]["01"][2:], [41, 15])
        self.assertEqual(run.map["F"]["TENX"][0], 0xC002)       # after CNT
        self.assertEqual(run.map["F"]["HUNDX"][0], 0xC000)
        self.assertEqual(self.phys(40, 0, 2), b"\x02\x00")      # CNT, in page 40
        start, end = run.map["M"]["01"][:2]
        self.assertEqual(self.phys(41, end - 0xC000, 0x2000 - (end - 0xC000)),
                         bytes(0x2000 - (end - 0xC000)))         # the rest of the page: 0
        # __MODTBL: 56H (MMU6), the page, per module
        tbl = parse_map((self.root / "SOURCE.MAP").read_bytes().decode("latin-1"))["P"]
        self.assertIn("ZXN_MODULE", tbl)

    def test_private_names(self):
        run = self.compile_run("""VAR CNT;
MAIN() BEGIN CNT = 7; ZXN_MODULE(0); BUMP(); BUMP(); PRINT(CNT, " ", GETC(), " ", OTHER(), /); END;
#MODULE $A000 PAGE 42
VAR CNT;
ARRAY BYTE B[3];
BUMP() BEGIN CNT++; B[3] = 9; END;
GETC() BEGIN RETURN CNT; END;
#END
OTHER() BEGIN RETURN CNT; END;
""")
        self.assertEqual(run.text, "7 2 7\r")
        self.assertEqual(self.phys(42, 0, 6), b"\x02\x00\x00\x00\x00\x09")
        self.assertEqual(run.map["F"]["BUMP"][0], 0xA006)

    def test_print_and_static_arrays_in_a_module(self):
        # the runtime is the main program's; a function's static array is in
        # the main program's WORK (the module's private work is complete)
        run = self.compile_run("""MAIN() BEGIN ZXN_MODULE(0); SAY(3); SAY(4); END;
#MODULE $A000 PAGE 50
SAY(N) ARRAY T[1]; BEGIN T[0] = T[0] + N; PRINT("N=", N, " T=", T[0], /); END;
#END
""")
        self.assertEqual(run.text, "N=3 T=3\rN=4 T=7\r")
        self.assertGreaterEqual(run.map["areas"]["WORK"][0], 0xD000)

    def test_an_array_at_a_runtime_name(self):
        # a[i][j] at a runtime name keeps its row
        # stride in a module (its uses are on the runtime name's chain)
        run = self.compile_run("""CONST __STACKTOP = $C000;
WORK $A000;
ARRAY WORD A[9][3]:PRT, BYTE B[3]:FPOW;
MAIN()
BEGIN
  ZXN_MODULE(0);
  PRINT(&A[1][0] - &A[0][0], " ", &A[2][1] - &A[0][0], " ", ROWS(), " ", BM(), /);
END;
#MODULE $C000 PAGE 40
ROWS() BEGIN RETURN &A[2][1] - &A[1][0]; END;
BM() BEGIN RETURN &B; END;
#END
""")
        # their V rows at the linked addresses; B is at FPOW,
        # which only the module uses:
        # FPOW's piece is linked for it, the module returns that address
        self.assertEqual(run.map["V"]["A"][0], run.map["R"]["PRT"][0])
        self.assertNotIn("FPOW", run.map["R"])                  # (no use in the main program)
        b = run.map["V"]["B"][0]
        self.assertEqual(run.text, f"8 18 10 {b}\r", "\n".join(run.screen.splitlines()[:8]))
        self.assertNotEqual(b, run.map["V"]["A"][0])

    def test_chains(self):
        run = self.compile_run(CHAINS)
        self.assertEqual(run.text, "A43\rB1115\r", "\n".join(run.screen.splitlines()[:14]))

    def test_const_lists_across_modules(self):
        # a CONST [list] the main program uses before a module that
        # defines it (#END fills the main chain), and one a module uses
        # before the main program defines it (the link fills the module's)
        run = self.compile_run("""CONST __STACKTOP = $C000;
WORK $A000;
MAIN()
BEGIN
  ZXN_MODULE(0);
  PRINT(MEM[EARLY + 1], " ", FM(), " ", MEM[LATE + 2], " ", T2(), /);
END;
#MODULE $C000 PAGE 40
FM() BEGIN RETURN MEM[LATE] + MEM[EARLY]; END;
CONST EARLY = [5, 6];
#END
CONST LATE = [7, 8, 9];
T2() BEGIN RETURN MEM[EARLY] + MEM[LATE + 1]; END;
""")
        self.assertEqual(run.text, "6 12 9 13\r", "\n".join(run.screen.splitlines()[:14]))

    def test_windows(self):
        self.assertEqual(self.compile_run(WINDOWS).text, "7\r6\r")

    def test_lowram(self):
        run = self.compile_run(LOWRAM)
        self.assertEqual(run.text, "TENX(3)=31\rHUNDX(3)=302\rTENX(5)=51 CALLS=2\rLOWX(7)=7003\rMIDX(7)=14004\r")

    def test_window_edges(self):
        # the code ends at E000H exactly; one byte more is an error, written nowhere
        def source(size):
            return ("CONST __STACKTOP = $C000;\nWORK $A000;\nMAIN() BEGIN ZXN_MODULE(0); F(); END;\n"
                    f"#MODULE $C000 PAGE 40\nARRAY BYTE A[{size - 1}];\nF() BEGIN A[0] = 1; END;\n#END\n")
        run = self.compile_run(source(16))
        code = run.map["M"]["00"][1] - run.map["F"]["F"][0]
        self.power_on()
        run = self.compile_run(source(0x2000 - code))
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:14]))
        self.assertEqual(run.map["M"]["00"][1], 0xE000)
        self.power_on()
        run = self.compile_run(source(0x2001 - code))
        self.assertEqual(errors(run), [(6, "Code does not fit")])       # as it goes past
        u7 = self.pages()[self.lay["PG_U7"]]                    # the byte past E000H: nowhere
        self.assertEqual(self.phys(u7, 0, 0x2000), bytes(0x2000))
        self.power_on()
        run = self.compile_run(source(0x2001))
        self.assertEqual(errors(run), [(5, "#MODULE does not fit its 8K window")])
        # past FFFFH and round to the window again: still an error
        self.power_on()
        run = self.compile_run("MAIN() BEGIN ZXN_MODULE(0); F(); END;\n#MODULE $A000 PAGE 40\n"
                               "F()\nBEGIN\n#ASM\n DS $FFFF,0\n#END\nEND;\n#END\n")
        self.assertFalse(run.compiled)
        self.assertIn((6, "Code does not fit"), errors(run))

    def test_if_and_modules(self):
        for a in (1, 0):
            self.power_on()
            run = self.compile_run(f"""CONST A = {a};
MAIN() BEGIN ZXN_MODULE(0); PRINT(F(), G(), /); END;
#IF A
#MODULE $A000 PAGE 40
#IF A
F() BEGIN RETURN 1; END;
#ELSE
F() BEGIN RETURN 2; END;
#END
#IF 0
#END
#END
G() BEGIN RETURN 3; END;
#ELSE
#MODULE $A000 PAGE 40
F() BEGIN RETURN 4; END;
#END
G() BEGIN RETURN 5; END;
#ENDIF
""")
            self.assertEqual(run.text, "13\r" if a else "45\r", a)

    def test_if_read_ahead(self):
        # a directive between a name and its '=': the lexer's
        # look ahead reads it once more; the #IF depth is as before
        run = self.compile_run("""VAR X;
MAIN() BEGIN ZXN_MODULE(0); PRINT(F(), /); END;
#MODULE $A000 PAGE 40
F()
BEGIN
  X
#IF 1
  = 4;
#END
  RETURN X;
END;
#END
""")
        self.assertEqual(run.text, "4\r", "\n".join(run.screen.splitlines()[:8]))

    def test_binary_include_in_a_module(self):
        # #ASM INCLUDE "file",B in a module: into its page,
        # at 2000H too (__LOWRAM)
        (self.root / "SIX.BIN").write_bytes(b"\x21\x06\x00\xC9")      # LD HL,6 / RET
        for head, org, page in (("", "$A000", 40), ("CONST __NOROM = 1;\nCONST __LOWRAM = 44;\n", "$2000", 42)):
            self.power_on()
            run = self.compile_run(head + f"MAIN() BEGIN ZXN_MODULE(0); PRINT(SIXF(), /); END;\n#MODULE {org} PAGE {page}\n"
                                   "SIXF()\nBEGIN\n#ASM\n INCLUDE \"SIX.BIN\",B\n#END\nEND;\n#END\n")
            self.assertEqual(run.text, "6\r", "\n".join(run.screen.splitlines()[:8]))
            self.assertIn(b"\x21\x06\x00\xC9", self.phys(page, 0, 0x40))
        self.power_on()
        (self.root / "BIG.BIN").write_bytes(bytes(0x2001))
        run = self.compile_run("MAIN() BEGIN END;\n#MODULE $A000 PAGE 40\nF()\nBEGIN\n#ASM\n INCLUDE \"BIG.BIN\",B\n#END\nEND;\n#END\n")
        self.assertFalse(run.compiled)

    def test_include(self):
        (self.root / "M.SL").write_bytes(b"#MODULE $A000 PAGE 40\r\nF() BEGIN RETURN 8; END;\r\n#END\r\n"
                                         b"#MODULE $A000 PAGE 40\r\n#END\r\n")
        run = self.compile_run('MAIN() BEGIN ZXN_MODULE(0); PRINT(F(), /); END;\n#INCLUDE "M.SL"\n')
        self.assertIn("M.SL Line 4: #MODULE PAGE is already used by another #MODULE", run.screen)
        self.power_on()
        (self.root / "M.SL").write_bytes(b"#MODULE $A000 PAGE 40\r\nF() BEGIN RETURN 8; END;\r\n#END\r\n")
        run = self.compile_run('MAIN() BEGIN ZXN_MODULE(0); PRINT(F(), /); END;\n#INCLUDE "M.SL"\n')
        self.assertEqual(run.text, "8\r")
        self.assertEqual(run.map["M"]["00"][3], 2)               # the #INCLUDE line

    def test_no_modules_no_table(self):
        run = self.compile_run('MAIN() BEGIN PRINT("HI", /); END;\n')
        self.assertNotIn("M", run.map)
        self.assertEqual(run.text, "HI\r")


ERRORS = [
    # (source after MAIN, [(line, message)])
    ("#MODULE $A000\nF() BEGIN END;\n#END\n", [(2, "#MODULE needs PAGE n in the IDE (#MODULE $addr PAGE n)")]),
    ("#MODULE $A000 PAGE 40 SELFCONTAIN\n#END\n", [(2, "Write #MODULE $addr PAGE n [RESIDENT] on one line")]),
    ("#MODULE $A000 PAGE 29\n#END\n", [(2, "#MODULE PAGE must be 30 to 55 (185 with __RAM2MB)")]),
    ("#MODULE $A000 PAGE 56\n#END\n", [(2, "#MODULE PAGE must be 30 to 55 (185 with __RAM2MB)")]),
    ("#MODULE $A000 PAGE $128\n#END\n", [(2, "#MODULE PAGE must be 30 to 55 (185 with __RAM2MB)")]),
    ("#MODULE $A000 PAGE 40\n#END\n#MODULE $8000 PAGE 40\n#END\n", [(4, "#MODULE PAGE is already used by another #MODULE")]),
    ("#MODULE $4000 PAGE 40\n#END\n", [(2, "#MODULE window must be 0000H-3FFFH or 8000H-DFFFH")]),
    ("#MODULE $6000 PAGE 40\n#END\n", [(2, "#MODULE window must be 0000H-3FFFH or 8000H-DFFFH")]),
    ("#MODULE $E000 PAGE 40\n#END\n", [(2, "#MODULE window must be 0000H-3FFFH or 8000H-DFFFH")]),
    ("#MODULE $0008 PAGE 40\n#END\n", [(2, "#MODULE at 0000H-1FFFH starts at 0010H or later")]),
    ("#MODULE $0010 PAGE 40\nF() BEGIN END;\n#END\n", [(2, "#MODULE at 0000H-3FFFH needs CONST __LOWRAM")]),
    ("#MODULE $A000 PAGE 40\n#MODULE $8000 PAGE 41\n#END\n#END\n",
     [(3, "#MODULE inside a #MODULE"), (5, "#END without #MODULE")]),
    ("#END\n", [(2, "#END without #MODULE")]),
    ("#MODULE $A000 PAGE 40\nF() BEGIN END;\n", [(2, "#MODULE without #END")]),
    ("#MODULE $A000 PAGE 40\nF() BEGIN END;\nVAR X;\n#END\n",
     [(4, "A #MODULE's VAR and ARRAY come before its functions, without = or :")]),
    ("#MODULE $A000 PAGE 40\nVAR X = 3;\n#END\n",
     [(3, "A #MODULE's VAR and ARRAY come before its functions, without = or :")]),
    ("#MODULE $A000 PAGE 40\nVAR X:$9000;\n#END\n",
     [(3, "A #MODULE's VAR and ARRAY come before its functions, without = or :")]),
    ("#MODULE $A000 PAGE 40\n#ASM\n NOP\n#END\n#END\n", [(3, "No #ASM block at the top level of a #MODULE")]),
    ("#MODULE $C000 PAGE 40\nF() BEGIN END;\n#END\n",
     [(2, "#MODULE window overlaps the main code, WORK or stack (move them)")]),
    ("#MODULE $8000 PAGE 40\nF() BEGIN END;\n#END\n",
     [(2, "#MODULE window overlaps the main code, WORK or stack (move them)")]),
]


class ModuleErrors(CompilerMachine):
    def check(self, source, expected, head=""):
        self.power_on()
        run = self.compile_run(head + "MAIN() BEGIN END;\n" + source)
        self.assertFalse(run.compiled, source)
        self.assertEqual(errors(run), [(n + head.count("\n"), m) for n, m in expected], source)

    def test_errors(self):
        for source, expected in ERRORS:
            self.check(source, expected)

    def test_main_and_runtime_calls_not_in_a_module(self):
        # the start calls MAIN, the runtime VSYNC_PROC, with
        # the main program's pages
        for text, line in (("#MODULE $A000 PAGE 40\nMAIN() BEGIN END;\n#END\n", 2),
                           ("MAIN() BEGIN ZXN_SETIM2($8000, 0, 0); END;\n#MODULE $A000 PAGE 40\n"
                            "VSYNC_PROC() BEGIN END;\n#END\n", 3)):
            self.power_on()
            run = self.compile_run(text)
            self.assertFalse(run.compiled, text)
            self.assertEqual(errors(run), [(line, "MAIN() or a function the runtime calls is in a #MODULE")], text)

    def test_runtime_names_at_labels_only_without_modules(self):
        # the runtime's VSYNC_PROC (ZXN_SETIM2) may be a #ASM label or EQU of
        # the program, as in slangc; with a #MODULE in the text, a function
        # only, as before: an EQU after a module may name a label in it
        # (VSYNC_PROC EQU ENTRY), which the module checks do not follow
        module = "#MODULE $A000 PAGE 40\nW()\nBEGIN\n#ASM\nENTRY: RET\n#END\nEND;\n#END\n"
        main = "MAIN() BEGIN ZXN_SETIM2($8000, 0, 0); END;\n"
        for text, compiled in ((main + "#ASM\nVSYNC_PROC: RET\n#END\n", True),
                               (main + "#ASM\nV: RET\nVSYNC_PROC EQU V\n#END\n", True),
                               (main + module + "#ASM\nVSYNC_PROC EQU ENTRY\n#END\n", False),
                               (main + module + "#ASM\nVSYNC_PROC: RET\n#END\n", False)):
            with self.subTest(text):
                self.power_on()
                run = self.compile_run(text)
                self.assertEqual(run.compiled, compiled, run.screen)
                if not compiled:
                    self.assertIn("The runtime needs a function that is not defined",
                                  [message for _, message in errors(run)])

    def test_machine_at_a_module_label(self):
        # MACHINE f:label with the label in a module's #ASM:
        # f is that module's (for VSYNC_PROC and the same-window check; a
        # MACHINE MAIN is "MAIN() is not defined" anyway)
        wrap = "#MODULE $A000 PAGE 40\nWRAPPER()\nBEGIN\n#ASM\nENTRY: RET\n#END\nEND;\n#END\n"
        for text, error in (
                ("MAIN() BEGIN ZXN_SETIM2($8000, 0, 0); END;\nMACHINE VSYNC_PROC(0):ENTRY;\n" + wrap,
                 (2, "MAIN() or a function the runtime calls is in a #MODULE")),
                ("MAIN() BEGIN END;\nMACHINE MF(0):ENTRY;\n" + wrap
                 + "#MODULE $A000 PAGE 41\nB() BEGIN MF(); END;\n#END\n",
                 (11, "#MODULE reaches a function of another #MODULE in the same window"))):
            self.power_on()
            run = self.compile_run(text)
            self.assertFalse(run.compiled, text)
            self.assertEqual(errors(run), [error], text)
        self.power_on()
        run = self.compile_run("MAIN() BEGIN ZXN_MODULE(0); PRINT(MF(), /); END;\nMACHINE MF(0):ENTRY;\n"
                               "#MODULE $A000 PAGE 40\nWRAPPER()\nBEGIN\n#ASM\nENTRY: LD HL,6\n RET\n#END\nEND;\n#END\n")
        self.assertEqual(run.text, "6\r")

    def test_lowram_pages(self):
        head = "CONST __NOROM = 1;\nCONST __LOWRAM = 40;\n"
        for source, message in (
                ("#MODULE $0010 PAGE 42\nF() BEGIN END;\n#END\n", "#MODULE at 0000H-1FFFH must use the __LOWRAM page"),
                ("#MODULE $2000 PAGE 40\nF() BEGIN END;\n#END\n",
                 "#MODULE at 2000H-3FFFH: the __LOWRAM page is for 0000H-1FFFH"),
                ("#MODULE $A000 PAGE 41\nF() BEGIN END;\n#END\n",
                 "#MODULE: the __LOWRAM pages n and n+1 are for 0000H-3FFFH")):
            self.check(source, [(2, message)], head)

    def test_work_and_org_in_a_module(self):
        for word in ("WORK $9000;", "ORG $9000;"):
            self.power_on()
            run = self.compile_run(f"MAIN() BEGIN END;\n#MODULE $A000 PAGE 40\n{word}\n#END\n")
            self.assertFalse(run.compiled)
            self.assertEqual(errors(run)[0], (4, "ORG or WORK after code"))     # (after its ';')

    def test_too_many_modules(self):
        self.m.nx_ram_2mb()
        text = "CONST __RAM2MB = 1;\n" + "".join(f"#MODULE $A000 PAGE {60 + i}\n#END\n" for i in range(33))
        run = self.compile_run("MAIN() BEGIN END;\n" + text)
        self.assertEqual(errors(run), [(1 + 2 * 33, "Too many #MODULEs (32)")])

    def test_too_many_references(self):
        names = [f"Q{i}" for i in range(34)]
        calls = "".join(f"{n}();" for n in names)
        text = "MAIN() BEGIN END;\n" + "".join(f"#MODULE $A000 PAGE {30 + i}\nF{i}() BEGIN {calls} END;\n#END\n"
                                                for i in range(26))
        text += "".join(f"{n}() BEGIN END;\n" for n in names)
        run = self.compile_run(text)
        self.assertEqual(errors(run)[0][1], "Too many references from #MODULEs (870)")

    def test_too_many_calls(self):
        # PG_CALLS (3,968 words) full: the checks cannot be made
        text = ("CONST __NOROM = 1;\nCONST __LOWRAM = 40;\n"     # (12K of calls: the window out of the way)
                "MAIN() BEGIN END;\n#MODULE $2000 PAGE 42\nF() BEGIN END;\n#END\n"
                "G() BEGIN END;\nH() BEGIN END;\nK()\nBEGIN\n" + "G();H();\n" * 2000 + "END;\n")
        run = self.compile_run(text)
        self.assertEqual(errors(run), [(4, "Too many calls to check the #MODULEs")])

    def test_same_window_calls(self):
        base = ("CONST __STACKTOP = $A000;\nWORK $9800;\nMAIN() BEGIN END;\n"
                "#MODULE $C000 PAGE 40\nA() BEGIN {a} END;\n#END\n"
                "#MODULE $C000 PAGE 41\nB() BEGIN END;\n#END\n"
                "#MODULE $A000 PAGE 42\nC() BEGIN B(); END;\n#END\n"
                "MF() BEGIN B(); END;\n")
        for a in ("B();", "MF();", "#ASM\n CALL Z,MF\n#END\n", "C();"):
            self.power_on()
            run = self.compile_run(base.replace("{a}", a))
            self.assertEqual(errors(run), [(4, "#MODULE reaches a function of another #MODULE in the same window")], a)
        self.power_on()
        run = self.compile_run(base.replace("{a}", "").replace("B(); END;\n#END\nMF()", "END;\n#END\nMF()"))
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:14]))

    def test_same_window_label_calls(self):
        # CALL / CALL cc to a #ASM label (or its alias) of a
        # module in the same window
        base = ("MAIN() BEGIN END;\nCONST AL = ENTRY + 0;\n"
                "#MODULE $A000 PAGE 40\nA()\nBEGIN\n#ASM\n {call}\n#END\nEND;\n#END\n"
                "#MODULE $A000 PAGE 41\nB()\nBEGIN\n#ASM\nENTRY: RET\n#END\nEND;\n#END\n")
        for call in ("CALL ENTRY", "CALL NZ,ENTRY", "CALL AL", "JP ENTRY", "JP Z,ENTRY"):
            self.power_on()
            run = self.compile_run(base.replace("{call}", call))
            self.assertEqual(errors(run), [(3, "#MODULE reaches a function of another #MODULE in the same window")], call)
        # NAME EQU f after both modules
        self.power_on()
        run = self.compile_run("MAIN() BEGIN END;\n#MODULE $A000 PAGE 40\nFA()\nBEGIN\n#ASM\n CALL EQB\n#END\nEND;\n#END\n"
                               "#MODULE $A000 PAGE 41\nFB() BEGIN END;\n#END\n#ASM\nEQB EQU FB\n#END\n")
        self.assertEqual(errors(run), [(2, "#MODULE reaches a function of another #MODULE in the same window")])

    def test_calls_through_asm_helpers(self):
        # a module CALLs a #ASM label of the main program (a
        # top-level block, a label in a function, a MACHINE f:label) whose
        # code calls the other module in the window, or ZXN_MODULE
        tail = ("#MODULE $A000 PAGE 40\nFA()\nBEGIN\n#ASM\n {call}\n#END\nEND;\n#END\n"
                "#MODULE $A000 PAGE 41\nFB() BEGIN END;\n#END\n")
        same = "#MODULE reaches a function of another #MODULE in the same window"
        for head, call, error in (
                ("#ASM\nHELPER: CALL FB\n RET\n#END\n", "CALL HELPER", same),
                ("#ASM\nHELPER: JP FB\n#END\n", "CALL HELPER", same),
                ("#ASM\nFIRST: NOP\nHELPER: CALL FB\n RET\n#END\n", "CALL HELPER", same),
                ("MF()\nBEGIN\n#ASM\n JR MID\nMID: CALL FB\n#END\nEND;\n", "CALL MID", same),
                ("MACHINE MX(0):HELPER;\n#ASM\nHELPER: CALL FB\n RET\n#END\n", "CALL MX", same),
                ("#ASM\nHELPER: LD HL,0\n CALL ZXN_MODULE\n RET\n#END\n", "CALL HELPER",
                 "ZXN_MODULE is reached from a #MODULE: call it from the main program only")):
            self.power_on()
            text = "MAIN() BEGIN END;\n" + head + tail.replace("{call}", call)
            run = self.compile_run(text)
            line = text.count("\n", 0, text.index("#MODULE")) + 1
            self.assertEqual(errors(run), [(line, error)], text)

    def test_zxn_module_from_a_module(self):
        base = ("CONST __STACKTOP = $A000;\nWORK $9800; VAR SW:ZXN_MODULE;\nMAIN() BEGIN ZXN_MODULE(0); END;\n"
                "#MODULE $C000 PAGE 40\nA() BEGIN {a} END;\n#END\n"
                "MF() BEGIN ZXN_MODULE(0); END;\n")
        for a in ("ZXN_MODULE(0);", "MF();", "#ASM\n CALL ZXN_MODULE\n#END\n",
                  "#ASM\n CALL _V_SW\n#END\n"):              # (a VAR at it)
            self.power_on()
            run = self.compile_run(base.replace("{a}", a))
            self.assertEqual(errors(run),
                             [(4, "ZXN_MODULE is reached from a #MODULE: call it from the main program only")], a)


class ModuleNex(NexBase):
    def phys(self, page, offset=0, n=1):
        return bytes(self.m.nx_phys(page, offset + i) for i in range(n))

    def fill(self, page, value):
        for i in range(8192):
            self.m.nx_phys_poke(page, i, value)

    def bank(self, data, bank):
        order = [b for b in (5, 2, 0, 1, 3, 4, 6, 7) + tuple(range(8, 112)) if data[18 + b]]
        return data[512 + order.index(bank) * 16384:512 + (order.index(bank) + 1) * 16384]

    def prt_text(self, sym_prt, local_prts=()):
        self.m.nx_watch(sym_prt)
        for address, page in local_prts:                          # a module's own PRT
            self.m.nx_watch_also(address, page)
        self.assertEqual(self.m.nx_run(STEPS, 1), 1, "no HALT at the end")
        return bytes(self.m.nx_watched(i) for i in range(self.m.nx_watch_len())).decode("latin-1")

    def slang_nex(self, source):
        """slangbuild --emit nex (slang main) -> (NEX, PRT's address, the
        (address, page) of each module's own PRT)."""
        if not SLANGBUILD.is_file():
            self.skipTest("slangbuild not found")
        work = Path(tempfile.mkdtemp(dir=self.temp.name))         # a new one each time
        (work / "M.SL").write_text(source)
        env = dict(os.environ, DOTNET_ROOT=os.environ.get("DOTNET_ROOT", str(Path.home() / ".dotnet")),
                   SLANG_HOME=str(SLANG_HOME))
        result = subprocess.run([str(SLANGBUILD), "M.SL", "-E", "zxn", "-o", "M", "--emit", "nex", "--keep-asm",
                                 "--slangc", str(SLANGC), "--asm", build.find_assembler(None)],
                                cwd=work, env=env, capture_output=True, text=True)
        if result.returncode:
            self.fail("slangbuild: " + result.stdout + result.stderr)
        def symbols(path):                                         # NAME equ $HHHH
            sym = {}
            for line in path.read_text().splitlines():
                fields = line.split()
                if len(fields) == 3 and fields[1].lower() == "equ" and fields[2].startswith("$"):
                    sym[fields[0].upper()] = int(fields[2][1:], 16)
            return sym
        local = []
        modules = work / "M.modules"                               # index $ORG page
        for line in modules.read_text().splitlines() if modules.exists() else ():
            index, _, page = line.split()
            prt = symbols(work / f"M._m{index}.sym").get("PRT")
            if prt is not None:
                local.append((prt, int(page)))
        return (work / "M.nex").read_bytes(), symbols(work / "M.sym")["PRT"], local

    def ide_nex_text(self, source):
        (self.root / "HELLO.NEX").unlink(missing_ok=True)
        self.assertIn("Wrote", self.write(source.encode("latin-1").replace(b"\n", b"\r\n")))
        sym = parse_map((self.root / "SOURCE.MAP").read_bytes().decode("latin-1"))["P"]["PRT"][0]
        data = self.nex()
        self.power_on()
        self.boot_nex(data, run=False)
        self.m.nx_watch(sym)
        self.m.nx_run(STEPS, 2)                                   # to the soft reset
        return data, bytes(self.m.nx_watched(i) for i in range(self.m.nx_watch_len())).decode("latin-1")

    def test_same_as_slangbuild(self):
        # the IDE's run, the IDE's NEX and slang's NEX print the same
        for source in (BASIC, LOWRAM, WINDOWS, CHAINS, BORROWED):
            self.power_on()
            data, prt, local = self.slang_nex(source)
            self.boot_nex(data, run=False)
            theirs = self.prt_text(prt, local)
            self.power_on()
            self.start(source.encode("latin-1").replace(b"\n", b"\r\n"))
            self.run_text()
            self.assertIn("Run ended: END", self.screen()[23], source)
            self.power_on()
            _, ours = self.ide_nex_text(source)
            self.assertEqual(ours, theirs, source)

    def test_nex_banks(self):
        # the module's bank; its other half (no module, no data) is 0 in
        # the NEX and left as it is in memory
        source = """CONST __STACKTOP = $C000;
WORK $A000;
MAIN() BEGIN ZXN_MODULE(0); PRINT(F(), /); END;
#MODULE $C000 PAGE 40
F() BEGIN RETURN 5; END;
#END
"""
        self.fill(41, 0x55)
        self.assertIn("Wrote", self.write(source.encode().replace(b"\n", b"\r\n")))
        self.assertEqual(self.phys(41, 0, 4), b"\x55" * 4)
        data = self.nex()
        self.assertEqual(data[9], 3)                              # banks 2, 0, 20
        self.assertEqual(self.bank(data, 20)[0x2000:], bytes(0x2000))
        self.power_on()
        _, text = self.ide_nex_text(source)
        self.assertEqual(text, "5\r")

    def test_data_and_module_in_one_bank(self):
        (self.root / "D.BIN").write_bytes(b"\x11\x22")
        source = b"//#PAGE 41 D.BIN\r\nCONST __STACKTOP = $C000;\r\nWORK $A000;\r\n" \
                 b"MAIN() BEGIN ZXN_MODULE(0); MEM[$A000] = F(); END;\r\n" \
                 b"#MODULE $C000 PAGE 40\r\nF() BEGIN RETURN MEM[$C000+$2000-$2000]; END;\r\n#END\r\n"
        self.assertIn("Wrote", self.write(source))
        half = self.bank(self.nex(), 20)
        self.assertEqual(half[0x2000:0x2002], b"\x11\x22")
        self.assertNotEqual(half[:0x2000], bytes(0x2000))

    def test_data_page_is_kept(self):
        # M7b: a module on a //#PAGE page: an error, the data as it was
        (self.root / "D.BIN").write_bytes(b"\x11\x22\x33")
        self.start(b"//#PAGE 40 D.BIN\r\nMAIN() BEGIN END;\r\n#MODULE $A000 PAGE 40\r\nF() BEGIN END;\r\n#END\r\n")
        self.cmd("C")
        self.wait_key(STEPS)
        self.assertIn("Line 3: #MODULE PAGE has //#PAGE data", self.text())
        self.assertEqual(self.phys(40, 0, 3), b"\x11\x22\x33")


WIDE = """CONST __RAM2MB = 1;
MAIN() BEGIN ZXN_MODULE(0); PRINT(F(), /); END;
#MODULE $A000 PAGE {page}
F() BEGIN RETURN 77; END;
#END
"""


class ModuleWide(NexBase):
    """Pages 56-185 (CONST __RAM2MB): held from the compile to the end of
    the run or of the NEX."""

    def test_run(self):
        self.m.nx_ram_2mb()
        self.start(WIDE.format(page=100).encode().replace(b"\n", b"\r\n"))
        self.run_text()
        self.assertIn("Run ended: END", self.screen()[23])
        self.assertEqual(bytes(self.m.nx_phys(100, i) for i in range(3)), b"\x21\x4D\x00")   # LD HL,77 at A000H
        self.assertEqual(self.m.nx_allocated(), 37 + 26)            # given back

    def test_compile_only_and_nex(self):
        self.m.nx_ram_2mb()
        self.start(WIDE.format(page=185).encode().replace(b"\n", b"\r\n"))
        self.cmd("C")
        self.wait_editor(STEPS)
        self.assertEqual(self.m.nx_allocated(), 37 + 26)
        self.assertIn("Wrote", self.write(WIDE.format(page=185).encode().replace(b"\n", b"\r\n")))
        self.assertEqual(self.m.nx_allocated(), 37 + 26)
        data = self.nex()
        self.assertEqual(data[8], 1)                                # 2MB
        self.assertTrue(data[18 + 92])

    def test_page_in_use(self):
        self.m.nx_ram_2mb()
        self.m.nx_take_page(57)
        self.fill_check = [self.m.nx_phys(56, i) for i in range(4)]
        self.start(WIDE.format(page=56).encode().replace(b"\n", b"\r\n"))
        self.cmd("C")
        self.wait_key(STEPS)
        self.assertIn("Line 3: #MODULE PAGE is not free (CONST __RAM2MB needs a 2MB Next)", self.text())
        self.assertEqual([self.m.nx_phys(56, i) for i in range(4)], self.fill_check)
        self.assertEqual(self.m.nx_allocated(), 37 + 26 + 1)

    def test_1mb(self):
        self.start(WIDE.format(page=100).encode().replace(b"\n", b"\r\n"))
        self.cmd("C")
        self.wait_key(STEPS)
        self.assertIn("Line 3: #MODULE PAGE is not free (CONST __RAM2MB needs a 2MB Next)", self.text())
        self.assertEqual(self.m.nx_allocated(), 37 + 26)


if __name__ == "__main__":
    unittest.main()
