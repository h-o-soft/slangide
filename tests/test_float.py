"""FLOAT (docs/float.md, tests F1-F10 and C2b's FLOAT part).

What slangc (net8, main 0aeeaf7) computes right is compared with it
(same_as_slangc); where slangc is wrong (docs/language-diff.md, "FLOAT")
the expected value is written here. A FLOAT's bytes are printed as
MEMW[&F] and MEM[&F+2] (L H, A) so that both compilers show them.
"""
import random
import unittest
from decimal import Decimal

from harness import setup
from test_compiler import STEPS, errors
from test_language import Language


def setUpModule():
    setup()


def program(body, decl="VAR FLOAT F, FLOAT G, W, I;\nARRAY FLOAT FA[2];\n", extra=""):
    return decl + "MAIN()\nBEGIN\n" + body + "\nEND;\n" + extra


def bytes_of(var="F"):
    return f'PRINT(MEMW[&{var}], " ", MEM[&{var}+2], /);'


class Float(Language):
    def compiled(self, source):
        run = self.compile_run(source)
        self.assertTrue(run.compiled, run.screen)
        return run

    def refused(self, source, line, message):
        run = self.compile_run(source)
        self.assertFalse(run.compiled)
        self.assertEqual(errors(run)[0], (line, message))
        return run


class F1Arithmetic(Float):
    def test_operations_and_conversions(self):
        self.same_as_slangc(program(
            'F = 1.23; G = F * 2.0 + 1.0; PRINT(FL$(G), " ", FL$(F / 3.0), " ", FL$(F - 2.5), /);'
            ' W = G; PRINT(W, " ", F < G, " ", F == 1.23, /); I = 7; F = I; PRINT(FL$(F), /);'
            ' F = -2.7; W = F; I = FTOI(F); PRINT(W, " ", I, " ", FL$(-F), /);'))

    def test_comparisons(self):
        self.same_as_slangc(program(
            'F = 2.5; W = 2; PRINT(F > W, F < W, F >= 2.5, F <= 2.5, F == 2.5, F <> 2.5, F != 1, /);'
            ' PRINT(W < F, W > F, 3 >= F, 1.0 < 1.0000001, 1.0000001 > 1.0, /);'))

    def test_signed_integers_and_saturation(self):
        # integers go through i16tof24 (signed, as slangc); FTOI saturates
        self.same_as_slangc(program(
            'W = 40000; F = W; PRINT(FL$(F), " "); W = -5; F = W; PRINT(FL$(F), " ");'
            ' F = 40000.0; W = F; PRINT(W, " "); F = -40000.0; W = F; PRINT(W, " ");'
            ' F = 0.5; W = F; PRINT(W, " "); F = -0.5; W = F; PRINT(W, /);'))

    def test_elements(self):
        self.same_as_slangc(program(
            'FA[0] = 2.5; FA[1] = FA[0] * 2.0; I = 1; G = I + FA[0]; PRINT(FL$(G), " ", FL$(FA[I]), " ",'
            ' FL$(FA[0] * FA[1]), /); FA[I] = 7; PRINT(FL$(FA[1]), " ", &FA[1] - &FA[0], /);'))

    def test_negative_integer_on_the_left(self):
        # i16tof24 of a negative left must keep the right in CDE
        self.same_as_slangc(program(
            'I = -1; G = 2.5; PRINT(FL$(I + G), " ", FL$(I * G), " ", I < G, " ", I > G, " ");'
            ' W = -300; PRINT(FL$(W - G), " ", FL$(W / G), " ", W == G, /);'))

    def test_wide_range(self):
        self.same_as_slangc(program(
            'F = 1000000.0; G = 0.000001; PRINT(FL$(F * G), " ", FL$(F + G), " ", FL$(F / G), " ",'
            ' FL$(G - F), /);'))

    def test_what_slangc_gets_wrong(self):
        # each is wrong in slangc (docs/language-diff.md); here as the manual
        run = self.compiled(program(
            'F = 1.5; F += 1.0; F *= 2.0; F -= 0.5; F /= 2.0; PRINT(FL$(F), " ");'
            ' PRINT(FL$(5), " "); F = 1.0; G = 2.0; W = F < G; PRINT(W, " ");'
            ' I = 1; G = I + TWO(); PRINT(FL$(G), /);', extra="TWO:FLOAT() BEGIN RETURN 2.5; END;\n"))
        self.assertEqual(run.text, "2.25 5 1 3.5\r")


class F2Folding(Float):
    CASES = [("1.5", "+", "2.25", True), ("3.0", "*", "0.5", True), ("1.0", "/", "4.0", True),
             ("2.0", "*", "3.0", True), ("1099511627776.0", "*", "0.0009765625", True),
             ("1.5", "-", "2.25", True), ("5", "/", "2.0", True), ("-3.0", "*", "0.75", True),
             ("0.0", "*", "5.5", True), ("100.0", "-", "100.0", True), ("65536.0", "+", "1.0", True),
             ("1.0", "/", "3.0", False), ("0.1", "+", "0.2", False), ("7.0", "/", "0.0", False),
             ("1099511627776.0", "*", "1099511627776.0", False), ("131072.0", "+", "1.0", False),
             ("0.0000000001", "*", "0.0000000001", False)]
    NAMES = {"+": "F24ADD", "-": "F24SUB", "*": "F24MUL", "/": "F24DIV"}

    def test_exact_results_are_folded(self):
        for a, op, b, folded in self.CASES:
            with self.subTest(f"{a} {op} {b}"):
                run = self.compiled(program(f"F = {a} {op} {b}; " + bytes_of(), decl="VAR FLOAT F;\n"))
                self.assertEqual(self.NAMES[op] not in run.map["P"], folded)
                self.power_on()

    def test_folded_as_slangc_and_as_the_runtime(self):
        body = "".join(f"F = {a} {op} {b}; A = {a}; B = {b}; G = A {op} B; {bytes_of('F')} {bytes_of('G')}\n"
                       for a, op, b, _ in self.CASES)
        run = self.same_as_slangc(program(body, decl="VAR FLOAT F, FLOAT G, FLOAT A, FLOAT B;\n"))
        lines = run.text.split("\r")
        for k in range(len(self.CASES)):
            self.assertEqual(lines[2 * k], lines[2 * k + 1], self.CASES[k])


class F3Functions(Float):
    def test_parameters_and_results(self):
        self.same_as_slangc(program(
            'PRINT(FL$(HALF(3)), " ", FL$(HALF(2.5)), " ", FL$(LOC(3)), " ", FL$(MIX(1, 2.5, 3)), /);',
            extra="HALF:FLOAT(FLOAT X) BEGIN RETURN X / 2.0; END;\n"
                  "LOC:FLOAT(W) VAR FLOAT A, FLOAT B; BEGIN A = W; B = A * A; RETURN B - 0.5; END;\n"
                  "MIX:FLOAT(W, FLOAT X, V) BEGIN RETURN X * W + V; END;\n"))

    def test_forward_call_with_mixed_parameters(self):
        # C2b: called before its definition; WORD, FLOAT, FLOAT p[] (an
        # address, a word) and FLOAT: each in its place, p[] written through
        self.same_as_slangc(program(
            'FA[1] = 1.0; G = PUT(2, 0.5, FA, 0.25); PRINT(FL$(FA[1]), " ", FL$(G), /);',
            extra="PUT:FLOAT(W, FLOAT X, FLOAT P[], FLOAT Y) BEGIN P[1] = X * W + Y; RETURN P[1] + 1.0; END;\n"))

    def test_static_and_local(self):
        self.same_as_slangc(program(
            'PRINT(FL$(ACC(1.5)), " ", FL$(ACC(2)), /);',
            extra="ACC:FLOAT(FLOAT X) VAR FLOAT S; BEGIN VAR FLOAT T; T = X * 2.0; S = S + T; RETURN S; END;\n"))

    def test_refused(self):
        self.refused(program("W = TW(2.5);", extra="TW(W) BEGIN RETURN W; END;\n"),
                     5, "Cannot pass FLOAT value to non-FLOAT parameter")
        self.power_on()
        self.refused(program("W = TW();", extra="TW() BEGIN RETURN 2.5; END;\n"),
                     7, "Cannot return FLOAT from non-FLOAT function")
        self.power_on()
        self.refused(program("W = TW(1.5);", extra="TW(FLOAT P[]) BEGIN RETURN 0; END;\n"),
                     5, "Cannot pass FLOAT value to non-FLOAT parameter")
        self.power_on()
        self.refused(program("G = H(1);", extra="H:FLOAT(FLOAT X, FLOAT Y) BEGIN RETURN X; END;\n"),
                     5, "Wrong number of arguments")

    def test_parameter_bytes(self):
        # the caller stores the arguments from IY+70H with 8-bit
        # offsets: 16 bytes at most (5 FLOATs; 4 FLOATs and 2 words). slangc
        # writes IY+80H on (IY-128) for the sixth FLOAT
        self.refused(program("G = S6(1.0, 2.0, 3.0, 4.0, 5.0, 6.0);",
                             extra="S6:FLOAT(FLOAT A, FLOAT B, FLOAT C, FLOAT D, FLOAT E, FLOAT G)\n"
                                   "BEGIN RETURN A; END;\n"),
                     7, "Parameters take more than 16 bytes")
        self.power_on()
        self.refused(program("W = M8(1, 2, 3, 4, 5, 6, 7, 8.0);",
                             extra="M8(A, B, C, D, E, G, H, FLOAT X) BEGIN RETURN A; END;\n"),
                     7, "Parameters take more than 16 bytes")
        self.power_on()
        self.same_as_slangc(program(
            "PRINT(FL$(S5(1, 2, 3, 4.5, 5)), \" \", FL$(S6(1.5, 2, 3, 4, 7, 9)), /);",
            extra="S5:FLOAT(FLOAT A, FLOAT B, FLOAT C, FLOAT D, FLOAT E) BEGIN RETURN A + B * C - D / E; END;\n"
                  "S6:FLOAT(FLOAT A, FLOAT B, FLOAT C, FLOAT D, W, V) BEGIN RETURN A + B + C + D + W * V; END;\n"))


def literal_program(literals):
    return program("".join(f"F = {lit}; {bytes_of()}\n" for lit in literals), decl="VAR FLOAT F;\n")


class F4Literals(Float):
    # docs/float.md's examples and the edges, all 15 significant digits or fewer
    EDGES = ["1.0", "1.5", "0.1", "-0.1", "3.14159", "65535.0", "0.000001", "0.0", "-0.0",
             "65536.5", "131073.0", "1.99999", "255.99", "65535.99", "9223372036854775807.0",
             "18446744073709551615.0", "18446744073709551616.0", "36893488147419103232.0",
             "0.00000000000000000021684", "0.00000000000000000010842", "0.000000000000000000108",
             "0.00000000000000000005", "123.456", "-123.456", "32767.5", "0.333333333333333"]

    def test_edges_as_slangc(self):
        self.same_as_slangc(literal_program(self.EDGES))

    # 1,000 random constants of up to 15 significant digits, 250 a program
    # (one slangc run a test: it does not come back to the IDE)
    def random_batch(self, k):
        rng = random.Random(6)
        literals = []
        while len(literals) < 1000:
            digits = str(rng.randrange(1, 10 ** rng.randint(1, 15)))
            text = f"{Decimal(digits).scaleb(-rng.randint(0, 30)):f}"
            literals.append(text if "." in text else text + ".0")
        self.same_as_slangc(literal_program(literals[250 * k:250 * k + 250]))

    def test_random_constants_1(self):
        self.random_batch(0)

    def test_random_constants_2(self):
        self.random_batch(1)

    def test_random_constants_3(self):
        self.random_batch(2)

    def test_random_constants_4(self):
        self.random_batch(3)


class F5Warnings(Float):
    WARNING = "Warning: FLOAT constant with 16 or more digits"

    def compile_screen(self, source):
        """The compiler's screen when the image is ready (the run hides it)."""
        (self.root / "SOURCE.SL").write_bytes(source.encode("latin-1"))
        self.boot()
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.m.nx_break_also(self.k("K_KEY_IDLE"))
        self.assertEqual(self.run_to(self.k("K_RUNIMAGE"), STEPS), 3)
        self.m.nx_break_also(65536)
        return self.text()

    def test_long_constants_warn(self):
        # 17 digits: exact here (rounded down), slangc goes through a double
        # (the half 1 + 2^-17) and rounds up
        self.assertIn(self.WARNING, self.compile_screen(literal_program(["1.0000076293945312"])))
        self.power_on()
        run = self.compiled(literal_program(["1.0000076293945312"]))
        self.assertEqual(run.text, "0 63\r")
        self.power_on()
        self.assertEqual(self.slangc_run(literal_program(["1.0000076293945312"])), b"1 63\r")

    def test_long_but_exact_in_a_double(self):
        run = self.same_as_slangc(literal_program(["1.99999237060546875", "1.00000762939453125"]))
        self.assertEqual(run.text, "0 64\r1 63\r")

    def test_short_constants_do_not_warn(self):
        self.assertNotIn(self.WARNING, self.compile_screen(literal_program(["0.333333333333333"])))

    def test_forms_that_are_not_floats(self):
        self.refused(program("W = .5;"), 5, "Expression expected")
        self.power_on()
        self.refused(program("W = 1.;"), 5, "Expression expected")
        self.power_on()
        self.refused(program("F = 1.5E3;"), 5, "Undefined name")      # 1.5, then E3
        self.power_on()
        self.refused(program("F = 1." + "1" * 40 + ";"), 5, "Bad number")


class F6Refused(Float):
    def test_integer_only_places(self):
        for body in ("G = F MOD 2.0;", "G = F AND 1;", "W = F << 1;", "W = NOT F;", "W = HIGH F;",
                     "F++;", "--F;", "FA[0]++;", "IF F THEN W = 1;", "WHILE F [ ];", "W = F ? 1 : 2;",
                     "W = F && 1;", "W = W || F;", "FOR F = 1 TO 2 [ ];", "W = FA[F];", "PRINT(F);",
                     "CASE F OF { 1: W = 1; }", "W = F .<. 1.0;", "MEMW[F] = 1;"):
            with self.subTest(body):
                self.refused(program("F = 1.0; " + body), 5, "FLOAT cannot be used here")
                self.power_on()

    def test_integer_only_constants(self):
        self.refused("CONST Y = 1.5;\nARRAY A[Y];\nMAIN() BEGIN END;\n", 2, "FLOAT cannot be used here")
        self.power_on()
        self.refused("CONST Y = 1.5;\n#IF Y\nVAR W;\n#ENDIF\nMAIN() BEGIN END;\n", 2, "FLOAT cannot be used here")

    def test_integers_after_a_float(self):
        # & right after a FLOAT statement is an integer
        # (a local's address is code; a global's is a constant)
        run = self.compiled(program("VAR L, M; F = 1.0; PRINT(&M - &L, /); G = 2.0; PRINT(&FA[2] - &FA[0], /);"))
        self.assertEqual(run.text, "2\r6\r")

    def test_constant_conditional(self):
        # ?: between constants takes integers only
        for source, line in (("CONST K = 1.0 ? 7 : 9;\nMAIN() BEGIN END;\n", 1),
                             ("CONST X = 1 ? 1.5 : 0;\nMAIN() BEGIN END;\n", 1),
                             ("#IF 1.0 ? 1 : 0\nVAR W;\n#ENDIF\nMAIN() BEGIN END;\n", 1),
                             # && || decided by the left check the right too
                             ("CONST K = 1 || 1.5;\nMAIN() BEGIN END;\n", 1),
                             ("CONST K = 0 && 1.5;\nMAIN() BEGIN END;\n", 1),
                             ("#IF 0 && 1.5\nVAR W;\n#ENDIF\nMAIN() BEGIN END;\n", 1),
                             ("#IF 1 || 1.5\nVAR W;\n#ENDIF\nMAIN() BEGIN END;\n", 1),
                             # FLOAT operators in #IF
                             ("#IF 1.5 AND 0\nVAR W;\n#ENDIF\nMAIN() BEGIN END;\n", 1),
                             ("#IF 1.5 + 0\nVAR W;\n#ENDIF\nMAIN() BEGIN END;\n", 1),
                             ("#IF 0 + 1.5 > 1\nVAR W;\n#ENDIF\nMAIN() BEGIN END;\n", 1),
                             ("VAR FLOAT F;\nMAIN() BEGIN VAR W; W = 1 || F; END;\n", 2),
                             ("VAR FLOAT F;\nMAIN() BEGIN VAR W; W = 0 && F; END;\n", 2)):
            with self.subTest(source):
                run = self.refused(source, line, "FLOAT cannot be used here")
                self.assertEqual(len(errors(run)), 1)
                self.power_on()

    def test_assignments_convert(self):
        # to an integer place: FTOI; MEM[] too (slangc stores no conversion)
        run = self.compiled(program("F = 2.7; W = F; FA[0] = 3; MEM[$D100] = F; I = FA[0];"
                                    " PRINT(W, \" \", MEM[$D100], \" \", I, /);"))
        self.assertEqual(run.text, "2 2 3\r")


class F7Const(Float):
    def test_constants(self):
        # CONST X = 2.0 is the integer 2 (as slangc); 1.5 a FLOAT CONST
        self.same_as_slangc(
            "CONST X = 2.0, Y = 1.5, Z = -0.5, N = -2.0;\nARRAY A[X];\nVAR FLOAT F;\nMAIN()\nBEGIN\n"
            "  F = Y; PRINT(X, \" \", FL$(F), \" \", FL$(Z), \" \", N, \" \", FL$(Y * 2.0), \" \", A[2], /);\nEND;\n")

    def test_local_constant(self):
        self.same_as_slangc("VAR FLOAT F;\nMAIN()\nBEGIN\n  CONST H = 0.25;\n  F = H * 4.0; PRINT(FL$(F), /);\nEND;\n")

    def test_followed_by_a_directive(self):
        # a FLOAT CONST right before #IF (no ';') stays a FLOAT
        run = self.compiled("CONST X = 1.5\n#IF 1\nCONST Y = 2\n#ENDIF\nVAR FLOAT F;\n"
                            "MAIN() BEGIN F = X; PRINT(FL$(F), \" \", Y, /); END;\n")
        self.assertEqual(run.text, "1.5 2\r")

    def test_one_number_only(self):
        self.refused("CONST X = 1.5 * 2.0;\nMAIN() BEGIN END;\n", 1, "A FLOAT CONST must be one number")
        self.power_on()
        self.refused("CONST Y = 1.5, X = Y + 1;\nMAIN() BEGIN END;\n", 1, "A FLOAT CONST must be one number")


class F8Storage(Float):
    def test_places(self):
        self.same_as_slangc(
            "ARRAY FLOAT M[2][1];\n%% H;\nFLOAT K;\nMAIN()\nBEGIN\n  VAR FLOAT L;\n  ARRAY FLOAT LA[1];\n"
            "  M[1][1] = 1.25; M[2][0] = 2.5; L = M[1][1] + M[2][0]; LA[1] = L; H = LA[1] * 2.0; K = -H;\n"
            "  PRINT(FL$(L), \" \", FL$(LA[1]), \" \", FL$(H), \" \", FL$(K), \" \", &M[1][0] - &M[0][0], /);\nEND;\n")

    def test_pointer(self):
        self.same_as_slangc(
            "ARRAY FLOAT T[2];\nVAR FLOAT P[];\nMAIN()\nBEGIN\n  P = &T[1]; P[0] = 4.5; P[1] = P[0] / 2.0;\n"
            "  PRINT(FL$(T[1]), \" \", FL$(T[2]), /);\nEND;\n")

    def test_initial_values(self):
        # slangc drops VAR FLOAT H = 1.5 (H stays 0); FLOAT list items take an
        # integer unsigned (as slangc: 40000 is 40000.0)
        run = self.compiled(
            "VAR FLOAT H = 1.5, FLOAT J = 3;\nARRAY FLOAT HA[3] = {2.25, 40000, -1.5};\nMAIN()\nBEGIN\n"
            "  VAR FLOAT L = 0.75;\n  PRINT(FL$(H), \" \", FL$(J), \" \", FL$(HA[0]), \" \", FL$(HA[1]), \" \","
            " FL$(HA[2]), \" \", FL$(HA[3]), \" \", FL$(L), /);\nEND;\n")
        self.assertEqual(run.text, "1.5 3 2.25 40000 -1.5 0 .75\r")

    def test_map(self):
        # V: the size 3; C: a FLOAT CONST as AHL (6 digits)
        run = self.compiled("CONST PI = 3.14159, N = 2.0;\nVAR FLOAT F;\nARRAY FLOAT A[2];\nVAR FLOAT P[];\n"
                            "MAIN() BEGIN END;\n")
        self.assertEqual([run.map["V"][n][1] for n in ("F", "A", "P")], [3, 3, 3])
        self.assertEqual([run.map["C"][n][0] for n in ("PI", "N")], [0x409220, 2])


class F9Runtime(Float):
    def test_float_functions(self):
        self.same_as_slangc(program(
            'F = 0.5; PRINT(FL$(FSQRT(4.0)), " ", FL$(FABS(-F)), " ", FL$(FPOW2(3.0)), " ",'
            ' FL$(FSIN(0.0)), " ", FTOI(2.7), /);'))

    def test_what_slangc_passes_wrong(self):
        # FSIN(0) takes the integer as a FLOAT; FPOW gets x in AHL, y in CDE;
        # ITOF / UTOF take an integer
        run = self.compiled(program(
            'PRINT(FL$(FSIN(0)), " ", FL$(FPOW(2.0, 3.0)), " ", FL$(ITOF(-3)), " ", FL$(UTOF(40000)), /);'
            ' F = FRAND(); PRINT(F >= 0.0, F < 1.0, /);'))
        self.assertEqual(run.text, "0 7.9998 -3 40000\r11\r")

    def test_flogy_divides(self):
        # slang's runtime fix (PR #270): FLOGY fell through into FLOG after
        # log(x) instead of dividing by log(y). lib/zxn_ide.asm carried the
        # fix for a while; now the runtime from slang's main has it
        run = self.compiled(program('PRINT(FL$(FLOGY(8.0, 2.0)), " ", FL$(FLOGY(100.0, 10.0)), /);'))
        self.assertEqual(run.text, "3 2\r")


class F10Sample(Float):
    def test_the_samples_float_part(self):
        # examples/zxn/game_nomusic.sl: its FLOAT lines
        self.same_as_slangc("VAR FLOAT FX, FLOAT FY;\nMAIN()\nBEGIN\n  FX = 1.23;\n  FY = 2.34;\n"
                            "  PRINT(\"Float Value:\", FL$(FX), /);\n  PRINT(FL$(FX + FY), /);\nEND;\n")


if __name__ == "__main__":
    unittest.main()
