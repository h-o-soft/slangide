"""x1 host: while the compiler runs, its stack is in the screen copy's rows
below C_ROWS (layout.inc CSTK_LOW..CSTK_TOP) and its symbols have the rest of
its data page (CVARS.inc CD_SYM..CD_SYMEND: 3,799 -> 5,591 bytes). The
compile's screen is its upper C_ROWS rows (SCREEN.ASM S_ROWS)."""
import unittest

from x1.harness_x1 import CALL_SP, DOWN, NONE, setup
from x1.test_x1_compiler import COMPILE_STEPS, RUN_STEPS
from x1.test_x1_run import X1Run, crlf
import build
from x1.harness_x1 import BUILD

OLD_ROOM = 0x18D7 - 0xA00           # the symbols' room before (CVARS.inc, both machines)


def setUpModule():
    setup()


def names(n, width=5):
    """VAR lines for V0001..Vn (20 a line: lines of at most 255 characters)."""
    vs = [f"V{i:0{width - 1}d}" for i in range(1, n + 1)]
    return "".join("VAR " + ",".join(vs[i:i + 20]) + ";\n" for i in range(0, n, 20))


class SymRoom(X1Run):

    def rows(self):
        return self.lay["C_ROWS"]

    def failed(self, source):
        """EXTEND C that ends in errors -> (the VRAM's 24 rows at "Press a
        key."); the key pressed, back in the editor."""
        csym = build.symbols(BUILD / "COMP.sym")
        self.start(source)
        self.cmd("C")
        self.m.x1_break_at(csym["C_RESULT"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3, "no result")
        self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_reg(2) >> 8, 2)                  # IR_ERRORS
        self.to_key_wait(COMPILE_STEPS)
        shown = [r.rstrip() for r in self.screen()]
        self.key(ord(" "))
        self.wait_editor(COMPILE_STEPS)
        return shown

    def test_the_layout(self):
        csym = build.symbols(BUILD / "COMP.sym")
        lay = self.lay
        self.assertEqual(csym["CD_STACK_LOW"], lay["SCR_SHADOW"] + lay["C_ROWS"] * 160)
        self.assertEqual(csym["CD_STACK_TOP"], lay["SCR_SHADOW"] + 24 * 160)
        self.assertEqual(csym["CD_SYMEND"] - csym["CD_SYM"], 5591)
        self.assertEqual(csym["CD_NEXNAME"] + 40, lay["CDATA_BASE"] + 0x2000)

    def test_many_names(self):
        # 230 names of 5 letters: 4,600 bytes of symbols at least, more than
        # the room before; compiled and run
        n = 230
        self.assertGreater(n * (14 + 1 + 5), OLD_ROOM)
        source = names(n) + f"MAIN()\nBEGIN\n  V0001 = 12;\n  V{n:04d} = 30;\n" \
                            f"  PRINT(V0001 + V{n:04d}, /);\nEND;\n"
        screen = self.run_ide(crlf(source))
        self.assertIn("42", "\n".join(screen))
        self.assertIn("Run ended", self.back())

    def test_too_many_names(self):
        # past the new room: said and stopped, the editor as it was
        n = 320
        self.assertGreater(n * (14 + 1 + 5), 5591)
        shown = self.failed(crlf(names(n) + "MAIN() BEGIN END;\n"))
        text = "\n".join(shown)
        self.assertIn("Symbol table full", text)
        self.assertIn("Compile failed", text)
        self.assertTrue(self.screen()[0].startswith("VAR V"))       # the editor's text again (at
        self.assertIn("Line", self.screen()[22])                    #  the error's line)

    def test_deep_nesting_stops(self):
        for body in ("[" * 1000 + "]" * 1000, "X = " + "(" * 1000 + "1" + ")" * 1000 + ";"):
            with self.subTest(body=body[:6]):
                source = "VAR X;\nMAIN()\nBEGIN\n" + "\n".join(
                    body[i:i + 200] for i in range(0, len(body), 200)) + "\nEND;\n"
                shown = self.failed(crlf(source))
                self.assertEqual(sum(r.count("Nested too deeply") for r in shown), 1)
        deep = "(" * 120 + "1" + ")" * 120
        shown = self.failed(crlf(f"MAIN()\nBEGIN\nEND;\n#ASM\n DW {deep}\n#END\n"))
        self.assertEqual(sum(r.count("Nested too deeply") for r in shown), 1)

    def test_deep_nesting_compiles(self):
        # as deep as before at least (1,536 bytes then, 1,664 now): 80
        # parentheses; 10 blocks with 30 parentheses in them
        for source in ("VAR X;\nMAIN()\nBEGIN\n X = " + "(" * 80 + "1" + ")" * 80 + ";\nEND;\n",
                       "VAR X;\nMAIN()\nBEGIN\n" + "IF (X) [\n" * 10 + " X = " + "(" * 30 + "1"
                       + ")" * 30 + ";\n" + "]\n" * 10 + "END;\n"):
            with self.subTest(source=source[20:40]):
                self.assertEqual(self.compile(crlf(source)), "Compiled. No errors.")

    def test_many_errors_on_the_upper_rows(self):
        # 15 errors: "Too many errors." and the end on the upper C_ROWS rows,
        # the rows below blank (no editor's text, no stack); then the editor
        shown = self.failed(crlf("MAIN()\nBEGIN\n" + "  1 = ;\n" * 15 + "END;\n"))
        upper, lower = shown[:self.rows()], shown[self.rows():]
        self.assertTrue(any("Too many errors." in r for r in upper), upper)
        self.assertTrue(any("Compile failed" in r for r in upper), upper)
        self.assertEqual(lower, [""] * len(lower))
        editor = [r.rstrip() for r in self.screen()]
        self.assertEqual(editor[0], "MAIN()")
        self.assertIn("Line", editor[22])

    def test_the_editor_after_a_compile_and_a_run(self):
        source = crlf("MAIN()\nBEGIN\n  PRINT(\"HI\", /);\nEND;\n")
        self.start(source)
        before = [r.rstrip() for r in self.screen()][:22]
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        after = [r.rstrip() for r in self.screen()]
        self.assertEqual(after[:22], before)
        self.assertEqual(after[23], "Compiled. No errors.")
        self.cmd("R")
        self.to_gate()
        self.assertIn("Run ended", self.back())
        self.assertEqual([r.rstrip() for r in self.screen()][:22], before)

    def test_the_copy_after_a_run_before_the_editor(self):
        # the kept copy has the compiler's stack
        # in its lower rows; when the IDE's screen is back (K_BACKSCREEN),
        # before the editor draws, those rows are blank
        self.run_ide(crlf("MAIN()\nBEGIN\n  PRINT(\"HI\", /);\nEND;\n"))
        self.m.x1_key(DOWN, ord(" "))
        try:
            self.m.x1_break_at(self.ksym["K_RETURN_UP"])        # (as back(): the key let go)
            self.assertEqual(self.m.x1_run(RUN_STEPS), 3)
            self.m.x1_key(NONE, 0)
            self.m.x1_break_at(self.ksym["K_RUNCOMP"])
            self.assertEqual(self.m.x1_run(RUN_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
            self.m.x1_key(NONE, 0)
        self.assertEqual(self.m.x1_peek(self.ksym["K_RETBACK"]), 1)        # (the IDE's screen back)
        vram = [r.rstrip() for r in self.screen()]
        self.assertEqual(vram[self.rows():], [""] * (24 - self.rows()))
        self.wait_editor(COMPILE_STEPS)

    def test_the_stack_in_the_copy_while_compiling(self):
        csym = build.symbols(BUILD / "COMP.sym")
        self.start(crlf("VAR A, B;\nMAIN()\nBEGIN\n  A = (B + 1) * 2;\nEND;\n"))
        self.cmd("C")
        self.m.x1_break_at(csym["C_ADD"])
        for _ in range(100):                            # (the editor runs at the same addresses)
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
            if self.m.x1_peek(self.ksym["K_RUNNING"]) == self.lay["COMP_COMPILER"]:
                break
            self.m.x1_break_at(65536)
            self.m.x1_run(1)
            self.m.x1_break_at(csym["C_ADD"])
        self.m.x1_break_at(65536)
        sp = self.m.x1_reg(1)
        self.assertTrue(csym["CD_STACK_LOW"] < sp < csym["CD_STACK_TOP"], hex(sp))
        self.assertEqual(self.m.x1_peek(self.ksym["S_ROWS"]), self.rows())
        # K_ABORT from here: the rows back to 24 before S_DONE clears
        self.assertEqual(self.m.x1_call(self.ksym["K_ABORT"], 0, 0, 0, 0, CALL_SP,
                                        self.ksym["S_DONE"], 5_000_000), 3)
        self.assertEqual(self.m.x1_peek(self.ksym["S_ROWS"]), 24)

    def test_rows_below_never_shown(self):
        # with C_ROWS rows in use, the copy's rows below hold
        # bytes (a stack's); K_CLS and a scroll leave them, and the VRAM there blank
        self.start(crlf("MAIN() BEGIN END;\n"))
        rows, at = self.rows(), self.ksym["S_ROWS"]
        lower = self.lay["SCR_SHADOW"] + rows * 160
        self.m.x1_poke(at, rows)
        self.m.x1_load(lower, b"X\x0e" * (80 * (24 - rows)), 160 * (24 - rows))
        try:
            self.call("K_CLS")
            self.call("K_PRESENT")
            for i in range(rows + 5):                   # a scroll or more
                line = f"LINE {i}\r".encode() + b"\0"           # (its length)
                self.m.x1_load(0xC100, line, len(line))
                self.call("K_PUTS", hl=0xC100)
            self.call("K_PRESENT")
            vram = [r.rstrip() for r in self.screen()]
            self.assertEqual(vram[rows:], [""] * (24 - rows))
            self.assertEqual(vram[rows - 2], f"LINE {rows + 4}")
            self.assertEqual(bytes(self.m.x1_peek(lower + i) for i in range(160 * (24 - rows))),
                             b"X\x0e" * (80 * (24 - rows)))
        finally:
            self.m.x1_poke(at, 24)


if __name__ == "__main__":
    unittest.main()
