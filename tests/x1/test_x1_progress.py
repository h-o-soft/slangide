"""x1 host: something moving while the compiler works (src/x1/host/
chost_text.inc X_SPIN, X_PHASE): an "o" moving along columns 76-79 of row 0
at each 8 times 256 bytes read, and the stage's name from column 40 ("Reading" an
#INCLUDE file, "Linking", "Writing SOURCE.MAP"); both gone at the end."""
import unittest

from harness import SLANG_HOME
from x1.harness_x1 import BUILD, setup
from x1.test_x1_compiler import COMPILE_STEPS, X1Compiler, crlf
from x1.test_x1_libbin import INCLUDE
import build


def setUpModule():
    setup()


TILETEST = (SLANG_HOME / "examples" / "tile" / "TILETEST.SL").read_bytes()


class Progress(X1Compiler):

    def setUp(self):
        super().setUp()
        self.csym = build.symbols(BUILD / "COMP.sym")

    def row0(self, first, last):
        return bytes(self.m.x1_tvram(c) for c in range(first, last + 1)).decode("latin-1")

    def run_comp_to(self, address, steps=COMPILE_STEPS):
        """Run until the compiler (not the editor, at the same addresses) is
        at ADDRESS -> 3; anything else as x1_run returns it."""
        self.m.x1_break_at(address)
        try:
            while True:
                result = self.m.x1_run(steps)
                if result != 3 or self.m.x1_peek(self.ksym["K_RUNNING"]) == self.lay["COMP_COMPILER"]:
                    return result
                self.m.x1_break_at(65536)
                self.m.x1_run(1)
                self.m.x1_break_at(address)
        finally:
            self.m.x1_break_at(65536)

    def hits(self, address, budget=COMPILE_STEPS, chunk=2_000_000):
        """ESC C on TILETEST: each stop of the compiler at ADDRESS -> the
        text of row 0 then (columns 40-79). One budget of steps for the whole
        compile, run in chunks until the editor runs again; any other end (the
        budget spent, a stop of the model) fails."""
        (self.home / "TILELIB.LIB").write_bytes((INCLUDE / "TILELIB.LIB").read_bytes())
        self.start(TILETEST)
        self.cmd("C")
        rows, start, started = [], self.m.x1_total_steps(), False
        self.m.x1_break_at(address)
        try:
            while True:
                left = budget - (self.m.x1_total_steps() - start)
                self.assertGreater(left, 0, "the compile took too long")
                result = self.m.x1_run(min(chunk, left))
                self.assertIn(result, (0, 3), f"the model stopped ({result})")
                running = self.m.x1_peek(self.ksym["K_RUNNING"])
                started = started or running == self.lay["COMP_COMPILER"]
                if started and running == self.lay["COMP_EDITOR"]:
                    break                                   # (the compile is over)
                if result == 3 and running == self.lay["COMP_COMPILER"]:
                    rows.append(self.row0(40, 79))
                    self.assertEqual([self.m.x1_avram(c) for c in range(40, 80)], [7] * 40)  # (white)
                    self.m.x1_break_at(65536)
                    self.m.x1_run(1)
                    self.m.x1_break_at(address)
        finally:
            self.m.x1_break_at(65536)
        self.wait_editor(budget - (self.m.x1_total_steps() - start))   # (the same budget)
        self.assertEqual(self.screen()[23].rstrip(), "Compiled. No errors.")
        return rows

    def test_the_o_moves(self):
        rows = self.hits(self.csym["X_SPIN_MOVE"])          # (each shows the move before)
        seen = [r[36:40] for r in rows[1:]]
        self.assertGreater(len(seen), 10)
        for before, after in zip(seen, seen[1:]):           # the "o" one cell on, round
            self.assertEqual(sorted(before), [".", ".", ".", "o"])
            self.assertEqual(after.index("o"), (before.index("o") + 1) % 4)

    def test_the_stages_names(self):
        said = [r[:35].rstrip() for r in self.hits(self.csym["X_PHASE_SAY"] + 3)]   # (after CALL X_PHASE)
        self.assertEqual(said, ["Reading TILELIB.LIB", "Compiling", "Linking", "Writing SOURCE.MAP", "Finishing"])

    def shown_then(self, source, key, stop, overlay=None):
        """KEY on SOURCE (an #INCLUDE of LIB.SL): a stage's name seen while it
        compiles, then the run to STOP -> row 0's columns 40-79 there. With
        OVERLAY (a compiler page at A000H), only a stop of the compiler with
        that page in: the other overlays run at the same addresses."""
        (self.home / "LIB.SL").write_bytes(crlf("F() BEGIN RETURN 7; END;\n"))
        self.start(crlf(source))
        self.cmd(key)
        self.assertEqual(self.run_comp_to(self.csym["X_PHASE_SAY"] + 3), 3)
        self.assertEqual(self.row0(40, 74).rstrip(), "Reading LIB.SL")
        self.m.x1_run(1)
        self.m.x1_break_at(stop)
        try:
            while True:
                self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
                if overlay is None or (self.m.x1_peek(self.ksym["K_RUNNING"]) == self.lay["COMP_COMPILER"]
                                       and self.m.x1_peek(self.csym["CV_OVL"]) == overlay):
                    break
                self.m.x1_break_at(65536)
                self.m.x1_run(1)
                self.m.x1_break_at(stop)
        finally:
            self.m.x1_break_at(65536)
        return self.row0(40, 79)

    def test_gone_when_it_fails(self):
        # seen first, then gone before the key
        # on the error list
        row = self.shown_then('#INCLUDE "LIB.SL"\nMAIN()\nBEGIN\n  PRINT(1 + );\nEND;\n', "C",
                              self.ksym["K_GETKEY_IDLE"])
        self.assertIn("Line 4:", "\n".join(self.copy()))
        self.assertEqual(row, " " * 40)

    def test_gone_when_it_is_done(self):
        # ESC R: "Finishing" while ESC R's CRC is taken,
        # then gone after "Compiled." is out, before the program
        row = self.shown_then('#INCLUDE "LIB.SL"\nMAIN()\nBEGIN\n  PRINT(F(), /);\nEND;\n', "R",
                              self.csym["X_RERUNSAVE"], self.lay["PG_COMP2"])   # (in the back end)
        self.assertEqual(row[:35].rstrip(), "Finishing")
        self.m.x1_break_at(self.ksym["K_RUNIMAGE"])
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        row = self.row0(40, 79)
        self.assertIn("Compiled.", "\n".join(self.copy()))
        self.assertEqual(row, " " * 40)


if __name__ == "__main__":
    unittest.main()
