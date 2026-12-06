"""The rest of the language (the C tests widened).

Each feature is compiled in the IDE and, where slangc has it, compared with
the same source through slangc (C1). #INCLUDE files are written to the
model's card and next to slangc's source.
"""
import re
import unittest

from harness import setup
from test_compiler import CompilerMachine, errors


def big_include(size, value=7, name="F"):
    """An #INCLUDE text of exactly SIZE bytes: comment lines (CR LF), then
    NAME() returning VALUE at its very end (in the pool's last bytes when
    it fills the pool)."""
    tail = f"{name}() BEGIN RETURN {value}; END;\r\n".encode()
    body = bytearray()
    while len(body) < size - len(tail):
        left = size - len(tail) - len(body)
        body += (b"// " + b"x" * min(200, left - 5) + b"\r\n") if left >= 6 else b" " * left
    body += tail
    assert len(body) == size
    return bytes(body)


# the #INCLUDE pool: 5 pages less its head (300H); a file may fill it
INCLUDE_POOL = 5 * 0x2000 - 0x300


def setUpModule():
    setup()


# open a missing file, write, seek, read 2 bytes ("DE") just before X
FILES_SOURCE = """VAR F, W, X, C1, C2, C3;
ARRAY POS[1];
MAIN()
BEGIN
  X = 7;
  F = FOPEN("NONE.DAT", 1); GETREG(); C1 = ^CARRY;
  F = FOPEN("R.DAT", $0E); GETREG(); C2 = ^CARRY;
  FWRITE(F, "ABCDEF", 6); FCLOSE(F);
  F = FOPEN("R.DAT", 1); GETREG(); C3 = ^CARRY;
  POS[0] = 3; POS[1] = 0;
  FSEEK(F, POS, 0);
  FREAD(F, &W, 2); FCLOSE(F);
"""


class Language(CompilerMachine):
    def setUp(self):
        super().setUp()
        self.extra = {}

    def put(self, name, text):
        """A file next to SOURCE.SL (and next to slangc's copy)."""
        data = text.encode("latin-1")
        self.extra[name] = data
        (self.root / name).write_bytes(data)

    def ide(self, field, size=1):
        at = self.k("K_IDE") + self.lay[field]
        return self.m.nx_peek(at) | (self.m.nx_peek(at + 1) << 8 if size == 2 else 0)

    def line_address(self, line):
        page = self.pages()[self.lay["PG_LINES"]]
        return self.m.nx_phys(page, 2 * line) | self.m.nx_phys(page, 2 * line + 1) << 8


class C8Include(Language):
    def test_include_up_to_the_pool(self):
        # five pages (CHIPLIB.LIB is 32,856 bytes); one byte more
        # is refused as before
        for size, ok in ((32856, True), (INCLUDE_POOL, True), (INCLUDE_POOL + 1, False)):
            with self.subTest(size=size):
                (self.root / "BIG.SL").write_bytes(big_include(size))
                run = self.compile_run('#INCLUDE "BIG.SL"\nMAIN() BEGIN PRINT(F(), /); END;\n')
                if ok:
                    self.assertEqual(run.text, "7\r", run.screen)
                else:
                    self.assertEqual(errors(run), [(1, "#INCLUDE file not found, too big or nested too deeply")])

    def test_includes_past_32k_together(self):
        # three files in the pool, the last across its 4th and 5th pages
        for i, name in enumerate(("U1", "U2", "U3")):
            (self.root / f"{name}.SL").write_bytes(big_include(12000, i + 1, name))
        run = self.compile_run('#INCLUDE "U1.SL"\n#INCLUDE "U2.SL"\n#INCLUDE "U3.SL"\n'
                               'MAIN() BEGIN PRINT(U1(), U2(), U3(), /); END;\n')
        self.assertEqual(run.text, "123\r", run.screen)

    def test_include_and_nesting(self):
        self.put("LIB.SL", 'CONST LK = 40;\n#INCLUDE "LIB2.SL"\nTWICE(X) BEGIN RETURN X + X; END;\n')
        self.put("LIB2.SL", "VAR LV;\nTHRICE(X)\nBEGIN\n  RETURN X * 3;\nEND;\n")
        self.same_as_slangc("""#INCLUDE "LIB.SL"
MAIN()
BEGIN
  LV = 5;
  PRINT(TWICE(LK), " ", THRICE(LV), " ", K2, /);
END;
CONST K2 = LK + 2;
""")

    def test_a_file_included_twice(self):
        # #INCLUDE takes a file as many times as it is written, also from
        # inside another file: its names are defined twice (manual/language.md;
        # TILESPR.LIB with SPRLIB.LIB on the X1, manual-x1)
        self.put("B.SL", "VAR BV;\nF() BEGIN RETURN 7; END;\n")
        self.put("A.SL", '#INCLUDE "B.SL"\nH() BEGIN RETURN F() + 1; END;\n')
        for source in ('#INCLUDE "B.SL"\n#INCLUDE "B.SL"\n', '#INCLUDE "B.SL"\n#INCLUDE "A.SL"\n'):
            with self.subTest(source=source):
                run = self.compile_run(source + "MAIN() BEGIN PRINT(F(), /); END;\n")
                self.assertFalse(run.compiled)
                self.assertIn("B.SL Line 1: Name already defined", run.screen)
                self.assertIn("B.SL Line 2: Name already defined", run.screen)

    def test_forward_typed_calls_into_an_include(self):
        # C2b carried over: functions defined in an included file and
        # inside #IF are known before their definition, with their types
        self.put("LIB.SL", "#IF ENV_TYPE == 6\nFA(WORD A, WORD B) BEGIN RETURN A - B; END;\n#ELSE\n"
                           "FA(WORD A) BEGIN RETURN A; END;\n#ENDIF\n")
        run = self.compile_run('MAIN()\nBEGIN\n  PRINT(FA(9), /);\nEND;\n#INCLUDE LIB.SL\n')
        self.assertEqual(errors(run), [(3, "Wrong number of arguments")])
        self.power_on()       # (a slangc run does not come back: compile in the IDE first)
        self.same_as_slangc('MAIN()\nBEGIN\n  PRINT(FA(9, 4), /);\nEND;\n#INCLUDE LIB.SL\n')

    def test_lines_after_an_include(self):
        # the text's lines go on counting after the included file's
        self.put("LIB.SL", "\n\n\nF1() BEGIN RETURN 1; END;\n\n\n")
        run = self.compile_run('#INCLUDE "LIB.SL"\nMAIN()\nBEGIN\n  PRINT(F1(), /);\n  PRINT(F2(), /);\nEND;\n'
                               "F2()\nBEGIN\n  RETURN 2;\nEND;\n")
        self.assertTrue(run.compiled)
        self.assertEqual(run.text, "1\r2\r")
        functions = run.map["F"]
        self.assertEqual(functions["MAIN"][1], 2)
        self.assertEqual(functions["F2"][1], 7)
        self.assertEqual(functions["F1"][1], 1)              # the #INCLUDE line
        self.assertEqual(self.line_address(7), functions["F2"][0])
        self.assertEqual(self.line_address(5), self.line_address(4) + 9)   # CALL F1, P10, PCRONE

    def test_errors_in_an_included_file(self):
        self.put("LIB.SL", "F()\nBEGIN\n  RETURN 1 + ;\nEND;\n")
        run = self.compile_run('MAIN() BEGIN END;\n\n#INCLUDE "LIB.SL"\nG() BEGIN X = 1; END;\n')
        self.assertFalse(run.compiled)
        self.assertIn("LIB.SL Line 3: Expression expected", run.screen)
        self.assertEqual(errors(run), [(4, "Undefined name")])
        self.assertEqual(self.ide("IDE_ERRLINE", 2), 3)       # the editor goes to the #INCLUDE

    def test_missing_and_too_deep(self):
        run = self.compile_run('#INCLUDE "NONE.SL"\nMAIN() BEGIN END;\n')
        self.assertEqual(errors(run), [(1, "#INCLUDE file not found, too big or nested too deeply")])
        self.power_on()
        self.put("SELF.SL", "#INCLUDE SELF.SL\n")
        run = self.compile_run('#INCLUDE SELF.SL\nMAIN() BEGIN END;\n')
        self.assertIn("SELF.SL Line 1: #INCLUDE file not found, too big or nested too deeply", run.screen)
        self.assertEqual(len(run.screen.split("nested too deeply")), 2)   # once

    def test_chain(self):
        # #CHAIN (not in slangc): the chained file goes on, the rest is not read
        self.put("PART2.SL", "MAIN() BEGIN PRINT(K, /); END;\n")
        run = self.compile_run("CONST K = 7;\n#CHAIN PART2.SL\nthis is never read\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "7\r")


class C8If(Language):
    def test_branches(self):
        self.same_as_slangc("""CONST A = 1, B = 0;
MAIN()
BEGIN
#IF A == 1
  PRINT("A1 ");
#IF B
  PRINT("B ");
#ELSE
  PRINT("NOT B ");
#ENDIF
#ELSE
  PRINT("NOT A ");
#IF 1
  PRINT("NEVER ");
#ENDIF
#ENDIF
#IF UNKNOWN == 0 AND ENV_TYPE == 6 AND OS_TYPE == 5
  PRINT("ZXN ");
#END
#IF (A + 2) * 3 <> 9 OR NOT 0 == 0
  PRINT("NO ");
#ELSE
  PRINT("YES ");
#ENDIF
  PRINT(/);
END;
""")

    def test_environment_names_only_in_if(self):
        run = self.compile_run("MAIN()\nBEGIN\n  PRINT(ENV_TYPE);\nEND;\n")
        self.assertEqual(errors(run), [(3, "Undefined name")])     # slangc: "Undefined variable"

    def test_override_before_include(self):
        # the library pattern: a CONST before #INCLUDE picks the branch
        self.put("LIB.SL", "#IF (OVERRIDE != 1)\nCONST SIZE = 42;\n#ENDIF\n")
        self.same_as_slangc('CONST OVERRIDE = 1;\nCONST SIZE = 50;\n#INCLUDE LIB.SL\n'
                            'MAIN() BEGIN PRINT(SIZE, /); END;\n')

    def test_no_override(self):
        self.put("LIB.SL", "#IF (OVERRIDE != 1)\nCONST SIZE = 42;\n#ENDIF\n")
        self.same_as_slangc('#INCLUDE LIB.SL\nMAIN() BEGIN PRINT(SIZE, /); END;\n')

    def test_const_without_semicolon_before_if(self):
        # as slangc's main (612d67c on): "#IF uses CONST 'A', whose value is not
        # known here (its declaration continues past a preprocessor directive
        # ...)". A CONST that needs a later one is not known there either.
        run = self.compile_run("CONST A = 1\n#IF A\nCONST R = 7;\n#ELSE\nCONST R = 9;\n#ENDIF\n"
                               "MAIN() BEGIN PRINT(R, /); END;\n")
        self.assertEqual(errors(run), [(2, "CONST not known at this #IF")])
        self.power_on()
        run = self.compile_run("CONST X = Y * 2;\nCONST Y = 3;\n#IF X == 6\nCONST R = 7;\n#ENDIF\n"
                               "MAIN() BEGIN PRINT(R, /); END;\n")
        self.assertEqual(errors(run)[0], (3, "CONST not known at this #IF"))
        self.power_on()
        # one before it is known
        self.same_as_slangc("CONST Z = 5;\nCONST A = Z\n#IF Z\nCONST R = 7;\n#ENDIF\n"
                            "MAIN() BEGIN PRINT(A, R, /); END;\n")

    def test_if_inside_an_unfinished_const(self):
        # an operand must follow '+': the #IF is read then, as slangc does
        run = self.compile_run("CONST B = (3)\n#IF B == 3\nCONST C = 4;\n#ENDIF\n"
                               "MAIN() BEGIN PRINT(B, C, /); END;\n")   # slangc: the same error
        self.assertEqual(errors(run)[0], (2, "CONST not known at this #IF"))
        self.power_on()
        self.same_as_slangc("CONST A = 1 +\n#IF 1\n2;\n#ELSE\n5;\n#ENDIF\nMAIN() BEGIN PRINT(A, /); END;\n")

    def test_if_inside_open_parentheses(self):
        self.same_as_slangc("CONST A = (1\n#IF 1\n+ 2);\n#ENDIF\nMAIN() BEGIN PRINT(A, /); END;\n")

    def test_later_const_is_not_seen(self):
        # as slangc: #IF sees only what came before it in the text
        self.same_as_slangc("#IF LATER == 3\nCONST R = 1;\n#ELSE\nCONST R = 2;\n#ENDIF\n"
                            "CONST LATER = 3;\nMAIN() BEGIN PRINT(R, /); END;\n")

    def test_lines_in_skipped_branches(self):
        run = self.compile_run("#IF 0\nnot SLANG at all (\n#ELSE\nMAIN()\nBEGIN\n  X = 1;\nEND;\n#ENDIF\n")
        self.assertEqual(errors(run), [(6, "Undefined name")])


class C9Statements(Language):
    def test_loops(self):
        self.same_as_slangc("""VAR I, J, S;
MAIN()
BEGIN
  I = 0;
  REPEAT I = I + 1; UNTIL I >= 5;
  PRINT(I, " ");
  REPEAT [ I = I - 1; IF I == 2 THEN CONTINUE; PRINT(I); ] UNTIL I == 0;
  PRINT(" ");
  S = 0;
  LOOP [ S = S + 1; IF S == 7 THEN EXIT; ];
  PRINT(S, " ");
  FOR I = 1 TO 10 [ IF I == 3 THEN CONTINUE; IF I == 6 THEN EXIT; PRINT(I); ];
  PRINT(" ", I, " ");
  J = 0;
  WHILE J < 10 [ J = J + 1; IF J AND 1 THEN CONTINUE; PRINT(J); ];
  PRINT(/);
  FOR I = 1 TO 3 [ FOR J = 1 TO 3 [ IF J == 2 THEN EXIT; PRINT(I * 10 + J, " "); ]; ];
  PRINT(/);
  REPEAT ; UNTIL TRUE;
  LOOP EXIT;
END;
""")

    def test_case(self):
        # EXIT / CONTINUE in a branch are the FOR's (a CASE is not a loop,
        # as slangc's main 612d67c on): "Z A A B B B C C C T5"
        self.same_as_slangc("""VAR I;
MAIN()
BEGIN
  FOR I = 0 TO 13 [
    CASE I * 2 OF {
      0: PRINT("Z");
      2, 4: PRINT("A");
      6 TO 10 PRINT("B");
      12, 16 TO 18: PRINT("C");
      14: [ CONTINUE; PRINT("never"); ]
      20 [ PRINT("T"); EXIT; PRINT("never"); ]
      'X' * 0 + 22: PRINT("X");
      OTHERS: PRINT("O");
    };
    PRINT(" ");
  ];
  CASE 5 { 1: PRINT("1"); };
  CASE 5 OF BEGIN 5: PRINT("5"); END;
  PRINT(/);
END;
""")

    def test_case_is_not_a_loop(self):
        self.same_as_slangc("""VAR I, J;
MAIN()
BEGIN
  FOR I = 1 TO 3 [
    FOR J = 1 TO 3 [
      CASE J OF { 2: CONTINUE; 3: EXIT; };
      PRINT(I, J, " ");
    ];
    CASE I OF { 2: CONTINUE; };
    PRINT("/");
  ];
  PRINT(/);
END;
""")

    def test_case_alone_has_no_exit(self):
        for word in ("EXIT", "CONTINUE"):
            with self.subTest(word=word):
                self.power_on()
                run = self.compile_run("MAIN()\nBEGIN\n  CASE 1 OF { 1: %s; };\nEND;\n" % word)
                self.assertEqual(errors(run)[0], (3, "EXIT or CONTINUE outside a loop"))

    def test_exit_levels(self):
        # EXIT(n) leaves n loops (the manual); slangc 0.27 leaves only one
        run = self.compile_run("""VAR I, J, K;
MAIN()
BEGIN
  FOR I = 1 TO 3 [
    FOR J = 1 TO 3 [
      FOR K = 1 TO 3 [ IF K == 2 THEN EXIT(2); PRINT(I, J, K, " "); ];
    ];
  ];
  PRINT(/);
  WHILE 1 [ WHILE 1 [ EXIT(2); ]; PRINT("never"); ];
  PRINT("OUT", /);
END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "111 211 311 \rOUT\r")

    def test_exit_to(self):
        # slangc 0.27 emits JP DONE for the label _LBL_DONE (does not assemble)
        run = self.compile_run("""VAR I;
MAIN()
BEGIN
  FOR I = 9 DOWNTO 0 [ IF I == 4 THEN EXIT TO DONE; PRINT(I); ];
  PRINT("NOT HERE");
DONE:
  PRINT(" ", I, /);
END;
""")
        self.assertEqual(run.text, "98765 4\r")

    def test_continue_in_repeat_tests_until(self):
        # CONTINUE in REPEAT goes to UNTIL (slangc 0.27 goes back to the body)
        run = self.compile_run("""VAR I;
MAIN()
BEGIN
  REPEAT [ CONTINUE; ] UNTIL TRUE;
  I = 0;
  REPEAT [ I++; IF I < 3 THEN CONTINUE; PRINT("X"); ] UNTIL I >= 5;
  PRINT(" ", I, /);
END;
""")
        self.assertEqual(run.text, "XXX 5\r")

    def test_statement_errors(self):
        run = self.compile_run("""MAIN()
BEGIN
  EXIT;
  CONTINUE;
  WHILE 1 [ EXIT(2); ];
  REPEAT PRINT(1);
END;
""")
        self.assertEqual(errors(run), [(3, "EXIT or CONTINUE outside a loop"),
                                       (4, "EXIT or CONTINUE outside a loop"),
                                       (5, "EXIT or CONTINUE outside a loop"),
                                       (7, "UNTIL expected")])
        self.power_on()
        run = self.compile_run("MAIN()\nBEGIN\n  CASE 1 { OTHERS: PRINT(1); 2: PRINT(2); };\nEND;\n")
        self.assertEqual(errors(run)[0], (3, "OTHERS must be the last branch"))


class C10Operators(Language):
    def test_logic_and_conditional(self):
        self.same_as_slangc("""VAR A, B, CNT;
MAIN()
BEGIN
  VAR L;
  A = 5; B = 0; L = 7;
  PRINT(A && B, A && 3, A || B, B || 0, B || L, 0 || 4, 2 && 0, " ");
  CNT = 0;
  L = B && BUMP(); L = A || BUMP(); L = A && BUMP(); L = B || BUMP();
  PRINT(CNT, " ");
  IF A > 1 && L THEN PRINT("Y") ELSE PRINT("N");
  IF B || A < 2 THEN PRINT("Y") ELSE PRINT("N");
  PRINT(/);
END;
BUMP() BEGIN CNT = CNT + 1; RETURN 1; END;
""")

    def test_bit_and_or_signs(self):
        # & and | after a value: AND and OR (comparisons first); & before one:
        # the address; && and || stay the logic ones
        self.same_as_slangc("""VAR A, B, C, J, X;
CONST K = 12 & 10, L = 1 | 2;
MAIN()
BEGIN
  A = 6; B = 3; C = 2; J = 5; X = 0;
  PRINT(A & B, " ", A | B, " ", 1 | 2, " ", 1 | 2 == 0, " ", A & B == C, " ", K, " ", L, " ");
  PRINT(A & 3 | 8, " ", (A | 1) & 5, " ", A && B, " ", A || X, " ", (A & 1) || (B & 0), " ");
  PRINT(&X - &J, " ", A & &X - &X, " ", A & (&X - &J), " ");
  IF (J & $01) == 0 THEN PRINT("E") ELSE PRINT("O");
  IF J & 4 THEN PRINT("Y") ELSE PRINT("N");
  A = A | $100; PRINT(" ", A, /);
END;
""")

    def test_assignments_and_steps(self):
        self.same_as_slangc("""VAR A, B, C, BYTE BB;
MAIN()
BEGIN
  VAR L;
  A = 5; B = 0; L = 7;
  A += 3; B -= 2; L *= 3; A /= 2;
  PRINT(A, " ", B, " ", L, " ");
  A++; PRINT(A, " "); C = ++A; PRINT(A, C, " ");
  L--; PRINT(L, " "); C = --L; PRINT(L, C, " ");
  BB = 255; BB++; PRINT(BB, " "); BB--; PRINT(BB, " ");
  A = 1, B = 2; PRINT(A + B, " ");
  A = B = 9; PRINT(A, B, " ");
  A += B += 1; PRINT(A, " ", B, /);
END;
""")

    def test_signed_operators(self):
        self.same_as_slangc("""VAR A, B;
MAIN()
BEGIN
  PRINT(-7 ./. 2, " ", -7 .MOD. 2, " ", 7 .MOD. -2, " ", -16 .>>. 2, " ", 3 .<<. 2, " ", -3 .*. 4, /);
  PRINT(7 ./. 0, " ", -7 .MOD. 0, " ", 1 .<<. 17, " ", -1 .>>. 20, /);
  A = -7; B = 2;
  PRINT(A ./. B, " ", A .MOD. B, " ", A .>>. B, " ", B .<<. 3, " ", A .*. B, /);
  PRINT(A .<. B, A .>. B, A .<=. B, A .>=. B, A < B, -1 .<. 0, 0 .>=. -1, 5 .<=. 5, /);
END;
""")

    def test_conditional(self):
        # slangc 0.27's ?: pops a value it never pushed: compared by hand
        run = self.compile_run("""VAR A, B, X;
MAIN()
BEGIN
  A = 5; B = 0;
  X = A > 3 ? 10 : 20;
  PRINT(X, " ", B ? 1 : A ? 2 : 3, " ", 1 ? 7 : 8, " ", B ? X++ : 4, " ", X, /);
END;
CONST K = 2 > 1 ? 30 : 40;
""")
        self.assertEqual(run.text, "10 2 7 4 10\r")

    def test_postfix_value(self):
        # v++ is the old value (slangc 0.27 gives the new one)
        run = self.compile_run("""VAR A, C, BYTE BB;
MAIN()
BEGIN
  VAR L;
  A = 4; L = 20; BB = 255;
  C = A++; PRINT(A, " ", C, " "); C = L--; PRINT(L, " ", C, " "); C = BB++; PRINT(BB, " ", C, /);
END;
""")
        self.assertEqual(run.text, "5 4 19 20 0 255\r")

    def test_address_of(self):
        run = self.compile_run("""VAR A, B;
MAIN()
BEGIN
  VAR L;
  PRINT(&B - &A, " ", &A == $D000, " ", &F == F2(), /);
  L = &L; PRINT(L > $D000, /);
END;
F() BEGIN END;
F2() BEGIN RETURN &F; END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "2 1 1\r1\r")


class C11Arrays(Language):
    def test_arrays_and_pointers(self):
        self.same_as_slangc("""VAR P[], BYTE BP[], X, Y;
ARRAY A[5], BYTE B[3], W2[2][3], BYTE B2[1][2];
MAIN()
VAR S;
ARRAY SA[2];
BEGIN
  VAR L, LP[];
  FOR X = 0 TO 5 [ A[X] = X * 10; ];
  PRINT(A[0], A[3], A[5], " ");
  FOR X = 0 TO 3 [ B[X] = X + 250; ];
  PRINT(B[0], " ", B[3], " ");
  FOR X = 0 TO 2 [ FOR Y = 0 TO 3 [ W2[X][Y] = X * 10 + Y; ]; ];
  PRINT(W2[1][2], " ", W2[2][3], " ", W2[0][0], " ");
  P = &A[2]; PRINT(P[0], P[1], " ");
  P[1] = 99; PRINT(A[3], " ");
  BP = &B[1]; PRINT(BP[0], " "); BP[1] = 7; PRINT(B[2], " ");
  A[1] += 5; A[1]++; ++A[1]; --A[2]; PRINT(A[1], " ", A[2], /);
  MEM[$C000] = 12; MEMW[$C002] = 3456;
  PRINT(MEM[$C000], " ", MEMW[$C002], " ", MEM[$C003], " ", SOS[$C000], " ", SOSW[$C002], " ");
  MEM[$C000]++; ++MEMW[$C002]; PRINT(MEM[$C000], " ", MEMW[$C002], " ");
  LP = &A[4]; PRINT(LP[0], LP[1], " ");
  SA[1] = 5; SA[0] = SA[1] * 2; PRINT(SA[0], " ");
  B2[1][2] = 9; B2[0][1] = 300; PRINT(B2[1][2], " ", B2[0][1], " ");
  X = 1; Y = 2; W2[X][Y] = W2[X][Y] + W2[X + 1][Y - 1]; PRINT(W2[1][2], /);
END;
""")

    def test_initial_values(self):
        self.same_as_slangc("""ARRAY INIT[4] = {10, 20, WORD, 30, %, 1000}, BYTE BI[3] = {"AB", 67};
VAR IV = 1234, BYTE IB = 77, IP, PLAIN;
CONST K = 5;
ARRAY KA[K] = {K, BYTE, K * 2, WORD K};
MAIN()
VAR SV = 7;
ARRAY BYTE SB[1] = {8, 9};
BEGIN
  VAR LV = 3;
  PRINT(INIT[0], INIT[1], INIT[2], INIT[3], INIT[4], " ", BI[0], BI[1], BI[2], BI[3], " ");
  PRINT(IV, " ", IB, " ", IP, " ", PLAIN, " ", KA[0], KA[1], KA[5], " ");
  PRINT(SV, SB[0], SB[1], LV, /);
  IV = IV + 1; INIT[0] = 11; PRINT(IV, " ", INIT[0], /);
END;
""")

    def test_unsized_arrays(self):
        # a[] = ...: as many bytes as the values (slangc: no padding, never
        # too many); one value, a string, WORD and %
        self.same_as_slangc("""ARRAY X[] = {1, 2, 3}, BYTE M[] = {65, 66, 0}, ONE[] = {WORD 1234};
ARRAY BYTE S[] = {"HELLO"}, BYTE T[] = {"AB", 67, 0}, MIX[] = {1, WORD 300, %, 400, 5};
ARRAY BYTE SQ[] = [7, 8], BYTE BE[] = BEGIN 9, 10 END, BYTE SIZED[3] = [1, 2];
MAIN()
BEGIN
  PRINT(X[0], X[1], X[2], " ", M[0], M[1], M[2], " ", ONE[0], " ");
  PRINT(S[0], S[4], " ", T[0], T[1], T[2], " ", MIX[0], " ", SQ[1], BE[0], BE[1], SIZED[1], SIZED[3], /);
  PRINT(MEM[&MIX + 1] + 256 * MEM[&MIX + 2], " ", MEMW[&MIX + 3], " ", MEM[&MIX + 5], /);
END;
""")

    def test_unsized_arrays_in_a_function(self):
        # in the code, jumped over (not compared: slangc 0.27's are not set)
        run = self.compile_run("MAIN()\nARRAY BYTE SB[] = {8, 9};\nBEGIN\n  ARRAY LW[] = {WORD 7, 8};\n"
                               "  PRINT(SB[0], SB[1], \" \", LW[0], \" \", MEM[&LW + 2], /);\nEND;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "89 7 8\r")

    def test_unsized_array_sizes(self):
        # each takes its values' bytes only (the next one right after); a[]
        # without values is 2 bytes, as before
        run = self.compile_run("ARRAY BYTE A[] = {1, 2, 3}, BYTE B[] = {\"XY\"}, C[] = {WORD 5}, D[] = {9};\n"
                               "ARRAY P[], Q[];\n"
                               "MAIN() BEGIN PRINT(&B - &A, \" \", &C - &B, \" \", &D - &C, \" \", &Q - &P, /); END;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "3 2 2 2\r")

    def test_pointer_initial_value(self):
        # VAR p[] = address (the manual); slangc 0.27 leaves p at 0
        run = self.compile_run("VAR IP[] = $C000, BYTE BP[] = $C010;\nMAIN() BEGIN BP[1] = 5; "
                               "PRINT(IP, \" \", BP, \" \", MEM[$C011], /); END;\n")
        self.assertEqual(run.text, "49152 49168 5\r")

    def test_two_index_pointer(self):
        # VAR f[][n]: rows of n+1 elements from where f points (not compared:
        # slangc 0.27 reads only the first index of a pointer)
        run = self.compile_run("""ARRAY BYTE BUF[2][15], WORD W[1][3];
VAR BYTE F[][15], G[][3];
MAIN()
BEGIN
  F = &BUF[0][0]; G = &W[0][0];
  F[1][2] = 7; G[1][1] = 1234;
  PRINT(BUF[1][2], " ", MEM[&BUF + 18], " ", W[1][1], " ", F[1], " ", &BUF[1][0], /);
END;
""")
        self.assertTrue(run.compiled, run.screen)
        first, second, third, row, address = run.text.split()
        self.assertEqual((first, second, third, row), ("7", "7", "1234", address))
        sizes = {name: fields[1] for name, fields in run.map["V"].items()}
        self.assertEqual(sizes, {"BUF": 1, "W": 2, "F": 1, "G": 2})      # element sizes

    def test_too_large(self):
        run = self.compile_run("ARRAY BYTE A[255][255];\nARRAY B[40000], C[40000];\nARRAY D[65535];\n"
                               "MAIN() BEGIN END;\n")
        self.assertEqual(errors(run), [(1, "Array too large"), (2, "Array too large"), (3, "Array too large")])

    def test_prefix_on_memory_with_a_variable_address(self):
        run = self.compile_run("""VAR P;
MAIN()
BEGIN
  P = $C000; MEM[$C000] = 5; MEMW[$C002] = 9;
  ++MEM[P]; --MEMW[P + 2];
  PRINT(P, " ", MEM[$C000], " ", MEMW[$C002], " ", &MEM[P + 1] - P, /);
END;
""")
        self.assertEqual(run.text, "49152 6 8 1\r")

    def test_local_initializer_without_semicolon(self):
        run = self.compile_run("MAIN()\nBEGIN\n  VAR X = 1 VAR Y;\n  Y = 2;\n  PRINT(X, Y, /);\nEND;\n")
        self.assertEqual(run.text, "12\r")

    def test_globals_without_semicolons(self):
        run = self.compile_run("VAR X = 1\nARRAY A[3]\nARRAY BYTE B[1] = {7, 8}\nVAR P[] = $C000, Q:$C100\n"
                               "MAIN() BEGIN A[1] = 5; Q = 9; PRINT(X, A[1], B[1], \" \", P, \" \", MEMW[$C100], /); END;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "158 49152 9\r")

    def test_no_initial_value_at_an_address(self):
        # WORK is cleared at start and the code may be there: refused
        # (slangc sets such values when the program starts)
        run = self.compile_run("VAR X:$D080 = 7;\nARRAY BYTE A[1]:$C000 = {1, 2};\nMAIN() BEGIN END;\n")
        self.assertEqual(errors(run), [(1, "No initial value with a ':' address"),
                                       (2, "No initial value with a ':' address")])

    def test_locals_after_subscripts_and_statements(self):
        # the prescan counts the locals: a[i] and statements before them
        run = self.compile_run("""ARRAY B[3];
MAIN()
BEGIN
  ARRAY A[1];
  VAR X;
  X = 7; A[0] = X; B[1] = 2;
  VAR Y;
  Y = B[1];
  PRINT(0);
  WORD Z;
  BYTE W;
  Z = A[0] + Y; W = 300;
  PRINT(A[0], X, Y, Z, " ", W, /);
END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "07729 300\r")

    def test_pointer_parameters(self):
        self.same_as_slangc("""ARRAY BYTE B[3], W[2];
MAIN()
BEGIN
  B[0] = 1; B[1] = 2; B[2] = 3; B[3] = 4; W[0] = 1000; W[1] = 2000; W[2] = 3000;
  PRINT(SUMB(B, 4), " ", SUMW(W, 3), " ", LOCALS(), /);
END;
SUMB(BYTE P[], N) BEGIN VAR S, K; S = 0; FOR K = 0 TO N - 1 [ S = S + P[K]; ]; RETURN S; END;
SUMW(WORD P[], N) BEGIN VAR S, K; S = 0; FOR K = 0 TO N - 1 [ S = S + P[K]; ]; RETURN S; END;
LOCALS()
BEGIN
  ARRAY BYTE X[2], WORD Y[3];
  VAR A;
  A = 5; X[1] = 6; Y[3] = 7;
  RETURN A + X[1] + Y[3];
END;
""")

    def test_typed_locals_right_after_array(self):
        # the ARRAY "not counted" state ends with the ARRAY: in this function
        # and in the next one
        run = self.compile_run("""MAIN()
BEGIN
  ARRAY A[1];
  WORD X;
  BYTE Y;
  X = 7; Y = 1; A[1] = X + Y;
  PRINT(X, Y, A[1], " ", NEXT2(), /);
END;
LAST() BEGIN ARRAY Q[1]; Q[0] = 1; RETURN Q[0]; END;
NEXT2() BEGIN WORD Z; Z = 5; RETURN Z + LAST(); END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "718 6\r")

    def test_declaration_before_a_bracket_close(self):
        # the ';' is optional: the body may close right after a declaration
        run = self.compile_run("MAIN() [ VAR X ]\nF() [ VAR P[] ]\nG() BEGIN VAR Y = 1 END;\n")
        self.assertTrue(run.compiled, run.screen)

    def test_no_runtime_address_in_a_constant(self):
        run = self.compile_run("MAIN()\nBEGIN\n  VAR X;\n  CONST K = &X;\n  PRINT(K, /);\nEND;\n")
        self.assertEqual(errors(run), [(4, "Constant expression expected")])

    def test_bang_is_byte(self):
        # '!' is BYTE wherever a type may stand, as in slangc
        self.same_as_slangc("""VAR !V1, !V2, W;
ARRAY !B[3] = {1, !, 2, 3};
F:!(!P, Q) BEGIN VAR !L; L = P + Q; RETURN L; END;
MAIN()
BEGIN
  VAR !X;
  V1 = 300; V2 = 7; W = 300; X = 258; B[1] = 260;
  PRINT(V1, " ", V2, " ", W, " ", X, " ", B[0], B[1], B[2], " ", F(250, 10), " ", !("A"), /);
  PRINT(&V2 - &V1, " ", &W - &V2, /);
END;
""")

    def test_const_lists(self):
        # CONST NAME = [list] (a CODE list): NAME a word array at
        # the bytes; a function before it uses it too (slangc: a label)
        self.same_as_slangc("""VAR X;
F() BEGIN RETURN MEM[T + 1] + T[2] * 1000; END;
CONST T = [1, 2, WORD 300, "AB"], U = 5, W = {WORD 7, 8, 9}, B = BEGIN 4, % 513 END;
MAIN()
BEGIN
  X = T;
  PRINT(F(), " ", MEM[T], " ", T[1], " ", MEM[T + 5], " ", U, " ", W[0], " ", MEM[W + 2], " ");
  PRINT(MEM[B], " ", MEMW[B + 1], " ", X - T, " ", G(), /);
END;
G() BEGIN RETURN MEM[&T[1]] + MEM[W + 3]; END;
""")

    def test_const_list_in_asm(self):
        # #ASM before the list (a fixup waits for it: with an offset too)
        # and after it
        self.same_as_slangc("""VAR R, S;
MAIN()
BEGIN
#ASM
 LD HL,_V_TABLE+1
 LD A,(HL)
 LD (_V_R),A
#END
  PRINT(R, " ", F(), /);
END;
CONST TABLE = [1, 2, 3];
F()
BEGIN
#ASM
 LD HL,_V_TABLE+2
 LD L,(HL)
 LD H,0
 LD (_V_S),HL
#END
  RETURN S;
END;
""")

    def test_const_list_in_asm_data(self):
        # DW _V_x (and + n) before the list and after it
        run = self.compile_run("""VAR R;
MAIN()
BEGIN
  R = MEMW[PTR];
  PRINT(MEM[R + 1], " ", MEM[MEMW[PTR2] + 2], " ", MEM[MEMW[PTR + 2]], " ", MEM[MEMW[PTR2 + 2]], /);
END;
#ASM
PTR: DW _V_TABLE, _V_TABLE+2
#END
CONST TABLE = [1, 2, 3];
#ASM
PTR2: DW _V_TABLE, _V_TABLE+1
#END
""")
        self.assertEqual(run.text, "2 3 3 2\r", run.screen)

    def test_function_statics_with_each_list(self):
        # the prescan reads past a function's static
        # list in any of its forms: the body's locals are counted
        run = self.compile_run("""MAIN()
ARRAY BYTE A[] = {1, 2};
ARRAY BYTE B[] = [3, 4];
ARRAY BYTE C[] = BEGIN 5, 6 END;
BEGIN
  VAR X, Y, Z;
  X = A[1]; Y = B[1]; Z = C[1];
  PRINT(X, Y, Z, " ", F(), /);
END;
F()
ARRAY BYTE D[] = [7, 8];
BEGIN
  VAR P, Q;
  P = D[0]; Q = D[1];
  RETURN P * 10 + Q;
END;
""")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "246 78\r")

    def test_typed_items_are_no_locals(self):
        # WORD / BYTE in a function's initial-value list are
        # not local declarations: 130 WORD items (260 bytes if counted)
        items = ",\n    ".join([", ".join(["WORD K"] * 10)] * 13)
        run = self.compile_run("CONST K = 7;\nMAIN()\nBEGIN\n  VAR X;\n"
                               f"  ARRAY A[] = [{items}];\n  ARRAY B[] = {{{items}}};\n"
                               f"  ARRAY C[] = BEGIN {items} END;\n  VAR Y;\n"
                               "  X = A[129]; Y = B[0] + C[1];\n  PRINT(X, \" \", Y, /);\nEND;\n")
        self.assertTrue(run.compiled, run.screen)
        self.assertEqual(run.text, "7 14\r")

    def test_list_close_matches_its_open(self):
        run = self.compile_run("ARRAY BYTE A[1] = {1, 2];\nCONST T = [1, 2};\nARRAY BYTE B[] = BEGIN 1 };\n"
                               "MAIN() BEGIN END;\n")
        self.assertEqual([line for line, _ in errors(run)][:3], [1, 2, 3], run.screen)
        self.assertEqual(errors(run)[0], (1, "END expected"))

    def test_const_list_in_an_if(self):
        # not known to #IF (slangc's preprocessor skips the list): false
        self.same_as_slangc("CONST X = [1];\n#IF X\nCONST Y = 1;\n#ELSE\nCONST Y = 2;\n#ENDIF\n"
                            "MAIN() BEGIN PRINT(Y, /); END;\n")

    def test_const_list_not_in_a_const(self):
        # its address is known at the link only: not in another CONST (as
        # a VAR's; slangc takes X + 1 as a label's)
        run = self.compile_run("CONST X = {1, 2}, V = 2;\nCONST K = X + 1;\nCONST L = &X;\nMAIN() BEGIN END;\n")
        self.assertEqual(errors(run), [(2, "CONST depends on itself or is undefined"),
                                       (3, "CONST depends on itself or is undefined")])

    def test_const_list_not_in_a_function(self):
        # (the list is read to its close: the rest goes on; as slangc)
        run = self.compile_run("CONST X = {1, 2}, V = 2;\nMAIN()\nBEGIN\n  CONST Y = [3];\n  PRINT(V, /);\n"
                               "END;\nCONST Z = {4\n")
        self.assertEqual(errors(run), [(4, "Not supported yet"), (7, "END expected")])

    def test_declaration_errors(self):
        run = self.compile_run("ARRAY A[1] = {1, 2, 3, 4, 5};\nVAR V[3];\nMAIN() BEGIN END;\n")
        self.assertEqual(errors(run), [(1, "More initial values than elements"), (2, "Syntax error")])

    def test_target_index_counted_once(self):
        # ++ -- and += -= with a side effect in the target's index: the
        # target's address is worked out once (slangc refuses these forms
        # since it would work it out twice: docs/language-diff.md)
        run = self.compile_run("""ARRAY T[3];
VAR I, N;
G() BEGIN N++; RETURN 0; END;
MAIN()
BEGIN
  I = 0; T[0] = 10; T[1] = 20; T[I++]++; PRINT(I, " ", T[0], " ", T[1], /);
  I = 0; T[0] = 10; T[1] = 20; T[I++] += 1; PRINT(I, " ", T[0], " ", T[1], /);
  I = 0; T[0] = 10; T[1] = 20; T[I] += (I = I + 1); PRINT(I, " ", T[0], " ", T[1], /);
  N = 0; T[0] = 10; T[G()] -= 3; PRINT(N, " ", T[0], /);
  I = 0; T[0] = 10; T[1] = 20; ++T[I++]; PRINT(I, " ", T[0], " ", T[1], /);
END;
""")
        self.assertEqual(run.text, "1 11 20\r1 11 20\r1 11 20\r1 7\r1 11 20\r", run.screen)


class C12Calls(Language):
    def test_runtime_functions(self):
        self.same_as_slangc("""ARRAY BYTE BUF[7];
MAIN()
BEGIN
  PRINT(ABS(-5), " ", ABS(7), " ", SGN(-3), SGN(0), SGN(9), " ", SEX($80), " ", SEX($7F), /);
  PRINT(BIT(5, 0), BIT(5, 1), " ", SET(0, 3), " ", RESET(15, 0), /);
  VTOS(1234, BUF); PRINT(MSX$(BUF), /);
END;
""")

    def test_machine_and_code(self):
        self.same_as_slangc("""MACHINE ADD2(2):$C100, NOP0:$C104, TWICE(1):$C108;
VAR X;
ADD3(3) [ CODE($19, $09); ]
MAIN()
BEGIN
  MEM[$C100] = $19; MEM[$C101] = $C9; MEM[$C104] = $C9;
  MEM[$C108] = $29; MEM[$C109] = $C9;
  PRINT(ADD2(5, 6), " ", ADD3(1, 2, 3), " ", TWICE(21), " ");
  NOP0();
  X = CODE( [5], $23);
  PRINT(X, " ", CODE( [7], WORD, $2323), /);
END;
""")

    def test_machine_definition_form(self):
        # NAME:address(n): slangc 0.27 reads address(n) as a call
        run = self.compile_run("""TWICE:$C108(1);
MAIN()
BEGIN
  MEM[$C108] = $29; MEM[$C109] = $C9;
  PRINT(TWICE(21), " ", CODE([5], $23), /);
END;
""")
        self.assertEqual(run.text, "42 6\r")

    def test_print_formats(self):
        source = """VAR V;
MAIN()
BEGIN
  V = -5;
  PRINT(FORM$(42, 5), "|", DECI$(7), "|", %(V), "|", PN$(-3), "|", HEX2$(255), "|", HEX4$(4660), /);
  PRINT(MSX$("ABC"), "|", !("DEF"), "|", CHR$('A'), "|", CR$(1), "|", /);
END;
"""
        # CHR$ prints no 0 byte (slang #272; lib/zxn_ide.asm replaced PCHR before it)
        self.assertIn("|A|", self.same_as_slangc(source).text)

    def test_file_functions(self):
        # the zxn FOPEN/FREAD/FWRITE/FSEEK did EXX before RST 8 (no mode,
        # count or offset) until slang #273
        run = self.same_as_slangc(FILES_SOURCE + "  PRINT(C1, \" \", C2, \" \", C3, \" \", W, \" \", X, /);\nEND;\n")
        self.assertEqual(run.text, "1 0 0 17732 7\r")
        self.assertEqual((self.root / "R.DAT").read_bytes(), b"ABCDEF")

    def test_formats_through_pstr(self):
        # STR$ SPC$ TAB$ end in the runtime's PSTR, whose count (DE) the zxn
        # PRT overwrote until slang's main (they did not end); now it keeps DE
        run = self.same_as_slangc('MAIN() BEGIN PRINT("[", STR$(42, 5), "|", SPC$(3), "|", TAB$(12), "]", /); END;\n')
        self.assertEqual(run.text, "[*****|   |            ]\r")

    def test_register_variables_and_offset(self):
        self.same_as_slangc("""OFFSET $100;
VAR G;
MAIN()
BEGIN
  ^HL = 5; ^DE = 6; ^BC = ^HL + ^DE;
  ^AF = $1234; ^CARRY = 0;
  PRINT(^BC, " ", ^HL, " ", ^A, " ", ^CY, " ", ^ZERO, /);
  ^HL++; ^SP += 2; PRINT(^HL, " ", ^SP, /);
END;
""")

    def test_a_is_a_alone(self):
        # _AF is F, A and 0 (slang #317): ^A does not take in ^CARRY's byte,
        # writing ^A leaves ^CARRY, and GETREG puts the 0 back (a value over
        # 255 written to ^A left its high byte); before it: 274 1 / 22136 86 /
        # 86 after GETREG
        run = self.same_as_slangc("""MAIN()
BEGIN
  ^AF = $1234; ^CARRY = 1;
  PRINT(^A, " ", ^CARRY, /);
  ^A = $5678;
  PRINT(^A, " ", ^CARRY, " ", ^AF, /);
  GETREG();
  PRINT(^A / 256, /);
END;
""")
        self.assertEqual(run.text, "18 1\r22136 1 30772\r0\r")

    def test_call_errors(self):
        run = self.compile_run("MACHINE M(2):$C100, N;\nMAIN()\nBEGIN\n  M(1);\n  NOSUCH(1);\nEND;\n")
        # (N with no address: declared, its body later)
        self.assertEqual(errors(run), [(4, "Wrong number of arguments"), (5, "Undefined name")])


class AtCaretNames(Language):
    """@ and ^ are name characters (slangc's Lexer): @F, B@D,
    A^B; ^HL stays the register variable."""

    def test_same_as_slangc(self):
        run = self.same_as_slangc("""VAR @C, B@D, Q^R;
@F(X) BEGIN RETURN X + 1; END;
MAIN()
BEGIN
  B@D = 3; @C = @F(B@D); Q^R = @C * 2;
  ^HL = 5;
  PRINT(B@D, " ", @C, " ", Q^R, /);
END;
""")
        self.assertEqual(run.text, "3 4 8\r")

    def test_arrays_after_at_and_caret(self):
        # '[' right after a name ending in @ or ^ is an index
        run = self.same_as_slangc("""ARRAY A@[3];
MAIN()
BEGIN
  A@[2] = 7;
  PRINT(A@[2], /);
END;
""")
        self.assertEqual(run.text, "7\r")

    def test_arrays_after_caret(self):
        run = self.compile_run("""ARRAY B^[2][1];
MAIN()
BEGIN
  B^[1][1] = 9;
  PRINT(B^[1][1], /);
END;
""")                                        # (slangc's label B. does not assemble)
        self.assertEqual(run.text, "9\r")


class ConstAsm(Language):
    """CONST ASM name = value (CHIPLIB.LIB): an ordinary CONST in
    the IDE (its #ASM reads CONST names anyway)."""

    def test_same_as_slangc(self):
        run = self.same_as_slangc("""CONST ASM WD = 4, ASM HT = WD + 2;
CONST K = 3, ASM J = 9;
#ASM
GETW: LD HL,WD*10+HT+J
 RET
#END
MACHINE GETWH(0): GETW;
MAIN()
BEGIN
  PRINT(WD, " ", HT, " ", K, " ", GETWH(), /);
#IF WD == 4
  PRINT("FOUR", /);
#ENDIF
#IF K == 3
  PRINT("THREE", /);
#ENDIF
END;
""")
        # slangc's #IF does not see a CONST ASM (a name not known: 0)
        self.assertEqual(run.text, "4 6 3 55\rTHREE\r")

    def test_in_a_function(self):
        run = self.compile_run("MAIN()\nBEGIN\n  CONST ASM X = 1;\n  PRINT(1);\nEND;\n")
        self.assertEqual(errors(run), [(3, "CONST ASM: a value, and only outside functions")])

    def test_not_a_list(self):
        run = self.compile_run("CONST ASM L = [1, 2];\nMAIN() BEGIN END;\n")
        self.assertEqual(errors(run), [(1, "CONST ASM: a value, and only outside functions")])


if __name__ == "__main__":
    unittest.main()
