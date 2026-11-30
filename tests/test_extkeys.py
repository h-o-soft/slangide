"""The Next's own keys (cursor keys, DELETE, EDIT, BREAK, TRUE / INV VIDEO,
GRAPH, CAPS LOCK, EXTEND, ; " , .) in the IDE's screens.

The IDE's screens set nextreg 68H bit 4, which keeps these keys out of the
8x5 rows; the editor (E_SCANKEY) and the kernel's key wait (K_SCAN) read
them from B0H / B1H as the code their CAPS / SYMBOL pair gives. Each test
does the same thing with the 48K pair and with the key alone.
"""
from harness import setup
from test_editor import STEPS, Editor


def setUpModule():
    setup()


TEXT = b"".join(b"%02d PRINT A;\r\n" % i for i in range(40))
ERROR_TEXT = b"MAIN()\r\nBEGIN\r\n  PRINT(1 + );\r\nEND;\r\n"


class ExtendedKeys(Editor):

    def both(self, steps):
        """STEPS(key) once with the 48K pairs, once with the keys alone, on a
        fresh machine each time -> both results."""
        out = []
        for key in (self.ed_keys, self.ed_ext):
            self.power_on()
            out.append(steps(key))
        return out

    def test_the_editor_keys_alone_are_their_pairs(self):
        def steps(key):
            self.start(TEXT)
            seen = []
            for k in ("DOWN", "DOWN", "DOWN", "RIGHT", "RIGHT", "UP", "LEFT", "PGDN", "PGUP"):
                key(k)
                seen.append(self.status())
            for k in (";", '"', ",", "."):               # characters
                key(k)
            seen.append(self.status())
            key("DELETE")                                   # the "." again
            key("LEFT")
            key("LEFT")
            key("GRAPH")                                    # the '"' under the cursor
            seen.append(self.status())
            key("EDIT")                                     # line end, then start
            seen.append(self.status())
            key("EDIT")
            seen.append(self.status())
            key("CAPSLOCK")
            self.ed_keys("a")
            key("CAPSLOCK")
            self.ed_keys("b")
            seen.append(self.status())
            key("EXT")                                      # EXTEND G: a line
            self.ed_keys("G")
            self.answer("20")
            seen.append(self.status())
            key("EXT")                                      # EXTEND F, then BREAK
            self.ed_keys("F")
            key("BREAK")
            seen.append((self.status(), self.screen()))
            return seen, self.save()

        pairs, alone = self.both(steps)
        self.assertEqual(alone, pairs)
        seen, saved = alone
        self.assertEqual(seen[0]["line"], 2)               # the keys did move
        self.assertIn(b"\r\nAb0;,2 PRINT A;\r\n", saved)   # ;", typed, ". and \" gone, A b
        self.assertEqual(seen[-2]["line"], 20)

    def test_the_filer_keys_alone(self):
        # the cursor keys choose, EDIT goes up, BREAK leaves (the report: BREAK
        # alone did nothing in the filer)
        (self.root / "0SUB").mkdir()
        (self.root / "0SUB" / "IN.SL").write_bytes(b"MAIN() BEGIN END;\r\n")

        def steps(key):
            self.start(b"X\r\n")
            seen = []
            key("EXT")
            self.ed_keys("L")
            key("DOWN")                                     # ../ -> 0SUB/
            self.ed_keys("ENTER")
            self.wait_editor()
            seen.append(self.text())
            key("DOWN")                                     # ../ -> IN.SL
            self.ed_keys("ENTER")
            self.wait_editor()
            seen.append(self.screen()[22])
            key("EXT")
            self.ed_keys("L")
            key("EDIT")                                     # up again
            self.wait_editor()
            seen.append(self.text())
            key("BREAK")
            self.wait_editor()
            seen.append(self.screen()[22])
            return seen

        pairs, alone = self.both(steps)
        self.assertEqual(alone, pairs)
        self.assertIn("C:/SLANGIDE/0SUB", alone[0])
        self.assertTrue(alone[1].startswith("IN.SL"), alone[1])
        self.assertNotIn("C:/SLANGIDE/0SUB", alone[2])
        self.assertIn("C:/SLANGIDE", alone[2])
        self.assertTrue(alone[3].startswith("IN.SL"), alone[3])

    def test_a_key_alone_held_repeats(self):
        self.start(TEXT)
        self.wait_editor()
        self.ext_down("DOWN")
        try:
            for _ in range(3):
                self.assertEqual(self.run_editor_to(self.syms["EDITOR"]["E_KEY_GOT"]), 3)
                self.m.nx_run(1, 1)                         # past the breakpoint
        finally:
            self.ext_up()
        self.assertEqual(self.status()["line"], 4)

    def test_the_kernel_wait_takes_a_key_alone(self):
        # the error list's "Press a key": EXTEND alone is no key (as CAPS +
        # SYMBOL is not), DOWN alone is one
        self.start(ERROR_TEXT)
        self.cmd("R")
        self.wait_key(STEPS)
        self.assertIn("Line 3:", self.text())
        self.ext_down("EXT")
        try:
            self.assertNotEqual(self.run_to(self.k("K_KEY_GOT"), 5_000_000), 3)
        finally:
            self.ext_up()
        self.press_ext("DOWN")
        self.wait_editor(STEPS)
        self.assertEqual(self.status()["line"], 3)

    def test_a_key_alone_that_left_a_kernel_screen_is_not_typed(self):
        # ; alone closes the error list and stays down; the
        # editor waits for it to be let go (E_KEYSUP), then takes no ";"
        self.start(ERROR_TEXT)
        length = self.status()["len"]
        self.cmd("R")
        self.wait_key(STEPS)
        self.ext_down(";")
        try:
            self.assertEqual(self.run_to(self.k("K_KEY_GOT")), 3)
            self.assertEqual(self.run_editor_to(self.syms["EDITOR"]["E_KEYSUP"], STEPS), 3)   #
            self.assertNotEqual(self.run_editor_to(self.syms["EDITOR"]["E_KEY_IDLE"], 20_000_000), 3)
        finally:
            self.ext_up()
        self.wait_editor(STEPS)
        self.assertEqual(self.status()["len"], length)

    def test_the_screens_keep_68h_bit_4(self):
        # the keys alone stay out of the 8x5 rows (not with them)
        self.start()
        self.wait_editor()
        self.assertEqual(self.m.nx_nextreg(0x68) & 0x10, 0x10)
