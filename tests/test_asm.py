"""The inline assembler, #ASM ... #END (docs/asm.md, tests A1-A8).

A1 assembles one sample of every instruction form of the table
(tools/asmtable.py) in the IDE and compares the bytes with AILZ80ASM's for
the same lines; the Z80N forms, which AILZ80ASM 1.0.31 refuses, and the two
forms it refuses (ADD IX,IX / ADD IY,IY) are compared with their documented
encodings.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from harness import SLANG_HOME, build, setup
from test_compiler import STEPS, errors
from test_language import Language

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import asmtable  # noqa: E402

# The Z80N instructions (ZX Spectrum Next, Z80N documentation).
Z80N = [
    ("SWAPNIB", "ED23"), ("MIRROR A", "ED24"), ("TEST 12H", "ED2712"),
    ("BSLA DE,B", "ED28"), ("BSRA DE,B", "ED29"), ("BSRL DE,B", "ED2A"), ("BSRF DE,B", "ED2B"),
    ("BRLC DE,B", "ED2C"), ("MUL D,E", "ED30"), ("ADD HL,A", "ED31"), ("ADD DE,A", "ED32"),
    ("ADD BC,A", "ED33"), ("ADD HL,1234H", "ED343412"), ("ADD DE,1234H", "ED353412"),
    ("ADD BC,1234H", "ED363412"), ("PUSH 1234H", "ED8A1234"), ("OUTINB", "ED90"),
    ("NEXTREG 7,3", "ED910703"), ("NEXTREG 56H,A", "ED9256"), ("PIXELDN", "ED93"),
    ("PIXELAD", "ED94"), ("SETAE", "ED95"), ("JP (C)", "ED98"), ("LDIX", "EDA4"), ("LDWS", "EDA5"),
    ("LDDX", "EDAC"), ("LDIRX", "EDB4"), ("LDPIRX", "EDB7"), ("LDDRX", "EDBC"),
]
BLOCK = 0x8003              # after JP SLANGINIT


def setUpModule():
    setup()


class Asm(Language):
    def compile_code(self, source):
        """Compile without running. -> (compiled, screen)."""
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
        if compiled:
            self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3)
        return compiled, self.text()

    def code(self, address, count):
        """Bytes of the compiled program at its run address."""
        pages = self.pages()
        out = bytearray()
        for a in range(address, address + count):
            page = pages[self.lay["PG_U4"] + (a - 0x8000) // 0x2000]
            out.append(self.m.nx_phys(page, a & 0x1FFF))
        return bytes(out)

    def ailz80asm(self, lines, org=BLOCK):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)
            (path / "T.ASM").write_text(f" ORG {org:04X}H\n" + "".join(f" {l}\n" for l in lines))
            subprocess.run([build.find_assembler(None), "-i", "T.ASM", "-bin", "T.BIN", "-f"],
                           cwd=work, check=True, capture_output=True)
            return (path / "T.BIN").read_bytes()


class A1Instructions(Asm):
    def assemble_block(self, lines):
        source = "#ASM\n" + "".join(f" {l}\n" for l in lines) + "#END\nMAIN() BEGIN END;\n"
        compiled, screen = self.compile_code(source)
        self.assertTrue(compiled, "\n".join(screen.splitlines()[:12]))

    def test_z80_against_ailz80asm(self):
        lines = list(asmtable.samples())
        expected = self.ailz80asm(lines)
        self.assemble_block(lines)
        ours = self.code(BLOCK, len(expected))
        if ours != expected:            # name the first line that differs
            address = BLOCK
            for line in lines:
                one = self.ailz80asm([line], address)
                if self.code(address, len(one)) != one:
                    self.fail(f"{line}: {self.code(address, len(one)).hex()} expected {one.hex()}")
                address += len(one)
        self.assertEqual(ours, expected)

    def test_z80n_and_forms_ailz80asm_refuses(self):
        cases = Z80N + list(asmtable.NOT_AILZ80ASM.items())
        self.assemble_block([line for line, _ in cases])
        address = BLOCK
        for line, hexbytes in cases:
            expected = bytes.fromhex(hexbytes)
            self.assertEqual(self.code(address, len(expected)).hex().upper(), hexbytes, line)
            address += len(expected)

    def test_every_z80n_row_is_checked(self):
        # the table's Z80N rows are the list above
        names = {line.split()[0] for line, _ in Z80N}
        rows = {row[0] for row in asmtable.ROWS if row[-1]}
        self.assertEqual(rows, names)


class A1Expressions(Asm):
    def test_numbers_and_operators_as_ailz80asm(self):
        lines = ["DW 1010B", "DW 0x1F", "DW %101", "DW $1F", "DW 0FFH", "DW 'A'", "DW LOW 1234H",
                 "DW HIGH 1234H + 1", "DW LOW(1234H)+1", "DW 7/2*2", "DW 1+2<<1", "DW 6&3|8", "DW 5^1&3",
                 "DW -7/2", "DW -7%2", "DW ~0", "DW !0", "DW 3-1-1", "DW $", "DW $+2-$", "DW 100H>>4",
                 "LD A,(5)", "LD A,(5)+1", "LD HL,(1+2)*3", "LD (IX+2*3),A", "LD (IY-(1+1)),B",
                 'DB "AB",0,-1,255', "DS 3,0AAH", "DS 2", "ALIGN 8", "DB 1",
                 "LD A,('(')", "LD A,(')')", "LD A,('(')+1", "LD HL,(')'+1)", "LD A,('A')",
                 "LD A,('A'+1)", "LD HL,('A')"]
        expected = self.ailz80asm(lines)
        compiled, screen = self.compile_code("#ASM\n" + "".join(f" {l}\n" for l in lines)
                                             + "#END\nMAIN() BEGIN END;\n")
        self.assertTrue(compiled, screen)
        self.assertEqual(self.code(BLOCK, len(expected)).hex(), expected.hex())

    def test_binary_0b_as_ailz80asm(self):
        # 0b0101 (slang's examples/MSXSPDRV2.SL) as AILZ80ASM reads it: "0b"
        # or "0B" and more after it, "_" skipped; a last H makes the number
        # hexadecimal (0b1H, 0B0H, 0bAh); "0b" alone is 0 (the B suffix)
        lines = ["DB 0b0101", "DB 0B11", "DB 0b1H", "DB 0B0H", "DB 0b", "DB 0bAh", "DB 0b_0101",
                 "DW 0b1111000011110000", "DW 0b11111111111111111", "DB 0b1+1", "DW 0B1H+0b10",
                 "DB %0101", "DB 0101B", "DB 0FFH", "LD A,0b11"]
        expected = self.ailz80asm(lines)
        compiled, screen = self.compile_code("#ASM\n" + "".join(f" {l}\n" for l in lines)
                                             + "#END\nMAIN() BEGIN END;\n")
        self.assertTrue(compiled, screen)
        self.assertEqual(self.code(BLOCK, len(expected)).hex(), expected.hex())

    def test_binary_0b_refused_as_ailz80asm(self):
        bad = ["0b2", "0b0101b", "0B1B"]
        for number in bad:
            with self.assertRaises(subprocess.CalledProcessError, msg=number):
                self.ailz80asm([f"DB {number}"])
        run = self.compile_run("MAIN()\nBEGIN\n#ASM\n" + "".join(f" DB {n}\n" for n in bad)
                               + " DB 0b01\n#END\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual([line for line, _ in errors(run)], [4, 5, 6])


class A2Names(Asm):
    def test_names_from_asm_as_slangc(self):
        # SLANG functions, _V_ variables, _LBL_ labels, _HL and _HL+1, runtime
        # names, local labels, and forward references with a constant
        self.same_as_slangc("""VAR X, Y, Z, W;
MAIN()
BEGIN
  X = 1;
LAB1:
#ASM
 LD HL,(_V_X)
 INC HL
 LD (_V_X),HL
 CALL GETV
 LD (_V_Y),HL
 LD HL,_LBL_LAB1
 LD (_V_Z),HL
 LD HL,0102H
 LD (_HL),HL
 LD A,3
 LD (_HL+1),A
 LD A,'Z'
 CALL PRT
 LD HL,(.tbl+2)
 LD DE,FORW
 OR A
 SBC HL,DE
 LD (_V_W),HL
 JR .over
.tbl: DW PRT+0, FORW-1, .over
.over:
#END
  PRINT(/, X, " ", Y, " ", Z == &LABADDR, " ", ^HL, " ", W, /);
END;
GETV() BEGIN RETURN 4321; END;
LABADDR() BEGIN RETURN 0; END;
#ASM
FORW: NOP
#END
""".replace("Z == &LABADDR", "Z > 8000H"))

    def test_function_statics_as_slangc(self):
        # _V_FS_S: the static S of the function FS
        self.same_as_slangc("""VAR S;
FS()
VAR S;
BEGIN
#ASM
 LD HL,(_V_FS_S)
 INC HL
 LD (_V_FS_S),HL
 LD HL,(_V_S)
 INC HL
 INC HL
 LD (_V_S),HL
#END
  RETURN S;
END;
MAIN()
BEGIN
  FS();
  PRINT(FS(), " ", S, /);
END;
""")

    def test_runtime_names_are_linked(self):
        # A4: a runtime piece only #ASM calls is linked and in the map
        run = self.compile_run("MAIN()\nBEGIN\n#ASM\n LD A,'Q'\n CALL PRT\n LD HL,7\n CALL P10\n#END\nEND;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "Q7")
        self.assertIn("P10", run.map["R"])

    def test_expressions_with_later_names(self):
        # A2b: what may wait for a later name, and what may not
        run = self.compile_run("""VAR A1, A2, A3, A4;
MAIN()
BEGIN
#ASM
ST: LD HL,(.w)
 LD (_V_A1),HL
 LD HL,LT-1
 LD (_V_A2),HL
 LD A,LOW ST
 LD L,A
 LD H,0
 LD (_V_A3),HL
 JR LT
.w: DW LT+2
EN: DW EN-ST
LT: LD HL,(EN)
 LD (_V_A4),HL
#END
  PRINT(A1 - A2, " ", A3, " ", A4, /);
END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, f"3 {run.map['L']['ST'][0] & 0xFF} 24\r")      # A3 = LOW ST

    def test_name_dot_local(self):
        # Name.local is the local label of the routine Name (as
        # AILZ80ASM: TILELIB's ld (TileFillMap.ref_mapchipadr+2),hl): back and
        # forward, + n, JP / CALL / DW, the same local name in two routines,
        # another #ASM block, any case
        self.same_as_slangc("""VAR R1, R2, R3, R4, R5;
MAIN()
BEGIN
#ASM
 LD HL,LATER.val+1
 LD A,(HL)
 LD (_V_R1),A
 LD A,(First.val)
 LD (_V_R2),A
 CALL second.go
 LD (_V_R3),A
 LD HL,(TBL)
 LD A,(HL)
 LD (_V_R4),A
 JP DONE
First:
.val: DB 11
.go: LD A,1
 RET
Second:
.val: DB 22
.go: LD A,(SECOND.VAL)
 RET
TBL: DW Later.val+2
DONE:
#END
  PATCH();
  PRINT(R1, " ", R2, " ", R3, " ", R4, " ", R5, /);
END;
PATCH()
BEGIN
#ASM
 LD A,99
 LD (Later.slot+1),A
 CALL Later.slot
 LD (_V_R5),A
#END
END;
#ASM
Later:
.val: DB 33, 44, 55
.slot: LD A,0
 RET
#END
""")

    def test_name_dot_local_scopes_apart(self):
        # routines 128 scopes apart: one has .x, the other's
        # Name.x is not it; and the errors
        between = "\n".join(f"L{i}: NOP" for i in range(127))
        run = self.compile_run(f"""MAIN()
BEGIN
#ASM
 LD A,(ONE.x)
 JP OUT
ONE: NOP
{between}
TWO:
.x: DB 5
OUT:
 LD A,(NOPE.x)
 LD A,(TWO.y)
 LD A,(_V_Q.x)
#END
END;
""")
        self.assertFalse(run.compiled)
        lines = [line for line, _ in errors(run)]
        self.assertEqual(lines[:1], [4], run.screen)                     # ONE.x: not TWO's .x
        self.assertIn(4 + 1 + 1 + 127 + 2 + 2, lines)                    # NOPE.x
        self.assertIn(4 + 1 + 1 + 127 + 2 + 3, lines)                    # TWO.y

    def test_high_and_low_as_labels_with_locals(self):
        # HIGH.slot is a name (the label HIGH's .slot), not the
        # operator on this scope's .slot: with no label HIGH / LOW, an error
        run = self.compile_run("MAIN()\nBEGIN\n#ASM\nTBL:\n.slot: DB 0\n DW HIGH.slot\n DW LOW.slot\n#END\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual([line for line, _ in errors(run)], [6, 7], run.screen)

    def test_high_and_low_labels_qualified(self):
        # HIGH: and LOW: with their own .slot, read from a third
        # scope as HIGH.slot / LOW.slot
        run = self.compile_run("""VAR R1, R2;
MAIN()
BEGIN
#ASM
 LD A,(HIGH.slot)
 LD L,A
 LD H,0
 LD (_V_R1),HL
 LD A,(LOW.slot)
 LD L,A
 LD (_V_R2),HL
 JP DONE
HIGH: DB 9
.slot: DB 1
LOW: DB 8
.slot: DB 2
DONE:
#END
  PRINT(R1, " ", R2, /);
END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "1 2\r")

    def test_high_and_low_with_a_blank_are_operators(self):
        # HIGH .slot: the operator on this scope's .slot (the same as
        # SKIP.slot, bytes swapped)
        run = self.compile_run("VAR R;\nMAIN()\nBEGIN\n#ASM\n JP SKIP\nSKIP:\n JR $+3\n.slot: DB 0\n"
                               " LD A,HIGH .slot\n LD L,A\n LD A,LOW .slot\n LD H,A\n LD (_V_R),HL\n"
                               " LD HL,SKIP.slot\n LD A,H\n LD H,L\n LD L,A\n OR A\n LD DE,(_V_R)\n SBC HL,DE\n"
                               " LD (_V_R),HL\n#END\n  PRINT(R, /);\nEND;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "0\r")

    def test_qualifier_past_slang_locals(self):
        # a function's VAR of the same name does not hide the
        # #ASM label before '.'; a SLANG name alone is not a qualifier
        run = self.compile_run("""VAR R;
MAIN()
BEGIN
  VAR TARGET;
  TARGET = 1;
#ASM
 LD A,(TARGET.slot)
 LD L,A
 LD H,0
 LD (_V_R),HL
#END
  PRINT(R, /);
END;
#ASM
TARGET:
.slot: DB 42
#END
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "42\r")

    def test_a_slang_name_is_no_qualifier(self):
        run = self.compile_run("VAR G;\nMAIN()\nBEGIN\n  VAR L;\n#ASM\n LD A,(L.x)\n LD A,(G.x)\n#END\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual([line for line, _ in errors(run)], [6, 7], run.screen)

    def test_name_dot_local_is_not_a_definition(self):
        run = self.compile_run("MAIN()\nBEGIN\n#ASM\nAA:\nAA.x: NOP\n#END\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual([line for line, _ in errors(run)][:1], [5])

    def test_expressions_refused_with_their_lines(self):
        run = self.compile_run("""MAIN()
BEGIN
#ASM
ST: DW EN-LT
 DB LOW LT
 LD A,LT*2
 LD A,300
EN: NOP
LT: NOP
#END
END;
""")
        self.assertFalse(run.compiled)
        # (DB LOW LT, a later label, is filled later)
        self.assertEqual(errors(run), [(4, "#ASM: the expression needs names defined before it"),
                                       (6, "#ASM: the expression needs names defined before it"),
                                       (7, "#ASM: value out of range")])

    def test_high_and_low_of_a_later_label(self):
        # as AILZ80ASM: HIGH / LOW of a label after it, as
        # the whole byte (filled after the code pass)
        self.same_as_slangc("""VAR R, S;
CONST T2 = TB2;
MAIN()
BEGIN
#ASM
 LD A,HIGH (TB2+1)
 LD H,A
 LD A,LOW (TB2+1)
 LD L,A
 LD (_V_R),HL
 LD HL,(TBW)
 LD (_V_S),HL
 JR SKIP
TBW: DB LOW TB2, HIGH TB2
TB2: DB 2
SKIP:
#END
  PRINT(R - T2, " ", S - T2, /);
END;
""")

    def test_high_and_low_of_a_later_label_alone(self):
        run = self.compile_run("""MAIN()
BEGIN
#ASM
 LD A,HIGH LT+1
 DW HIGH LT
 LD A,HIGH LOW LT
 LD A,-HIGH LT
LT: NOP
#END
END;
""")
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run), [(4, "#ASM: the expression needs names defined before it"),
                                       (5, "#ASM: the expression needs names defined before it"),
                                       (6, "#ASM: the expression needs names defined before it"),
                                       (7, "#ASM: define it before this line")])

    def test_lifetimes(self):
        # A2c: _LBL_ must be passed already; later #ASM labels and functions
        # are filled after the locals of the functions after them are gone
        run = self.compile_run("MAIN()\nBEGIN\n#ASM\n JP _LBL_LATER\n#END\nLATER:\nEND;\n")
        self.assertEqual(errors(run), [(4, "#ASM: define it before this line")])
        self.power_on()
        run = self.compile_run("""VAR R, R2;
MAIN()
BEGIN
  VAR L1, L2;
  L1 = 5;
#ASM
 LD HL,(TWO+1)
 LD (_V_R),HL
 LD HL,F2+1
 DEC HL
 LD (_V_R2),HL
 JR .x
 LD HL,0
.x:
#END
  PRINT(R, " ", R2 == &F2, " ", F2(), /);
END;
F1(A) BEGIN VAR B, C, D; B = A; C = B; RETURN C; END;
F2() BEGIN VAR Q; Q = 9; RETURN Q; END;
#ASM
TWO: DB 0
 DW 1234
#END
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "1234 1 9\r")

    def test_forward_reference_table_size(self):
        # A2d: 800 later references fit, the 801st is refused on its line
        many = "".join(" DW L+1\n" for _ in range(800))
        run = self.compile_run("MAIN()\nBEGIN\n#ASM\n" + many + "L: NOP\n#END\nEND;\n")
        self.assertTrue(run.compiled, run.screen)
        self.power_on()
        run = self.compile_run("MAIN()\nBEGIN\n#ASM\n" + many + " DW L+1\nL: NOP\n#END\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run), [(804, "Too many forward references in #ASM")])


class A3Refused(Asm):
    def test_what_asm_does_not_do(self):
        run = self.compile_run("""MAIN()
BEGIN
#ASM
M MACRO
 REPT 3
 ORG 9000H
#IF EXISTS
X EQU LATER
 LDX A,B
 JR $+200
 CALL NOWHERE
 include "NONE.BIN",B
 NOPE
LATER: NOP
#END
END;
""")
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run), [(4, "Not supported in #ASM"), (5, "Not supported in #ASM"),
                                       (6, "Not supported in #ASM"), (7, "Not supported in #ASM"),
                                       (8, "#ASM: define it before this line"),
                                       (9, "#ASM: no such instruction or operands"),
                                       (10, "#ASM: value out of range"), (11, "Undefined name"),
                                       (12, "#ASM: the file cannot be included"),
                                       (13, "#ASM: no such instruction or operands")])

    def test_errors_in_an_included_file(self):
        self.put("LIB.SL", "F()\nBEGIN\n#ASM\n EX HL,DE\n#END\nEND;\n")
        run = self.compile_run('MAIN() BEGIN END;\n#INCLUDE "LIB.SL"\n')
        self.assertFalse(run.compiled)
        self.assertIn("LIB.SL Line 4: #ASM: no such instruction or operands", run.screen)

    def test_missing_end_and_later_name_never_defined(self):
        run = self.compile_run("MAIN()\nBEGIN\n#ASM\n JP NEVER+1\n NOP\n")
        self.assertFalse(run.compiled)
        self.assertIn((5, "#END missing"), errors(run))

    def test_labels_without_colon(self):
        # a label alone on its line, or before a comment
        run = self.compile_run("""VAR R;
MAIN()
BEGIN
#ASM
 JR SKIP
FIRST: NOP
MARK
 DW MARK
NEXT ; a comment
SKIP:
 LD HL,NEXT
 LD DE,MARK
 OR A
 SBC HL,DE
 LD (_V_R),HL
#END
  PRINT(R, /);
END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "2\r")

    def test_include_closes_its_file_when_out_of_room(self):
        # past the code area before the first read, the file is closed
        (self.root / "BIG.BIN").write_bytes(bytes(16))
        run = self.compile_run("ORG 0FCFCH;\nNOPE;\nMAIN() BEGIN END;\n")
        self.assertFalse(run.compiled)
        before = self.m.nx_open_handles()
        for _ in range(2):
            self.power_on()
            run = self.compile_run('ORG 0FCFCH;\n#ASM\n DS 2\n include "BIG.BIN",B\n#END\nMAIN() BEGIN END;\n')
            self.assertFalse(run.compiled)
            self.assertIn((4, "Code does not fit"), errors(run))
            self.assertEqual(self.m.nx_open_handles(), before)

    def test_deep_expression(self):
        # parentheses deeper than the compiler's stack stop cleanly
        deep = "(" * 120 + "1" + ")" * 120
        run = self.compile_run(f"MAIN()\nBEGIN\n#ASM\n DW {deep}\n LD A,{'-' * 200}1\n#END\nEND;\n")
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run), [(4, "Nested too deeply")])

    def test_include_past_the_code_area(self):
        (self.root / "BIG.BIN").write_bytes(bytes(1024))
        run = self.compile_run('ORG 0FB00H;\nMAIN()\nBEGIN\nEND;\n#ASM\n include "BIG.BIN",B\n#END\n')
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run), [(6, "Code does not fit")])


class A5FromSlang(Asm):
    SOURCE = """CONST TADR = TBL;
CONST TADR2 = TBL + 4;
CONST TA3 = TADR2 - 1;
VAR BYTE BC1:BCOUNT;
VAR W1:WVAL;
ARRAY BYTE AR[]:TBL;
MACHINE ADD3(1):ADDTHREE;
MAIN()
BEGIN
  BC1 = BC1 + 5;
  W1 = 1000;
  PRINT(MEM[TADR], " ", MEM[TADR2], " ", MEM[TA3], " ", AR[2], " ", &AR == TADR, /);
  PRINT(BC1, " ", MEM[BCOUNT], " ", MEMW[WVAL], " ", ADD3(39), " ", BCOUNT - TADR, /);
  AR[1] = 77;
  PRINT(MEM[TADR + 1], /);
END;
#ASM
TBL: DB 10, 11, 12, 13, 14, 15
BCOUNT: DB 7
WVAL: DW 0
ADDTHREE: INC HL
 INC HL
 INC HL
 RET
#END
"""

    def test_labels_from_slang(self):
        run = self.compile_run(self.SOURCE)
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "10 14 13 12 1\r12 12 1000 42 6\r77\r")
        labels = run.map["L"]
        self.assertEqual(labels["BCOUNT"][0], labels["TBL"][0] + 6)
        self.assertEqual(labels["TBL"][1], 18)                      # its line
        self.assertEqual(run.map["C"]["TADR2"][0], labels["TBL"][0] + 4)
        self.assertEqual(run.map["V"]["BC1"][0], labels["BCOUNT"][0])

    def test_as_slangc(self):
        # slangc takes labels in CONSTs and after ARRAY / MACHINE ':', not in
        # expressions; its VAR x:label is in WORK, not at the label (a slangc
        # issue), so that part is left out here
        self.same_as_slangc("""CONST TADR = TBL, BADR = BCOUNT;
CONST TADR2 = TBL + 4;
CONST TA3 = TADR2 - 1;
ARRAY BYTE AR[]:TBL;
MACHINE ADD3(1):ADDTHREE;
MAIN()
BEGIN
  PRINT(MEM[TADR], " ", MEM[TADR2], " ", MEM[TA3], " ", AR[2], " ", &AR == TADR, /);
  PRINT(MEM[BADR], " ", ADD3(39), " ", BADR - TADR, /);
  AR[1] = 77;
  PRINT(MEM[TADR + 1], /);
END;
#ASM
TBL: DB 10, 11, 12, 13, 14, 15
BCOUNT: DB 7
ADDTHREE: INC HL
 INC HL
 INC HL
 RET
#END
""")

    def test_only_globals_at_labels(self):
        # a function's variables are gone before the labels are known
        tail = "MAIN() BEGIN FS(); END;\n#ASM\nDATA: DW 1\n#END\n"
        run = self.compile_run("VAR G:DATA;\nFS()\nBEGIN\n  VAR L:DATA;\n  RETURN L;\nEND;\n" + tail)
        self.assertEqual(errors(run), [(4, "Only a global may be at a #ASM label")])
        self.power_on()
        run = self.compile_run("VAR G:DATA;\nFS()\nVAR S:DATA;\nBEGIN\n  RETURN S;\nEND;\n" + tail)
        self.assertEqual(errors(run)[0], (3, "Only a global may be at a #ASM label"))

    def test_parenthesized_target_at_a_label(self):
        # (X) = v takes the load of X back, its chained operand too
        run = self.compile_run("""VAR X:DATA;
MAIN()
BEGIN
  (X) = 1;
  (^HL) = 7;
  PRINT(X, " ", ^HL, " ", MEMW[DA], /);
END;
CONST DA = DATA;
#ASM
DATA: DW 0
#END
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "1 7 1\r")

    def test_machine_declared_twice(self):
        # once only, at an address or at a label; and not also a function
        tail = "MAIN() BEGIN END;\n#ASM\nTARGET: RET\n#END\n"
        for first, second in (("9000H", "TARGET"), ("TARGET", "9000H"), ("TARGET", "TARGET")):
            run = self.compile_run(f"MACHINE F1(0):{first};\nMACHINE F1(0):{second};\n" + tail)
            self.assertEqual(errors(run), [(2, "Name already defined")], (first, second))
            self.power_on()
        # the name of a CONST (here an alias of a later label) or a variable
        for other, line in (("CONST F1 = TARGET;", 2), ("VAR F1;", 1)):
            self.power_on()
            run = self.compile_run(other + "\nMACHINE F1(0):9000H;\n" + tail)
            self.assertEqual(errors(run), [(line, "Name already defined")], other)
        self.power_on()
        # a function of the same name after it is not read as a definition
        run = self.compile_run("MACHINE F1(0):TARGET;\nF1() BEGIN END;\n" + tail)
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run), [(2, "Expression expected")])

    def test_label_addresses_in_code_as_slangc(self):
        # <label> in CODE(...): its address
        self.same_as_slangc("""CONST LA = LBL;
MAIN()
BEGIN
  PRINT(MEMW[CODE(<LBL>)] == LA, " ", MEM[LA], /);
END;
#ASM
LBL: DB 3
#END
""")

    def test_label_addresses_in_lists(self):
        # and in an initial-value list (a CODE list; slangc does not take it)
        run = self.compile_run("""CONST LA = LBL;
ARRAY BYTE TB[3] = { 1, <LBL>, 9 };
MAIN()
BEGIN
  PRINT(TB[0], " ", MEMW[&TB[1]] == LA, " ", TB[3], /);
END;
#ASM
LBL: DB 3
#END
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "1 1 9\r")

    def test_labels_are_not_constants(self):
        run = self.compile_run("""CONST BAD = TBL * 2;
MAIN() BEGIN END;
#ASM
TBL: NOP
#END
""")
        self.assertEqual(errors(run), [(1, "A #ASM label may only have a constant added")])
        self.power_on()
        # the shape is read, not tried with values (MOD keeps them)
        run = self.compile_run("""CONST PTR = TBL MOD 49152;
CONST PTR2 = TBL + 2 * 2;
CONST PTR3 = 2 + TBL;
CONST OK = TBL - 1, OK2 = OK + K;
CONST K = 5;
MAIN() BEGIN END;
#ASM
TBL: NOP
#END
""")
        self.assertEqual(errors(run), [(1, "A #ASM label may only have a constant added"),
                                       (2, "A #ASM label may only have a constant added"),
                                       (3, "A #ASM label may only have a constant added")])
        self.power_on()
        run = self.compile_run("""CONST T = TBL;
ARRAY A[T];
MAIN() BEGIN END;
#ASM
TBL: NOP
#END
""")
        self.assertEqual(errors(run), [(2, "Constant expression expected")])


class A6Frame(Asm):
    def test_where_asm_may_stand(self):
        self.put("LIB.SL", "#ASM\nINCD: LD HL,(_V_Y)\n INC HL\n LD (_V_Y),HL\n RET\n#END\n")
        run = self.compile_run("""VAR X, Y;
#IF ENV_TYPE == 99
#ASM
 THIS IS NOT ASSEMBLED
#END
#ENDIF
#INCLUDE "LIB.SL"
MAIN()
BEGIN
  X
#ASM
 CALL INCD
#END
  IF Y == 1 THEN
#ASM
 CALL INCD
#END
  PRINT(Y, /);
END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "2\r")


class A7Include(Asm):
    def test_binary_include_across_pages(self):
        data = bytes((i * 7) & 0xFF for i in range(9000))
        (self.root / "DATA.BIN").write_bytes(data)
        run = self.compile_run("""MAIN()
BEGIN
  PRINT(MEM[DATA], " ", MEM[DATA + 8999], " ", MEM[AFTER], " ", AFTER - DATA, /);
END;
#ASM
DATA: include "DATA.BIN",B
AFTER: DB 99
#END
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, f"0 {(8999 * 7) & 0xFF} 99 9000\r")
        start = run.map["L"]["DATA"][0]
        self.assertEqual(self.code(start, 9000), data)


EXAMPLES = SLANG_HOME / "examples/zxn"


class A8Sample(Asm):
    def test_the_slangc_samples_asm_block(self):
        # the #ASM block of examples/zxn/game_nomusic.sl as it is (the
        # rest of that program uses FLOAT, which the IDE does not have)
        sample = EXAMPLES / "game_nomusic.sl"
        for name in ("block.nxp", "block.til"):
            (self.root / name).write_bytes((EXAMPLES / name).read_bytes())
        lines = sample.read_bytes().decode("latin-1").split("\n")
        start = next(i for i, l in enumerate(lines) if l.startswith("#ASM"))
        run = self.compile_run("""CONST TILEADR = TILES;
CONST TILEMAPADR = TILE_MAP;
CONST PALADR = TILE_PAL;
CONST INTTABLE = InterrultVectorTable;
VAR BYTE BCOUNTER:BYTECOUNTER;
VSYNC_PROC() { }
main()
{
  BCOUNTER = 5;
  PRINT(MEM[PALADR], " ", MEM[TILEMAPADR + 40], " ", TILEADR - PALADR, " ",
        INTTABLE - INTTABLE / 32 * 32, " ", MEM[INTTABLE + 22] == LOW_ULA(), " ", BCOUNTER, /);
}
LOW_ULA() { RETURN MEM[INTTABLE + 22]; }
""" + "\n".join(lines[start:]))
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, f"{(EXAMPLES / 'block.nxp').read_bytes()[0]} 3 1472 0 1 5\r")
        labels = run.map["L"]
        self.assertEqual(labels["TILES"][0] - labels["TILE_PAL"][0], 512 + 24 * 40)
        self.assertEqual(self.code(labels["TILES"][0], 2048), (EXAMPLES / "block.til").read_bytes())
        self.assertEqual(run.map["V"]["BCOUNTER"][0], labels["BYTECOUNTER"][0])


if __name__ == "__main__":
    unittest.main()
