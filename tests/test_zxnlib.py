"""The Next's sprites as the manual writes them (manual/library.md "スプライト"):
16-colour patterns through SPR_SET and SPR_SCALE with the manual's constants,
and SPR_VISIBLE(3) (sprites over the border too) after the run.

The model keeps the sprite attributes NextRegs 35H-39H write (for the sprite
34H selects) and what is written to the NextRegs; it draws no sprites: what
they show was looked at in CSpect.
"""
import unittest

from harness import setup
from test_compiler import STEPS, CompilerMachine

CONSTS = """CONST SPR_ATTR4 = $40;
CONST SPR_4BIT = $8000;
CONST SPR_4BIT_ODD = $4000;
"""
CAPS_HELD, SPACE_HELD = (0, 0xFE), (7, 0xFE)   # row, bits (0: held)


def setUpModule():
    setup()


class Launch(CompilerMachine):
    def launch(self, source):
        """As compile_run up to the start of the program."""
        (self.root / "SOURCE.SL").write_bytes(source.encode("latin-1"))
        self.boot()
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3, self.text()[:300])


class Sprites16(Launch):
    def recipe(self, s, n, k):
        """The manual's two lines for 16-colour pattern n, palette offset k
        as the manual writes them, alone (SPR_SET brings the work it uses);
        sprite 99 selected before each call. Returns attributes 0-4 of
        sprite s and of sprite 99 when the program ends (before the IDE
        hides them)."""
        self.launch(CONSTS + f"""MAIN()
BEGIN
  ZXN_WRITE_REG($34, 99);
  SPR_SET({s}, 40, 50, {k} * $1000 + SPR_ATTR4 + {n} / 2);
  ZXN_WRITE_REG($34, 99);
  SPR_SCALE({s} + SPR_4BIT + ({n} AND 1) * SPR_4BIT_ODD, 0, 0);
END;
""")
        self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3, "the program did not return")
        return [self.m.nx_sprite_attr(s, i) for i in range(5)], [self.m.nx_sprite_attr(99, i) for i in range(5)]

    def test_even_pattern(self):
        # sprite 1, pattern 4 (slot 2, first half), offset 3
        self.assertEqual(self.recipe(1, 4, 3), ([40, 50, 0x30, 0x80 | 0x40 | 2, 0x80], [0] * 5))

    def test_odd_pattern(self):
        # sprite 7, pattern 5 (slot 2, second half: N6), offset 15
        self.assertEqual(self.recipe(7, 5, 15), ([40, 50, 0xF0, 0x80 | 0x40 | 2, 0xC0], [0] * 5))

    def test_last_pattern(self):
        # pattern 127: slot 63, second half
        self.assertEqual(self.recipe(0, 127, 0), ([40, 50, 0, 0x80 | 0x40 | 63, 0xC0], [0] * 5))


class Anchor(CompilerMachine):
    def test_parent_and_children(self):
        # the manual's parent-child lines, as they stand, through the IDE
        run = self.compile_run(CONSTS + """MAIN()
BEGIN
  SPR_VISIBLE(1);
  SPR_SET(5, 64, 64, SPR_ATTR4 + 0);
  SPR_STARTANCHOR(0);
  SPR_SETREL(16, 0, 1);
  SPR_SETREL(-16, 8, 1);
  PRINT(ZXN_READ_REG($34), /);
END;
""")
        self.assertTrue(run.compiled, run.screen[:400])
        self.assertIn("Last run: END", run.screen)
        self.assertEqual(run.text, "5\r")


class OverBorder(Launch):
    PROGRAM = """MAIN()
BEGIN
  SPR_VISIBLE(3);
  PRINT(ZXN_READ_REG($15), /);
{}END;
"""

    def test_cleared_after_end(self):
        run = self.compile_run(self.PROGRAM.format(""))
        self.assertEqual(run.text, "3\r")                  # bits 0 and 1 while it ran
        self.assertIn("Last run: END", run.screen)
        self.assertEqual(self.m.nx_nextreg(0x15), 0)

    def test_cleared_after_break(self):
        # as compile_run up to the start, then BREAK held while it loops
        self.launch(self.PROGRAM.format("  LOOP BEGIN END;\n"))
        self.m.nx_run(2_000_000, 0)
        self.assertEqual(self.m.nx_nextreg(0x15), 3)
        self.m.nx_keys(*CAPS_HELD)
        self.m.nx_key_add(*SPACE_HELD)
        self.assertEqual(self.run_to(self.k("K_KEY_RELEASE"), 80_000_000), 3, "no return")
        self.m.nx_keys(8, 0)
        self.wait_key()
        self.assertIn("Last run: BREAK", self.text())
        self.assertEqual(self.m.nx_nextreg(0x15), 0)


if __name__ == "__main__":
    unittest.main()
