"""The editor and the edit-run-return loop (docs/editor.md, tests E1-E6).

The editor is the component the IDE starts in. Keys go through its own
keyboard loop (harness.ed_keys); the text is checked by saving it to the
card (EXTEND S) and reading the file back.
"""
import re
import unittest

from harness import KEYS, Machine, setup

STEPS = 400_000_000


def setUpModule():
    setup()


class Editor(Machine):
    def start(self, text=None, name="SOURCE.SL"):
        """Boot into the editor; with text, load it from NAME first."""
        if text is not None:
            (self.root / name).write_bytes(text)
        self.boot(editor=True)
        if text is not None:
            self.load(name)
        return self.screen()

    def load(self, name):
        """EXTEND L opens the filer; ':' types the name."""
        self.cmd("L")
        self.ed_keys(":")
        self.answer(name)

    def cmd(self, letter):
        self.ed_keys("EXT")
        self.ed_keys(letter)

    def answer(self, text):
        """Replace what a prompt offers with TEXT and press ENTER."""
        for _ in range(40):
            self.ed_keys("DELETE")
        self.ed_type(text)
        self.ed_keys("ENTER")

    def status(self):
        self.wait_editor()
        line = self.screen()[22]
        m = re.search(r"Line (\d+) Col (\d+) Len (\d+)", line)
        return {"line": int(m.group(1)), "col": int(m.group(2)), "len": int(m.group(3)),
                "dirty": "*" in line.split(" Line")[0]}

    def status_after_key(self, length):
        """SPACE for a kernel screen, held a while into the editor: the
        editor does not take it as typing."""
        self.m.nx_keys(7, 0xFE)
        self.assertEqual(self.run_to(self.k("K_KEY_GOT")), 3)
        self.m.nx_run(3_000_000, 1)
        self.m.nx_keys(8, 0)
        self.wait_editor(STEPS)
        self.assertEqual(self.status()["len"], length)

    def message(self):
        self.wait_editor()
        return self.screen()[23]

    def save(self, name="SOURCE.SL"):
        self.cmd("S")
        self.wait_editor()
        return (self.root / name).read_bytes()

    def run_text(self):
        """EXTEND R: compile and run; back in the editor afterwards."""
        self.cmd("R")
        self.wait_editor(STEPS)


class E1LineEnds(Editor):
    def test_styles_survive_editing(self):
        for nl in (b"\r", b"\n", b"\r\n"):
            with self.subTest(nl=nl):
                self.power_on()
                self.start(b"AB" + nl + b"CD" + nl + b"EF")
                self.ed_keys("DOWN")                       # line 2, column 1
                self.ed_type("X")
                self.ed_keys("RIGHT")
                self.ed_keys("RIGHT")
                self.ed_keys("RIGHT")                      # over the line end: line 3
                self.ed_keys("ENTER")                      # a new line in the same style
                self.ed_type("Y")
                self.assertEqual(self.status()["line"], 4)
                self.assertEqual(self.save(), b"AB" + nl + b"XCD" + nl + nl + b"YEF")

    def test_up_over_cr_lf(self):
        self.start(b"AB\r\nCD\r\nEF")
        self.ed_keys("DOWN")
        self.ed_keys("DOWN")
        self.ed_keys("UP")                                      # not between the CR and LF
        self.ed_type("U")
        self.assertEqual(self.save(), b"AB\r\nUCD\r\nEF")

    def test_empty_and_no_last_line_end(self):
        self.start(b"")
        self.assertEqual(self.status(), {"line": 1, "col": 1, "len": 0, "dirty": False})
        self.ed_type("MAIN")
        self.ed_keys("ENTER")
        self.ed_type("X")
        self.assertEqual(self.save(), b"MAIN\r\nX")              # CR LF when the text has none
        self.ed_keys("BREAK")
        self.ed_keys("DELETE")
        self.ed_keys("DELETE")                                  # X, then the CR LF as one
        self.assertEqual(self.status()["line"], 1)
        self.assertEqual(self.save(), b"MAIN")


class Repeat(Editor):
    def hold(self, key, times, caps=False):
        """Hold a key down until the editor has taken it TIMES times."""
        row, bit = KEYS[key]
        self.wait_editor()
        self.m.nx_keys(row, 0xFF ^ (1 << bit))
        if caps:
            self.m.nx_key_add(0, 0xFE)
        for _ in range(times):
            self.assertEqual(self.run_editor_to(self.syms["EDITOR"]["E_KEY_GOT"]), 3)
            self.m.nx_run(1, 1)                                 # past the breakpoint
        self.m.nx_keys(8, 0)

    def test_held_keys_repeat(self):
        self.start(b"AB\r\nCD\r\nEF\r\nGH")
        self.hold("X", 4)                                # a character
        self.assertEqual(self.status()["len"], 18)
        self.hold("6", 3, caps=True)                     # CAPS 6: down
        self.assertEqual(self.status()["line"], 4)
        self.hold("0", 2, caps=True)                     # DELETE at the end of GH (column kept)
        self.assertEqual(self.save(), b"xxxxAB\r\nCD\r\nEF\r\n")


class Harness(Editor):
    def test_other_components_at_editor_addresses_use_one_budget(self):
        # the demo spins on the address of E_KEY_IDLE: the helpers give up
        # after their budget instead of stepping over it for ever
        self.start()
        idle = self.syms["EDITOR"]["E_KEY_IDLE"]
        self.m.nx_set_mmu(4, self.pages()[self.lay["PG_DEMO"]])
        self.m.nx_poke(idle, 0x18)                              # JR $
        self.m.nx_poke(idle + 1, 0xFE)
        self.m.nx_set_pc(idle)
        self.assertEqual(self.run_editor_to(idle, 100_000), 0)
        with self.assertRaises(AssertionError):
            self.wait_key(100_000)


class E2Limit(Editor):
    def test_long_text_and_the_limit(self):
        body = b"".join(b"// line %05d " % i + b"x" * 50 + b"\r\n" for i in range(1000))
        text = body[:65000]
        self.start(text)
        self.assertEqual(self.status()["len"], 65000)
        self.ed_keys("EDIT")                                    # to the line end (wanted column)
        for _ in range(3):
            self.ed_keys("PGDN")                                # 3 x 21 lines: the gap moves far
        self.ed_type("Z")                                       # at the end of line 64
        at = self.offset(text, 65) - 2
        self.assertEqual(self.save(), text[:at] + b"Z" + text[at:])
        # fill to the limit: the editor refuses the rest
        self.cmd("G")
        self.answer("1")
        for _ in range(65534 - 65001):
            self.ed_keys("a")
        self.assertEqual(self.status()["len"], 65534)
        self.ed_keys("ENTER")                                   # CR LF does not fit in one byte
        self.assertIn("The text is full", self.message())
        self.assertEqual((self.status()["len"], self.status()["line"]), (65534, 1))
        self.ed_keys("a")
        self.ed_keys("a")
        self.assertIn("The text is full", self.message())
        self.assertEqual(self.status()["len"], 65535)
        self.ed_keys("ENTER")
        self.assertEqual((self.status()["len"], self.status()["line"]), (65535, 1))

    @staticmethod
    def offset(text, line):
        at = 0
        for _ in range(line - 1):
            at = text.index(b"\r\n", at) + 2
        return at


class E3Save(Editor):
    def test_failures_keep_the_original(self):
        original = b"ORIGINAL\r\n"
        # (hook, nth, mode, times): making the work file (all 10 names), the
        # old file's check, a short F_WRITE, F_SYNC, putting the old file
        # aside (all 10 names), the work file taking the name
        for hook, nth, mode, times in ((0x9A, 1, 0, 10), (0x9A, 2, 0, 1), (0x9E, 1, 1, 1), (0x9C, 1, 0, 1),
                                       (0xB0, 1, 0, 10), (0xB0, 2, 0, 1)):
            with self.subTest(hook=hex(hook), nth=nth):
                self.power_on()
                for p in self.root.glob("SOURCE.*"):
                    p.unlink()
                self.start(original)
                self.ed_type("NEW ")
                self.m.nx_fail_hook_n(hook, nth, mode, times)
                self.cmd("S")
                self.assertIn("Save failed", self.message())
                self.assertEqual((self.root / "SOURCE.SL").read_bytes(), original)
                self.assertEqual(self.work_files(), [])
                self.assertTrue(self.status()["dirty"])
                self.assertEqual(self.save(), b"NEW " + original)          # and again
                self.assertEqual(self.work_files(), [])
                self.assertFalse(self.status()["dirty"])

    def test_all_work_names_taken(self):
        # ~SLC0..9.TMP all there: the save fails, all kept
        mine = {f"~SLC{d}.TMP": f"MINE {d}".encode() for d in range(10)}
        for name, data in mine.items():
            (self.root / name).write_bytes(data)
        self.start(b"OLD\r\n", "Y.SL")
        self.ed_type("N")
        self.cmd("S")
        self.assertIn("Save failed", self.message())
        self.assertEqual((self.root / "Y.SL").read_bytes(), b"OLD\r\n")
        for name, data in mine.items():
            self.assertEqual((self.root / name).read_bytes(), data, name)

    def work_files(self):
        return sorted(p.name for p in self.root.iterdir() if p.name.upper().startswith("~SL"))

    def test_save_names(self):
        # the work files are ~SLC0..9.TMP made new and the
        # old file goes aside as a free ~SLB0..9.TMP: NAME.TMP / NAME.BAK of
        # the user's are never touched, and such names can be saved
        for name in ("SOURCE.TMP", "SOURCE.BAK", "X.TMP"):
            with self.subTest(name=name):
                self.power_on()
                (self.root / "SOURCE.TMP").write_bytes(b"KEEP ME")
                (self.root / "SOURCE.BAK").write_bytes(b"KEEP ME")
                (self.root / name).write_bytes(b"OLD")
                self.start(name.encode() + b"\r\n", name)
                self.ed_type("Z")
                self.cmd("S")
                self.assertIn("Saved", self.message())
                self.assertEqual((self.root / name).read_bytes(), b"Z" + name.encode() + b"\r\n")
                for other in ("SOURCE.TMP", "SOURCE.BAK"):
                    if other.upper() != name.upper():
                        self.assertEqual((self.root / other).read_bytes(), b"KEEP ME")
                self.assertEqual(self.work_files(), [])
                for p in list(self.root.iterdir()):
                    if p.name.upper() in ("SOURCE.TMP", "SOURCE.BAK", name.upper()):
                        p.unlink()
        # a ~SLC0.TMP / ~SLB0.TMP that is there is not touched: the next name
        self.power_on()
        (self.root / "~SLC0.TMP").write_bytes(b"MINE")
        (self.root / "~SLB0.TMP").write_bytes(b"MINE TOO")
        self.start(b"OLD\r\n", "Y.SL")
        self.ed_type("N")
        self.cmd("S")
        self.assertIn("Saved", self.message())
        self.assertEqual((self.root / "Y.SL").read_bytes(), b"NOLD\r\n")
        self.assertEqual(((self.root / "~SLC0.TMP").read_bytes(), (self.root / "~SLB0.TMP").read_bytes()),
                         (b"MINE", b"MINE TOO"))
        self.assertEqual(self.work_files(), ["~SLB0.TMP", "~SLC0.TMP"])
        for p in self.root.glob("~SL*"):
            p.unlink()
        # the longest name, without an extension: the TMP name still fits
        self.power_on()
        self.start(b"LONG\r\n")
        self.cmd("A")
        self.answer("N" * 40)                                   # the prompt takes 34
        self.assertIn("Saved 6 bytes", self.message())
        self.assertEqual((self.root / ("N" * 34)).read_bytes(), b"LONG\r\n")
        self.assertFalse(list(self.root.glob("*.TMP")) + list(self.root.glob("*.BAK")))

    def test_save_as_and_load(self):
        self.start(b"ONE\r\n")
        self.cmd("A")
        self.answer("OTHER.SL")
        self.wait_editor()
        self.assertEqual((self.root / "OTHER.SL").read_bytes(), b"ONE\r\n")
        self.assertTrue(self.screen()[22].startswith("OTHER.SL "))
        (self.root / "THIRD.SL").write_bytes(b"THREE\r\n")
        self.load("NOSUCH.SL")
        self.assertIn("No such file", self.message())
        self.ed_keys(":")                                       # (still in the filer)
        self.answer("THIRD.SL")
        self.assertIn("Loaded 7 bytes", self.message())


PROGRAM = b"""VAR G;
MAIN()
BEGIN
  G = TWICE(21);
  PRINT(G, /);
END;
TWICE(X)
BEGIN
  RETURN X + X;
END;
"""


class E4Errors(Editor):
    def test_jump_to_the_first_error(self):
        self.start(PROGRAM.replace(b"RETURN X + X;", b"RETURN X + ;").replace(b"\n", b"\r\n"))
        length = self.status()["len"]
        self.cmd("R")
        self.wait_key(STEPS)                                    # the compiler's error list
        self.assertIn("Line 9: Expression expected", self.text())
        self.status_after_key(length)                           # SPACE: back to the editor
        self.assertEqual(self.status()["line"], 9)
        self.assertIn("Errors: 1. First at line 9", self.screen()[23])
        self.ed_keys("UP")
        self.cmd("E")
        self.assertEqual(self.status()["line"], 9)


class E5Loop(Editor):
    def test_twenty_runs_keep_the_text(self):
        self.start(PROGRAM.replace(b"\n", b"\r\n"))
        self.ed_keys("DOWN")
        self.ed_keys("DOWN")
        self.ed_keys("DOWN")
        self.ed_keys("RIGHT")
        self.ed_keys("RIGHT")                                   # line 4, column 3
        before = self.status()
        for i in range(20):
            self.ed_type(" ")                                   # an edit each time
            self.ed_keys("DELETE")
            self.run_text()
            self.assertIn("Run ended: END", self.screen()[23], i)
            self.assertEqual(self.screen()[0].rstrip(), "VAR G;", i)     # the view from line 1
            now = self.status()
            self.assertEqual((now["line"], now["col"], now["len"]), (before["line"], before["col"], before["len"]), i)
            self.assertTrue(now["dirty"], i)
        self.assertEqual(self.save(), PROGRAM.replace(b"\n", b"\r\n"))


class RunFolder(Editor):
    """Autosaves go to C:/SLANGIDE: start-up makes the folder, and a run that
    cannot autosave shows why on the compiler's screen."""

    def test_start_up_makes_the_folder(self):
        self.m.nx_slangide_folder(0)
        self.start(PROGRAM.replace(b"\n", b"\r\n"))
        self.assertEqual(self.m.nx_slangide_folder(-1), 1)
        self.assertEqual(self.m.nx_api_hook(0xAA), 1)
        self.run_text()
        self.assertIn("Run ended: END", self.screen()[23])

    def test_folder_already_there(self):
        self.start(PROGRAM.replace(b"\n", b"\r\n"))           # F_MKDIR answers 18: ignored
        self.assertEqual(self.m.nx_api_hook(0xAA), 1)
        self.run_text()
        self.assertIn("Run ended: END", self.screen()[23])

    def test_folder_cannot_be_made(self):
        self.m.nx_slangide_folder(0)
        self.m.nx_fail_hook(0xAA, 1, 0)                       # e.g. the card is not writable
        self.start(PROGRAM.replace(b"\n", b"\r\n"))           # the editor still starts
        self.assertEqual(self.m.nx_slangide_folder(-1), 0)
        length = self.status()["len"]
        self.cmd("R")
        self.wait_key(STEPS)                                    # the compiler's screen
        text = self.text()
        self.assertIn("The run was refused (step A, code 17).", text)
        self.assertIn("The folder C:/SLANGIDE is needed. Press a key.", text)
        self.status_after_key(length)                           # back, the text kept
        self.assertIn("The run was refused", self.screen()[23])
        self.assertEqual(self.save(), PROGRAM.replace(b"\n", b"\r\n"))


class E6LinesAndMap(Editor):
    def test_line_address_and_map(self):
        self.start(PROGRAM.replace(b"\n", b"\r\n"))
        self.cmd("C")                                           # compile only
        self.wait_editor(STEPS)
        self.assertIn("Compiled. No errors.", self.screen()[23])
        mapped = (self.root / "SOURCE.MAP").read_bytes().decode().split("\r")
        twice = next(l for l in mapped if l.startswith("F ") and l.endswith(" TWICE")).split()
        self.assertEqual(int(twice[2], 16), 7)                  # defined on line 7
        self.cmd("G")
        self.answer("7")
        self.cmd("X")
        self.assertIn(f"Line 7: code at {twice[1]}H", self.message())
        self.cmd("G")
        self.answer("2")
        self.cmd("X")
        self.assertIn("Line 2: code at", self.message())
        # the map: by name, T, ENTER: the definition line of TWICE
        self.cmd("M")
        self.ed_keys("2")
        self.ed_keys("T")                                       # TRUE (built in, no line)
        self.ed_keys("DOWN")                                    # TWICE
        self.ed_keys("ENTER")
        self.wait_editor()
        self.assertEqual(self.status()["line"], 7)
        # an edit makes the line table stale
        self.ed_type("x")
        self.cmd("X")
        self.assertIn("Compile first", self.message())

    def test_program_screen_after_a_run(self):
        self.start(PROGRAM.replace(b"\n", b"\r\n"))
        self.run_text()
        length = self.status()["len"]
        self.cmd("V")
        self.wait_key()                                         # K_SHOWUSER waits
        self.assertEqual(self.m.nx_nextreg(0x6B) & 0x80, 0)      # tilemap off
        self.assertEqual(self.m.nx_nextreg(0x68) & 0x80, 0)      # ULA on
        ula = self.phys_bytes(10, 0, 0x1800)                    # bank 5: what the program printed
        self.assertTrue(any(ula))
        self.status_after_key(length)
        self.assertEqual(self.m.nx_nextreg(0x68) & 0x80, 0x80)   # the console again
        self.assertEqual(self.m.nx_nextreg(0x6B) & 0x80, 0x80)


if __name__ == "__main__":
    unittest.main()
