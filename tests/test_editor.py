"""The editor and the edit-run-return loop (docs/editor.md, tests E1-E6).

The editor is the component the IDE starts in. Keys go through its own
keyboard loop (harness.ed_keys); the text is checked by saving it to the
card (EXTEND S) and reading the file back.
"""
import re
import unittest

from editor_common import LimitTests, LineEndsTests, SaveTests
from harness import BUILD, KEYS, Machine, setup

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


class E1LineEnds(LineEndsTests, Editor):
    pass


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


class Redraw(Editor):
    """The common editor: after a key only the cursor's rows are drawn
    when they can be (E_REDRAW); the screen is the same as drawn whole."""

    TEXT = b"".join(b"%02d PRINT \"A LINE OF THE TEXT\";\r\n" % i for i in range(40)) + \
        b"40 " + b"X" * 120 + b"\r\n41 END\r\n"

    def tiles(self):
        return bytes(self.m.nx_phys(10, 0x800 + i) for i in range(2 * 80 * 24))

    def test_the_same_as_drawing_everything(self):
        # one start (the machine is not started again): each step's keys,
        # the screen; then BREAK (no command: the screen drawn whole) and
        # the screen again, the same
        ed = self.syms["EDITOR"]
        self.start(self.TEXT)
        steps = ((["DOWN"] * 3 + ["RIGHT"] * 3, True), (["RIGHT"], True), (["a"], True),
                 (["DELETE"], True), (["GRAPH"], True), (["UP"], True), (["DOWN"], True),
                 (["EDIT"], True), (["EDIT"], True), (["DELETE"], False), (["ENTER"], False),
                 (["DOWN"] * 22, True), (["UP"] * 3, True), (["DOWN"] * 20, True),
                 (["EDIT"], True), (["a"], True))
        for keys, rows_only in steps:
            with self.subTest(keys=" ".join(keys)):
                for key in keys:
                    self.ed_keys(key)
                self.assertEqual(self.run_to(ed["E_DRAW"], 5_000_000), 3)   # (right after the key)
                redraw = self.m.nx_peek(ed["E_REDRAW"])
                self.wait_editor()
                mine = self.tiles()
                self.ed_keys("BREAK")
                self.assertEqual(self.run_to(ed["E_DRAW"], 5_000_000), 3)
                self.assertEqual(self.m.nx_peek(ed["E_REDRAW"]), 0)
                self.wait_editor()
                self.assertEqual(redraw, 1 if rows_only else 0)
                self.assertEqual(mine, self.tiles())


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


class E2Limit(LimitTests, Editor):
    pass


class E3Save(SaveTests, Editor):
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

    def test_the_longest_name(self):
        # (the Next's names: long ones; the X1's are 8.3)
        self.power_on()
        # the longest name, without an extension: the TMP name still fits
        self.start(b"LONG\r\n")
        self.cmd("A")
        self.answer("N" * 40)                                   # the prompt takes 34
        self.assertIn("Saved 6 bytes", self.message())
        self.assertEqual((self.root / ("N" * 34)).read_bytes(), b"LONG\r\n")
        self.assertFalse(list(self.root.glob("*.TMP")) + list(self.root.glob("*.BAK")))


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
    def test_a_text_named_as_the_map_is_not_compiled(self):
        # the compiler would write SOURCE.MAP over it
        text = PROGRAM.replace(b"\n", b"\r\n")
        self.start(text, "SOURCE.MAP")
        self.cmd("C")
        self.assertIn("SOURCE.MAP is the compiler's map", self.message())
        self.assertEqual((self.root / "SOURCE.MAP").read_bytes(), text)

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


class StartupExample(Editor):
    def test_extend_r_runs_the_text_the_ide_starts_with(self):
        # K_SAMPLE (src/zxn/kernel/SESSION.ASM) is the whole text at start,
        # and EXTEND R runs it as it is: HELLO, SLANG!, then it waits for a
        # key. The model's ROM is HALTs: stand-ins for the routines GETC
        # calls; KEY_SCAN says no key (NZ) at first, then a key (Z).
        from test_compiler import parse_map
        from test_kernel import FIRST_LINE
        syms = setup()["syms"]["KERNEL"]
        image = (BUILD / "KERNEL.bin").read_bytes()
        sample = image[syms["K_SAMPLE"] - 0x6000:syms["K_SAMPLE_END"] - 0x6000]
        self.assertTrue(sample.startswith(FIRST_LINE.encode() + b"\r\n"))
        self.start()
        self.assertEqual(self.status(), {"line": 1, "col": 1, "len": len(sample), "dirty": False})
        self.assertFalse((self.root / "SOURCE.SL").exists())             # (run from memory, unsaved)
        for address, code in ((0x028E, b"\xF6\x01\xC9"),                # OR 1; RET (no key)
                              (0x031E, b"\x3E\x61\x37\xC9"),           # LD A,'a'; SCF; RET
                              (0x0333, b"\x3E\x61\xC9")):               # LD A,'a'; RET
            for i, b in enumerate(code):
                self.m.nx_rom_poke(address + i, b)
        self.cmd("R")
        self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3)
        map_text = (self.root / "SOURCE.MAP").read_bytes().decode("latin-1")
        self.m.nx_watch(parse_map(map_text)["P"]["PRT"][0])
        self.assertNotEqual(self.run_to(self.lay["RT_RETURN"], 3_000_000), 3, "it did not wait for a key")
        output = bytes(self.m.nx_watched(i) for i in range(self.m.nx_watch_len())).decode("latin-1")
        self.assertEqual(output, "HELLO, SLANG!\rPRESS A KEY")       # (shown while it waits)
        self.m.nx_rom_poke(0x028E, 0xAF)                                  # XOR A; RET (a key)
        self.m.nx_rom_poke(0x028F, 0xC9)
        self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3)
        self.assertEqual(self.m.nx_watch_len(), len(output))              # nothing more after the key
        self.m.nx_watch(65536)
        self.assertEqual(self.message().strip(), "Run ended: END")
        self.assertEqual(self.save(), sample)                            # (EXTEND S: SOURCE.SL)


if __name__ == "__main__":
    unittest.main()
