"""x1 host: the editor on the X1 (the editor of src/common/editor).
The host-independent tests are the Next's (tests/editor_common.py)."""
import re
import unittest

from editor_common import LimitTests, LineEndsTests, SaveTests
from harness import ROOT
from x1.harness_x1 import BUILD, CALL_SP, CALL_STOP, DOWN, EMM_512K, NONE, X1Machine, setup
import build

SHIFT = DOWN & ~0x02                     # flags: SHIFT held (bit1 0)
FUNC = DOWN & 0x7F                       # flags: a function key (bit7 0)
# The editor's keys as the X1 gives them (src/x1/kernel/KEYS.ASM)
X1KEYS = {"UP": (DOWN, 0x1E), "DOWN": (DOWN, 0x1F), "LEFT": (DOWN, 0x1D), "RIGHT": (DOWN, 0x1C),
          "ENTER": (DOWN, 0x0D), "DELETE": (DOWN, 0x08), "EXT": (DOWN, 0x1B), "EDIT": (DOWN, 0x0B),
          "PGUP": (SHIFT, 0x1E), "PGDN": (SHIFT, 0x1F), "BREAK": (DOWN, 0x13), "FDEL": (DOWN, 0x12)}


# A program that compiles; its second line is a comment to type into.
PROGRAM = b"//ONE\r\n//TWO\r\nMAIN()\r\n{\r\n  PRINT(\"HI\");\r\n}\r\n"
COMPILE_STEPS = 400_000_000
TURBO_MACHINE = (0x1FA2, 1, 0, 0)        # an X1turbo with its DMA (tests/x1/test_x1_turbo.py)


def setUpModule():
    setup()


class X1Editor(X1Machine):
    """The IDE as it starts: SLANGIDE.DAT with the editor. The methods the
    common tests use (tests/editor_common.py)."""

    def setUp(self):
        super().setUp()
        self.esym = build.symbols(BUILD / "EDITOR.sym")
        (self.home / "SLANGIDE.DAT").write_bytes(setup()["editor_dat"])

    @property
    def root(self):
        return self.home

    def power_on(self):
        self.emm(EMM_512K, header=True)

    def start(self, text=None, name="SOURCE.SL", **kw):
        """Start the IDE into the editor; with text, load it from NAME first.
        (With keywords: the harness's start of the machine only.)"""
        if kw or text is None and name == "SOURCE.SL" and not hasattr(self, "esym"):
            return X1Machine.start(self, **kw)
        if text is not None:
            (self.home / name).write_bytes(text)
        X1Machine.start(self)
        if getattr(self, "machine", None):
            self.m.x1_turbo(*self.machine)
        self.wait_editor()
        if text is not None:
            self.load(name)
            self.wait_editor()
        return self.screen()

    def wait_editor(self, steps=40_000_000):
        """Run until the editor waits for a key (no key down)."""
        result = self.run_editor_to("E_KEY_IDLE", steps)
        self.assertEqual(result, 3, f"the editor does not wait (PC {self.m.x1_reg(0):04X})")

    def run_editor_to(self, name, steps):
        """Run until the editor is at its label NAME -> 3 (stopped there). The
        compiler runs at the same COMP_BASE: a stop at that address counts
        only while the editor is the running component."""
        address = self.esym[name]
        self.m.x1_break_at(address)
        try:
            while True:
                start = self.m.x1_total_steps()
                result = self.m.x1_run(steps)
                steps -= self.m.x1_total_steps() - start
                if result != 3 or self.m.x1_peek(self.ksym["K_RUNNING"]) == self.lay["COMP_EDITOR"]:
                    return result
                self.m.x1_break_at(65536)
                self.m.x1_run(1)                            # (past the address)
                self.m.x1_break_at(address)
        finally:
            self.m.x1_break_at(65536)

    def press(self, code, flags=DOWN):
        """A key down until the editor takes it, then up."""
        self.wait_editor()
        self.m.x1_key(flags, code)
        self.m.x1_break_at(self.esym["E_KEY_GOT"])
        result = self.m.x1_run(10_000_000)
        self.m.x1_break_at(65536)
        self.assertEqual(result, 3, f"the key is not taken (PC {self.m.x1_reg(0):04X})")
        self.m.x1_key(NONE, 0)

    def ed_keys(self, name):
        flags, code = X1KEYS[name] if name in X1KEYS else (DOWN, ord(name))
        self.press(code, flags)

    def ed_type(self, text):
        for ch in text:
            self.press(0x0D if ch == "\n" else ord(ch))

    def cmd(self, letter):
        self.ed_keys("EXT")
        self.ed_keys(letter)

    def answer(self, text):
        for _ in range(40):
            self.ed_keys("DELETE")
        self.ed_type(text)
        self.ed_keys("ENTER")

    def load(self, name):
        self.cmd("L")
        self.ed_keys(":")
        self.answer(name)

    def screen(self):
        """The 24 rows of the text VRAM as the editor drew them (K_PRESENT)."""
        return [bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)).decode("latin-1") for r in range(24)]

    def status(self):
        self.wait_editor()
        line = self.screen()[22]
        m = re.search(r"Line (\d+) Col (\d+) Len (\d+)", line)
        return {"line": int(m.group(1)), "col": int(m.group(2)), "len": int(m.group(3)),
                "dirty": "*" in line.split(" Line")[0]}

    def message(self):
        self.wait_editor()
        return self.screen()[23]

    def save(self, name="SOURCE.SL"):
        self.cmd("S")
        self.wait_editor()
        return (self.root / name).read_bytes()


class X1LineEnds(LineEndsTests, X1Editor):
    pass


class X1Limit(LimitTests, X1Editor):
    pass


class X1Save(SaveTests, X1Editor):
    pass


class X1Only(X1Editor):
    def test_the_keys_row(self):
        """The status row's keys are the X1's (ESC), whole on the row even
        with the longest name and numbers before them (44 characters); the
        message row's words for the command key too."""
        self.start()
        self.wait_editor()
        row = self.screen()[22].rstrip()
        self.assertTrue(row.endswith("  ESC: R run S save L load Q quit"), repr(row))
        self.assertNotIn("EXTEND", row)
        host = ROOT / "src/x1/host"
        help_text = re.search(r'DB "([^"]*)"', (host / "ehost_keyhelp.inc").read_text()).group(1)
        message = re.search(r'DB "([^"]*)"', (host / "ehost_keymsg.inc").read_text()).group(1)
        self.assertLessEqual(len("NAMEXXXX.EXT* Line 65535 Col 65535 Len 65535") + len(help_text), 80)
        self.assertLessEqual(len(message), 80)
        self.ed_keys("EXT")                                      # ESC: the editor waits for the letter
        self.assertEqual(self.message().rstrip(), message)
        self.ed_keys("X")                                        # (not a command: back)
        self.wait_editor()

    def test_messages_say_esc(self):
        """ESC is the X1's command key in its messages too: neither of the
        IDE's files says EXTEND (the editor's messages of src/common/editor
        take the key's name from host/ehost_cmdkey.inc); one of them on the
        screen."""
        for name in ("SLANGIDE.COM", "SLANGIDE.DAT"):
            self.assertNotIn(b"EXTEND", (BUILD / name).read_bytes(), name)
        self.start()
        self.cmd("M")
        self.assertEqual(self.message().rstrip(), "No map yet: compile first (ESC C).")

    def test_starts_types_and_quits(self):
        self.start()
        self.ed_type("10 PRINT 1\nAB")
        self.wait_editor()
        rows = self.screen()
        self.assertTrue(rows[0].startswith("10 PRINT 1\x1f"), repr(rows[0]))    # the line end's mark (1FH)
        self.assertTrue(rows[1].startswith("AB"), repr(rows[1]))
        self.cmd("Q")
        self.wait_editor()                                      # "not saved": asked
        self.ed_keys("Y")
        self.run_to_lsx()
        self.assertEqual(self.m.x1_wboot_iff(), 1)


    def test_save_keeps_the_text_whatever_fails(self):
        # (1) ~SLCn.TMP made and written, (2) the old
        # file to ~SLBn.TMP, (3) ~SLCn.TMP to the name: there the save is
        # made, (4) ~SLBn.TMP deleted. Each BDOS call of a save fails in
        # turn (or, for the calls with a name, LSX searches the root instead
        # of the folder): before (3) the old text is under its name or in a
        # ~SLBn.TMP; after it the name has all the new text
        # (files of the same names in the drive's root stay as they were when
        # LSX reads the IDE's folder; when it searched the root instead (the
        # folder unreadable: rare, accepted), they may change)
        original, new = b"ORIGINAL\r\n", b"NEW ORIGINAL\r\n"
        functions = (0x0F, 0x10, 0x11, 0x13, 0x16, 0x17, 0x26, 0x27, 0x5F)
        top = self.disk / "A"
        roots = {"~SLC0.TMP": b"the root's work"}                   # (the save takes ~SLC1.TMP)
        for name, data in roots.items():
            (top / name).write_bytes(data)
        self.start(original)
        self.ed_type("NEW ")
        before = {f: self.m.x1_bdos_count(f) for f in functions}
        self.assertEqual(self.save(), new)
        counts = {f: self.m.x1_bdos_count(f) - before[f] for f in functions}
        self.assertTrue(all(counts[f] for f in (0x16, 0x17, 0x13, 0x26)), counts)
        cases = [("fail", f, n) for f in functions for n in range(1, counts[f] + 1)]
        cases += [("root", f, n) for f in (0x0F, 0x11, 0x13, 0x16, 0x17) for n in range(1, counts[f] + 1)]
        for kind, function, nth in cases:
            with self.subTest(kind=kind, function=hex(function), nth=nth):
                for p in list(self.root.iterdir()):
                    if p.name.upper().startswith(("~SL", "SOURCE")):
                        p.unlink()
                self.power_on()
                self.start(original)
                self.ed_type("NEW ")
                (self.m.x1_bdos_fail if kind == "fail" else self.m.x1_bdos_root_fallback)(function, nth, 1)
                self.cmd("S")
                self.wait_editor()
                self.m.x1_bdos_fail(function, 1, 0)
                self.m.x1_bdos_root_fallback(function, 1, 0)
                files = {p.name.upper(): p.read_bytes() for p in self.root.iterdir() if p.is_file()}
                kept = files.get("SOURCE.SL") == original or original in [
                    data for name, data in files.items() if name.startswith("~SLB")]
                self.assertTrue(files.get("SOURCE.SL") == new or kept, sorted(files))
                if kind == "fail":
                    self.assertEqual({p.name: p.read_bytes() for p in top.iterdir() if p.is_file()}, roots)

    def test_a_name_the_root_has_too(self):
        # the drive's root has a file of the name: the IDE's folder's file is
        # saved; the root's stays as it was
        top = self.disk / "A"
        (top / "SOURCE.SL").write_bytes(b"the root's")
        self.start(b"ORIGINAL\r\n")
        self.ed_type("NEW ")
        self.assertEqual(self.save(), b"NEW ORIGINAL\r\n")
        self.assertEqual((top / "SOURCE.SL").read_bytes(), b"the root's")
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if p.name.startswith("~")), [])

    def test_failed_closes_do_not_use_up_the_handles(self):
        # the work file's close fails at five saves in a row
        # (the kernel keeps a write handle whose close failed; the save then
        # deletes the work file: its handle is freed); then a save works
        self.start(b"ORIGINAL\r\n")
        self.ed_type("N")
        for _ in range(5):
            self.m.x1_bdos_fail(0x10, 1, 1)
            self.cmd("S")
            self.assertIn("Save failed", self.message())
        self.assertEqual(self.save(), b"NORIGINAL\r\n")

    def test_a_backup_name_the_root_has(self):
        # the root has ~SLB0.TMP: putting the original back works when the
        # new file cannot take the name; the root's file stays
        top = self.disk / "A"
        (top / "~SLB0.TMP").write_bytes(b"the root's")
        self.start(b"ORIGINAL\r\n")
        self.ed_type("NEW ")
        self.m.x1_bdos_fail(0x17, 2, 1)                     # the work file to the name
        self.cmd("S")
        self.assertIn("Save failed", self.message())
        self.assertEqual((self.root / "SOURCE.SL").read_bytes(), b"ORIGINAL\r\n")
        self.assertEqual((top / "~SLB0.TMP").read_bytes(), b"the root's")
        self.assertEqual(self.save(), b"NEW ORIGINAL\r\n")

    def test_the_new_file_and_the_old_one_both_fail_to_take_the_name(self):
        # the new file cannot take the name, and the old one
        # cannot get it back: both stay, and the message says where
        self.start(b"ORIGINAL\r\n")
        self.ed_type("NEW ")
        self.m.x1_bdos_fail(0x17, 2, 2)                     # the install, then the putting back
        self.cmd("S")
        message = self.message()
        self.assertIn("old text is in ~SLB0.TMP, the new in ~SLC0.TMP", message)
        self.assertFalse((self.root / "SOURCE.SL").exists())
        self.assertEqual((self.root / "~SLB0.TMP").read_bytes(), b"ORIGINAL\r\n")
        self.assertEqual((self.root / "~SLC0.TMP").read_bytes(), b"NEW ORIGINAL\r\n")

    def test_failed_closes_and_deletes_do_not_use_up_the_handles(self):
        # the work file's close and its delete both fail, five
        # saves in a row: the stale handles are taken back; then a save works
        self.start(b"ORIGINAL\r\n")
        self.ed_type("N")
        for _ in range(5):
            self.m.x1_bdos_fail(0x10, 1, 99)
            self.m.x1_bdos_fail(0x13, 1, 99)
            self.cmd("S")
            self.assertIn("Save failed", self.message())
            self.m.x1_bdos_fail(0x10, 1, 0)
            self.m.x1_bdos_fail(0x13, 1, 0)
        self.assertEqual(self.save(), b"NORIGINAL\r\n")

    def test_the_longest_folder(self):
        # the IDE's folder at 48 characters (the editor's paths
        # are "X:", it, "/" and an 8.3 name in 63): the editor loads and
        # saves there; 49: not taken
        parts = [f"D{i}{i}{i}{i}{i}{i}{i}" for i in range(5)]
        for last, ok in (("AB", True), ("ABC", False)):
            with self.subTest(length=len("".join("\\" + p for p in parts + [last]))):
                folder = self.disk / "A"
                for p in parts + [last]:
                    folder = folder / p
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "SLANGIDE.DAT").write_bytes(setup()["editor_dat"])
                (folder / "LONG.SL").write_bytes(b"LONG\r\n")
                path = "".join("\\" + p for p in parts + [last])
                X1Machine.start(self, cmdline=path)
                if not ok:
                    self.run_to_lsx()
                    self.assertIn("folder is not there", self.console())
                    continue
                self.wait_editor()
                self.load("LONG.SL")
                self.wait_editor()
                self.assertIn("Loaded 6 bytes", self.message())
                self.ed_type("Z")
                self.cmd("S")
                self.wait_editor()
                self.assertEqual((folder / "LONG.SL").read_bytes(), b"ZLONG\r\n")

    def test_break_leaves_the_filer(self):
        self.start()
        self.cmd("L")
        self.wait_editor()
        self.assertTrue(self.screen()[22].startswith("FILES"))
        self.ed_keys("BREAK")                                   # 13H
        self.wait_editor()
        self.assertFalse(self.screen()[22].startswith("FILES"))

    def test_function_keys_and_letters(self):
        # F3 is EXTEND S; the same codes without the
        # function key's flag are q-u, typed
        self.start(b"X\r\n", "F.SL")
        self.press(0x71, DOWN)                                  # q
        self.press(0x75, DOWN)                                  # u
        self.press(0x73, FUNC)                                  # F3: save
        self.wait_editor()
        self.assertIn("Saved", self.screen()[23])
        self.assertEqual((self.root / "F.SL").read_bytes(), b"quX\r\n")

    def test_the_marks(self):
        self.start(b"A\tB\r\nC")
        row = self.screen()[0]
        self.assertEqual(row[:4], "A\x1cB\x1f", repr(row))          # TAB: 1CH, the line end: 1FH

    def test_a_component_away_and_back(self):
        # EXTEND C (the compiler): back in the
        # editor; the text and the cursor as they were (the editor's data
        # went back to its page and came again)
        self.start(PROGRAM)
        self.to_comment()
        status = self.status()
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(self.status(), status)
        self.assertIn("Compiled. No errors.", self.screen()[23])
        self.ed_type("Y")
        self.assertEqual(self.save(), PROGRAM.replace(b"//TWO", b"//ZYTWO"))

    def to_comment(self):
        """Into the second line's comment, and a Z typed there."""
        self.ed_keys("DOWN")
        self.ed_keys("RIGHT")
        self.ed_keys("RIGHT")
        self.ed_type("Z")

    def test_a_page_line_stops_the_compile(self):
        # //#PAGE is Next's; on the X1 R and C stop with a
        # message (no compile); a line that only contains it goes on
        for key in "RC":
            with self.subTest(key=key):
                self.start(b"// x //#PAGE 30 D.BIN\r\n//#PAGE 30 D.BIN\r\nVAR A;\r\n")
                self.cmd(key)
                self.wait_editor()
                self.assertIn("//#PAGE: not available on this target.", self.screen()[23])

    def test_a_damaged_editor_page(self):
        # the editor's first page in the storage damaged: read again from
        # SLANGIDE.DAT, the editor's data kept (the file's
        # name, "not saved", the cursor); that damaged too: back to LSX
        self.start(PROGRAM, "F.SL")
        self.to_comment()
        status = self.status()
        self.assertTrue(status["dirty"])
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_EDIT0"]
        at = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.m.x1_emm_poke(at + 3, ord("X"))                     # its mark
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(self.status(), status)
        self.assertTrue(self.screen()[22].startswith("F.SL"), self.screen()[22])
        self.ed_type("Y")
        self.assertEqual(self.save("F.SL"), PROGRAM.replace(b"//TWO", b"//ZYTWO"))
        self.m.x1_emm_poke(at + 3, ord("X"))
        (self.home / "SLANGIDE.DAT").unlink()
        self.cmd("C")
        self.run_to_lsx(COMPILE_STEPS)
        self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8)), self.page0)
        self.assertEqual(self.m.x1_wboot_iff(), 1)

    def test_a_keys_time(self):
        # 4: a key typed until the screen is shown again, at
        # 4 MHz; the model has no waits (the EMM's and the VRAM's). Only
        # the cursor's row and the bars are drawn and go to the VRAM
        # (was all 24 rows, 155 ms): about 26 ms. Now only the cells
        # that changed; timed from the key taken (E_KEY_GOT) to the screen
        # out (X_PRESENT's end), without the wait for the next frame: about
        # 18 ms. (A guard against it getting slower.)
        self.start(b"".join(b"%02d PRINT \"A LINE OF THE TEXT\";\r\n" % i for i in range(40)))
        times = []
        for ch in "ab":
            self.wait_editor()
            self.m.x1_key(DOWN, ord(ch))
            self.assertEqual(self.run_editor_to("E_KEY_GOT", 50_000_000), 3)
            before = self.m.x1_cycles()
            self.m.x1_key(NONE, 0)
            self.m.x1_run(1)
            self.assertEqual(self.run_editor_to("X_PRESENT_DONE", 50_000_000), 3)
            times.append(self.m.x1_cycles() - before)
        ms = max(times) / 4000
        print(f"\n[x1] a key typed to the screen shown: {ms:.1f} ms ({max(times)} T)")
        self.assertLess(ms, 25)

    def test_load_by_name_and_folders(self):
        # L, ':' and a name: loaded; the filer's list is
        # empty; another folder is not taken
        (self.root / "THIRD.SL").write_bytes(b"THREE\r\n")
        self.start()
        self.load("THIRD.SL")
        self.assertIn("Loaded 7 bytes", self.message())
        self.assertTrue(self.screen()[0].startswith("THREE"))



class X1Filer(X1Editor):
    """The filer in other folders (the kernel's current folder and
    paths: src/x1/kernel/FOLDER.ASM)."""

    def setUp(self):
        super().setUp()
        self.work = self.disk / "A" / "WORK"
        self.work.mkdir()
        (self.work / "PROG.SL").write_bytes(b"MAIN()\r\nBEGIN\r\nEND;\r\n")
        (self.home / "PROG.SL").write_bytes(b"HOME'S\r\n")

    def filer_at(self, path):
        self.start()
        self.cmd("L")
        self.ed_keys(":")
        self.answer(path)
        self.wait_editor()

    def test_open_and_save_there(self):
        self.filer_at("A:/WORK/PROG.SL")
        self.assertIn("Loaded", self.message())
        self.ed_type("X")
        self.cmd("S")
        self.wait_editor()
        self.assertEqual((self.work / "PROG.SL").read_bytes(), b"XMAIN()\r\nBEGIN\r\nEND;\r\n")
        self.assertEqual((self.home / "PROG.SL").read_bytes(), b"HOME'S\r\n")

    def test_compile_there(self):
        # the map and the compile go with the file's folder; after it too
        self.filer_at("A:/WORK/PROG.SL")
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Compiled", self.screen()[23])
        self.assertTrue((self.work / "SOURCE.MAP").read_bytes().startswith(b"SLANG map"))
        self.assertFalse((self.home / "SOURCE.MAP").exists())
        self.ed_type("Y")
        self.cmd("S")
        self.wait_editor()
        self.assertTrue((self.work / "PROG.SL").read_bytes().startswith(b"Y"))

    def one_file(self):
        (self.work / "PROG.SL").unlink()
        (self.work / "ONLY.TXT").write_bytes(b"only")
        self.filer_at("A:/WORK")
        self.assertTrue(any("ONLY.TXT" in row for row in self.screen()))
        self.ed_keys("DOWN")                               # (".." first)

    def test_delete_there(self):
        self.one_file()
        self.ed_keys("D")
        self.ed_keys("Y")
        self.wait_editor()
        self.assertFalse((self.work / "ONLY.TXT").exists())

    def test_rename_there(self):
        self.one_file()
        self.ed_keys("R")
        self.answer("NEW.TXT")
        self.wait_editor()
        self.assertEqual((self.work / "NEW.TXT").read_bytes(), b"only")
        self.assertFalse((self.home / "NEW.TXT").exists())

    def test_move_to_another_folder(self):
        # LSX's 17H does not move between folders: copied, checked, deleted
        self.one_file()
        self.ed_keys("M")
        self.answer("A:/SLANGIDE")
        self.wait_editor()
        self.assertEqual((self.home / "ONLY.TXT").read_bytes(), b"only")
        self.assertFalse((self.work / "ONLY.TXT").exists())

    def test_move_to_the_folder_by_another_spelling(self):
        # "WORK." is refused: the file is not lost
        self.one_file()
        self.ed_keys("M")
        self.answer("A:/WORK./ONLY.TXT")
        self.wait_editor()
        if "(Y/N)" in self.message():                     # (overwrite? yes)
            self.ed_keys("Y")
            self.wait_editor()
        self.assertEqual((self.work / "ONLY.TXT").read_bytes(), b"only")

    def test_move_in_the_folder_is_a_rename(self):
        # one folder: 17H, no work file made
        self.one_file()
        made = self.m.x1_bdos_count(0x16)
        self.ed_keys("M")
        self.answer("A:/WORK/MOVED.TXT")
        self.wait_editor()
        self.assertEqual((self.work / "MOVED.TXT").read_bytes(), b"only")
        self.assertFalse((self.work / "ONLY.TXT").exists())
        self.assertEqual(self.m.x1_bdos_count(0x16), made)


    # A name the IDE's folder has too, in another folder. LSX's 17H looks for
    # the new name in the folder FCB+30-31 names (its NAME: FCB+16 as an FCB),
    # 0 being LSX's current folder, which is the IDE's: the kernel puts the
    # folder there as at FCB+0EH, or the rename is refused as "there" (a copy
    # not put in place, a save left in ~SLB0.TMP and ~SLC0.TMP)

    def home_file(self, name, data=b"LINE\r\n"):
        """name in the IDE's folder, the filer there with it chosen."""
        (self.home / name).write_bytes(data)
        self.filer_at("A:/SLANGIDE")
        rows = self.screen()
        at = [i for i, row in enumerate(rows) if row.startswith(name)]
        self.assertEqual(len(at), 1, rows)
        for _ in range(at[0]):
            self.ed_keys("DOWN")

    def test_copy_to_the_root_a_name_home_has(self):
        self.home_file("LINE.SL")
        self.ed_keys("C")
        self.answer("/")
        self.wait_editor()
        self.assertIn("Done.", self.message())
        self.assertEqual((self.disk / "A" / "LINE.SL").read_bytes(), b"LINE\r\n")
        self.assertEqual((self.home / "LINE.SL").read_bytes(), b"LINE\r\n")
        self.assertEqual(sorted(p.name for p in (self.disk / "A").iterdir() if p.name.startswith("~")), [])

    def test_copy_to_a_folder_a_name_home_has(self):
        self.home_file("LINE.SL")
        self.ed_keys("C")
        self.answer("A:/WORK")
        self.wait_editor()
        self.assertIn("Done.", self.message())
        self.assertEqual((self.work / "LINE.SL").read_bytes(), b"LINE\r\n")
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), ["LINE.SL", "PROG.SL"])

    def test_save_in_the_root_a_name_home_has(self):
        (self.disk / "A" / "PROG.SL").write_bytes(b"ROOT'S\r\n")
        self.filer_at("A:/PROG.SL")
        self.assertIn("Loaded", self.message())
        self.ed_type("X")
        self.cmd("S")
        self.wait_editor()
        self.assertNotIn("failed", self.message())
        self.assertEqual((self.disk / "A" / "PROG.SL").read_bytes(), b"XROOT'S\r\n")
        self.assertEqual((self.home / "PROG.SL").read_bytes(), b"HOME'S\r\n")
        self.assertEqual(sorted(p.name for p in (self.disk / "A").iterdir() if p.name.startswith("~")), [])

    def test_rename_there_to_a_name_home_has(self):
        (self.home / "NEW.TXT").write_bytes(b"home")
        self.one_file()
        self.ed_keys("R")
        self.answer("NEW.TXT")
        self.wait_editor()
        self.assertEqual((self.work / "NEW.TXT").read_bytes(), b"only")
        self.assertFalse((self.work / "ONLY.TXT").exists())
        self.assertEqual((self.home / "NEW.TXT").read_bytes(), b"home")


class X1Redraw(X1Editor):
    """After a key the editor draws only the cursor's rows when it
    can (E_REDRAW). What is shown is the same as when it draws everything."""

    TEXT = b"".join(b"%02d PRINT \"A LINE OF THE TEXT\";\r\n" % i for i in range(40)) + \
        b"40 " + b"X" * 120 + b"\r\n41 END\r\n"

    def shown(self):
        return [(bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)),
                 bytes(self.m.x1_avram(r * 80 + c) for c in range(80))) for r in range(24)]

    def after(self, text, keys, whole=False):
        """The text, the keys; the last key's drawing (whole: E_REDRAW made 0
        first) -> (the screen, E_REDRAW as E_DRAW found it)."""
        self.start(text)
        for name in keys[:-1]:
            self.ed_keys(name)
        name = keys[-1]
        flags, code = X1KEYS[name] if name in X1KEYS else (DOWN, ord(name))
        self.press(code, flags)
        self.m.x1_break_at(self.esym["E_DRAW"])
        self.assertEqual(self.m.x1_run(10_000_000), 3)
        self.m.x1_break_at(65536)
        redraw = self.m.x1_peek(self.esym["E_REDRAW"])
        if whole:
            self.m.x1_poke(self.esym["E_REDRAW"], 0)
        self.wait_editor()
        return self.shown(), redraw

    def same_as_whole(self, text, keys, rows_only):
        mine, redraw = self.after(text, keys)
        whole, _ = self.after(text, keys, whole=True)
        self.assertEqual(redraw, 1 if rows_only else 0, keys)
        for row, (a, b) in enumerate(zip(mine, whole)):
            self.assertEqual(a, b, f"{keys}: row {row}")

    def test_the_same_as_drawing_everything(self):
        to = ["DOWN"] * 3 + ["RIGHT"] * 4
        for keys, rows_only in ((to + ["a"], True), (to + ["DELETE"], True), (to + ["FDEL"], True),
                                (to + ["LEFT"], True), (to + ["RIGHT"], True), (to + ["UP"], True),
                                (to + ["DOWN"], True), (to + ["EDIT"], True), (to + ["PGDN"], True),
                                (["DOWN"] * 3 + ["DELETE"], False),             # joins two lines
                                (to + ["EDIT", "FDEL"], False),                 # the line end goes
                                (to + ["ENTER"], False),
                                (["DOWN"] * 21 + ["DOWN"], True),              # scrolls: whole all the same
                                (["DOWN"] * 21 + ["DOWN", "UP", "UP"], True),
                                (["DOWN"] * 40 + ["EDIT"], True),              # the long line: across
                                (["DOWN"] * 40 + ["EDIT", "a"], True),
                                (["DOWN"] * 40 + ["EDIT", "EDIT"], True)):
            with self.subTest(keys=" ".join(keys)):
                self.same_as_whole(self.TEXT, keys, rows_only)

    def test_cr_and_lf_coming_together(self):
        # A CR X LF B: X deleted (BS or DEL) makes CR LF one line
        # end, one line less; a character typed between them, one more: the
        # screen whole
        text = b"A\rX\nB\r\nC\r\n"
        for keys in (["DOWN", "RIGHT", "DELETE"], ["DOWN", "FDEL"]):
            with self.subTest(keys=" ".join(keys)):
                self.same_as_whole(text, keys, False)
        # after the join the cursor is at the end of the line above (not
        # inside the CR LF), and the moves after it draw only its rows, the
        # same as drawn whole
        for keys, row in ((["DOWN", "FDEL", "RIGHT"], 1), (["DOWN", "RIGHT", "DELETE", "RIGHT"], 1),
                          (["DOWN", "FDEL", "Y"], 0), (["DOWN", "FDEL", "DOWN", "DOWN"], 2)):
            with self.subTest(keys=" ".join(keys)):
                self.same_as_whole(text, keys, True)
                status = self.screen()[22]
                self.assertIn(f"Line {row + 1} ", status)

    def test_line_ends_meeting_after_other_edits(self):
        # a line end deleted between a CR and an LF (DEL, BS),
        # an LF typed after a lone CR (Enter in an LF text): the cursor's
        # line is counted again, and the next keys draw only their rows,
        # the same as drawn whole
        for text, keys, line in ((b"A\r\r\n\n", ["DOWN", "FDEL", "RIGHT"], 2),
                                 (b"A\r\r\n\n", ["DOWN", "DOWN", "DELETE", "RIGHT"], 2),
                                 (b"A\nB\rC", ["DOWN", "DOWN", "ENTER", "X"], 3),
                                 (b"A\nB\rC", ["DOWN", "DOWN", "ENTER", "UP"], 2)):
            with self.subTest(text=text, keys=" ".join(keys)):
                self.same_as_whole(text, keys, True)
                self.assertIn(f"Line {line} ", self.screen()[22])

    def test_line_ends_meeting_at_the_top(self):
        # Enter's LF meets the CR at the end of the line
        # above the screen's top: the top row is still that line's text, and
        # typing on it draws only its row, the same as drawn whole
        text = b"A\nB\r" + b"C\n" * 24
        keys = ["DOWN"] * 23 + ["UP"] * 21
        self.same_as_whole(text, keys + ["ENTER"], False)
        self.assertTrue(self.screen()[0].startswith("C"), self.screen()[0])
        self.assertIn("Line 3 ", self.screen()[22])
        self.same_as_whole(text, keys + ["ENTER", "X"], True)
        self.assertTrue(self.screen()[0].startswith("XC"), self.screen()[0])

    def test_line_ends_meeting_in_a_long_text(self):
        # the line is not counted again from the text: the
        # key that joins them takes a whole redraw (about 110 ms) after
        # 20,000 lines as at the top (counting them took seconds)
        self.start(b"x\n" * 20000 + b"A\rX\nB")
        self.cmd("G")
        self.answer("20002")
        self.wait_editor()
        self.assertIn("Line 20002 ", self.screen()[22])
        before = self.m.x1_cycles()
        self.ed_keys("FDEL")
        self.wait_editor()
        ms = (self.m.x1_cycles() - before) / 4000
        self.assertIn("Line 20001 ", self.screen()[22])
        self.assertLess(ms, 250)

    def marked_rows(self, keys):
        self.start(self.TEXT)
        for name in keys[:-1]:
            self.ed_keys(name)
        flags, code = X1KEYS[keys[-1]] if keys[-1] in X1KEYS else (DOWN, ord(keys[-1]))
        self.press(code, flags)
        self.assertEqual(self.run_editor_to("X_PRESENT", 10_000_000), 3)   # (the editor's own)
        bits = int.from_bytes(bytes(self.m.x1_peek(self.ksym["S_DIRTY"] + i) for i in range(3)), "little")
        return [r for r in range(24) if bits >> r & 1]

    def test_only_the_rows_that_change_go_to_the_vram(self):
        # a move puts the two cursor cells out itself (no row), the
        # message row is not drawn again while it stays blank
        self.assertEqual(self.marked_rows(["DOWN"] * 3 + ["a"]), [3, 22])
        self.assertEqual(self.marked_rows(["DOWN"] * 3 + ["DOWN"]), [22])
        self.assertEqual(self.marked_rows(["DOWN"] * 3 + ["ENTER"]), list(range(23)))   # (row 23 blank still)

    def test_typing_on_the_last_row_keeps_up(self):
        # 21 full rows above (80 characters each), the cursor on
        # the 22nd: each key until the screen is shown, under the repeat's 60 ms
        text = b"".join(b"%02d" % i + b"Y" * 77 + b"\r\n" for i in range(30))
        self.start(text)
        for _ in range(21):
            self.ed_keys("DOWN")
        for _ in range(10):
            self.ed_keys("RIGHT")
        times = []
        for ch in "abcdefghij":
            self.wait_editor()
            before = self.m.x1_cycles()
            self.press(ord(ch))
            self.wait_editor()
            times.append(self.m.x1_cycles() - before)
        ms = max(times) / 4000
        print(f"\n[x1] a key typed on the last row: {ms:.1f} ms")
        self.assertEqual(self.screen()[21][2:22], "YYYYYYYYabcdefghijYY")
        self.assertLess(ms, 60)


    def vram_and_copy(self):
        """The 24 rows: as the VRAM shows them, and as the copy says (its
        attributes made the X1's by the kernel's S_ATTRS)."""
        shadow, attrs = self.lay["SCR_SHADOW"], self.ksym["S_ATTRS"]
        table = [self.m.x1_peek(attrs + i) for i in range(32)]
        cell = lambda r, c, i: self.m.x1_peek(shadow + 160 * r + 2 * c + i)
        return self.shown(), [(bytes(cell(r, c, 0) for c in range(80)),
                               bytes(table[cell(r, c, 1) & 31] for c in range(80))) for r in range(24)]

    def test_the_vram_is_the_copy(self):
        # 1: X_PRESENT puts out only the cells not as its mirror
        # says; after keys of each kind every cell of the VRAM is the copy's
        self.start(self.TEXT)
        for keys in (["DOWN"] * 3 + ["RIGHT"] * 4, ["a", "b"], ["DELETE"], ["ENTER"], ["UP"], ["LEFT"] * 3,
                     ["PGDN"], ["DOWN"] * 25, ["EDIT"], ["PGUP"], ["FDEL"]):
            for key in keys:
                self.ed_keys(key)
            self.wait_editor()
            shown, copy = self.vram_and_copy()
            for row, (a, b) in enumerate(zip(shown, copy)):
                self.assertEqual(a, b, f"{keys}: row {row}")

    def test_the_attributes_are_the_kernels(self):
        # X_PRESENT's table (X_ATTRTAB, EX1's X_ATTRS copied at
        # E_ENTER; the kernel has no room to give its address) is
        # the kernel's S_ATTRS
        self.start(self.TEXT)
        mine, kernels = self.lay["X_ATTRTAB"], self.ksym["S_ATTRS"]
        self.assertEqual([self.m.x1_peek(mine + i) for i in range(32)],
                         [self.m.x1_peek(kernels + i) for i in range(32)])

    def test_a_move_puts_out_few_cells(self):
        # 3: a move on the screen puts out the two cells of the
        # cursor and the status's digits (was the rows, each 160 OUTs)
        self.start(self.TEXT)
        for key in ["DOWN"] * 11 + ["RIGHT"] * 12:
            self.ed_keys(key)
        self.wait_editor()
        self.m.x1_row_writes_reset()
        self.ed_keys("DOWN")
        self.wait_editor()
        writes = {r: self.m.x1_row_writes(r) for r in range(25) if self.m.x1_row_writes(r)}
        print(f"\n[x1] a move down: OUTs by row {writes}")
        self.assertEqual(writes.get(11), 1)                 # (the attribute back)
        self.assertEqual(writes.get(12), 1)                 # (the cursor)
        self.assertLessEqual(set(writes), {11, 12, 22})
        self.assertLessEqual(sum(writes.values()), 12)

    def test_the_kernels_screen_in_ex1(self):
        # a cell the editor shows (A) drawn as B by the
        # kernel (as EX1's K_PUTS would: the copy B, K_PRESENT, the copy A
        # again). After X_EX1 the next X_PRESENT puts A out again; without it
        # the mirror says A and B stays (what X_EX1's mark is for).
        for ex1 in (False, True):
            with self.subTest(ex1=ex1):
                self.start(self.TEXT)
                shadow, dirty = self.lay["SCR_SHADOW"], self.ksym["S_DIRTY"]
                a = self.m.x1_peek(shadow)
                self.m.x1_poke(shadow, ord("B"))
                for i in range(3):
                    self.m.x1_poke(dirty + i, 0xFF)
                self.call("K_PRESENT")
                self.assertEqual(self.m.x1_tvram(0), ord("B"))
                self.m.x1_poke(shadow, a)
                if ex1:                                     # (EX1's entry 13: the screen
                    self.assertEqual(self.m.x1_call(        #  after a run, as X_SCRBACK)
                        self.esym["X_EX1"], 13 << 8, 0, 0, 0, CALL_SP, CALL_STOP, 5_000_000), 3)
                self.assertEqual(self.m.x1_call(self.esym["X_PRESENT"], 0, 0, 0, 0, CALL_SP, CALL_STOP,
                                                5_000_000), 3)
                self.assertEqual(self.m.x1_tvram(0), a if ex1 else ord("B"))

    def test_the_kernel_does_not_present_in_the_editor(self):
        # from E_ENTER on, while the editor runs, the
        # kernel's K_PRESENT is not called (X_PRESENT's mirror stays true)
        self.start(self.TEXT)
        self.m.x1_prof(1)
        for key in ["DOWN"] * 3 + ["RIGHT"] * 2 + ["a", "ENTER", "DELETE", "PGDN", "PGUP", "UP", "EDIT", "EDIT"]:
            self.ed_keys(key)
        self.cmd("F")
        self.answer("LINE")
        self.save()
        self.load("SOURCE.SL")
        self.wait_editor()
        self.assertGreater(self.m.x1_prof_at(self.esym["X_PRESENT"]), 0)
        self.assertEqual(self.m.x1_prof_at(self.ksym["K_PRESENT"]), 0)
        self.m.x1_prof(0)

    # ---- a line's scroll moves the rows (EX1's X_SCROLLGO) ----

    @staticmethod
    def unlike_text(lines=60, seed=2):
        """Lines of unlike text: tabs, empty lines, some longer than the screen."""
        import random
        rand = random.Random(seed)
        chars = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz();=+0123456789\t"
        return b"".join(bytes(rand.choice(chars) for _ in range(rand.choice((0, 5, 30, 79, 80, 81, 120))))
                        + b"\r\n" for _ in range(lines))

    def scrolled(self, text, keys, whole=False, poke=None):
        """As after(): the last key's screen (VRAM, the copy, the mirror),
        E_ROWPOS, and whether E_DRAW_ALL drew its rows (not moved: EX1).
        poke(): run just before the last key's E_DRAW."""
        self.start(text)
        for name in keys[:-1]:
            self.ed_keys(name)
        self.wait_editor()
        flags, code = X1KEYS[keys[-1]] if keys[-1] in X1KEYS else (DOWN, ord(keys[-1]))
        self.press(code, flags)
        self.m.x1_break_at(self.esym["E_DRAW"])
        self.assertEqual(self.m.x1_run(10_000_000), 3)
        self.m.x1_break_at(65536)
        if whole:
            self.m.x1_poke(self.esym["E_REDRAW"], 0)
        if poke:
            poke()
        self.m.x1_prof(1)
        self.wait_editor()
        drawn = self.m.x1_prof_at(self.esym["E_DRAW_ROW"]) > 0
        self.m.x1_prof(0)
        shadow, mirror = self.lay["SCR_SHADOW"], self.lay["SCR_MIRROR"]
        copy = bytes(self.m.x1_peek(shadow + i) for i in range(24 * 160))
        self.assertEqual(bytes(self.m.x1_peek(mirror + i) for i in range(24 * 160)), copy, "the mirror")
        shown, as_copy = self.vram_and_copy()
        self.assertEqual(shown, as_copy, "the VRAM")
        rowpos = [self.m.x1_peek(self.esym["E_ROWPOS"] + 2 * r) | self.m.x1_peek(self.esym["E_ROWPOS"] + 2 * r + 1) << 8
                  for r in range(22)]
        return shown, rowpos, drawn

    def test_a_scroll_moves_the_rows(self):
        # down and up a line, on the turbo (the DMA moves the copy,
        # the mirror and the VRAM) and without the DMA (the copy by LDIR, the
        # rows compared): the screen, the copy, the mirror and E_ROWPOS as
        # when drawn whole; E_DRAW_ALL did not draw its rows; the moves after
        # it (E_ROWPOS kept) the same as drawn whole
        unlike = self.unlike_text()
        cases = (("down", ["DOWN"] * 22), ("down, more", ["DOWN"] * 30), ("down to the end", ["DOWN"] * 62),
                 ("down, a column in", ["RIGHT"] * 3 + ["DOWN"] * 25), ("up", ["DOWN"] * 30 + ["UP"] * 9),
                 ("up, more", ["DOWN"] * 30 + ["UP"] * 25), ("then a move", ["DOWN"] * 25 + ["UP", "UP"]),
                 ("then down again", ["DOWN"] * 30 + ["UP"] * 25 + ["DOWN"] * 25))
        for machine in (TURBO_MACHINE, None):
            self.machine = machine
            for name, keys in cases:
                with self.subTest(machine=bool(machine), case=name):
                    mine, rowpos, drawn = self.scrolled(unlike, keys)
                    whole, whole_rowpos, _ = self.scrolled(unlike, keys, whole=True)
                    for row, (a, b) in enumerate(zip(mine, whole)):
                        self.assertEqual(a, b, f"row {row}")
                    self.assertEqual(rowpos, whole_rowpos)
                    if keys[-1] == "DOWN" and name != "down to the end" or name.startswith("up"):
                        self.assertFalse(drawn, "moved, not drawn")
        self.machine = None

    def test_a_scroll_not_moved(self):
        # E_DRAW_ALL draws every row when the
        # view moved but not only by the cursor's line: a typed ENTER at the
        # bottom (the length changes), the view to the right (a long line's
        # end, then down), the cursor's row not as before (made so), a row
        # with a change not yet shown (made so). The screen as drawn whole.
        unlike = self.unlike_text()
        sym = self.esym
        def other_row():
            self.m.x1_poke(sym["E_LASTCURROW"], 20)
        def pending():
            shadow = self.lay["SCR_SHADOW"] + 5 * 160 + 2 * 10
            self.m.x1_poke(shadow, ord("Q"))
            dirty = self.m.x1_peek(self.esym["X_DIRTYAT"]) | self.m.x1_peek(self.esym["X_DIRTYAT"] + 1) << 8
            self.m.x1_poke(dirty, self.m.x1_peek(dirty) | 1 << 5)
        long = b"".join(b"%02d SHORT\r\n" % i for i in range(21)) + b"21 " + b"L" * 150 + b"\r\n" + \
            b"".join(b"%02d SHORT\r\n" % i for i in range(22, 40))
        for machine in (TURBO_MACHINE, None):
            self.machine = machine
            for name, text, keys, poke in (("ENTER", unlike, ["DOWN"] * 21 + ["END", "ENTER"], None),
                                           ("the view right", long, ["DOWN"] * 21 + ["END", "DOWN"], None),
                                           ("the cursor's row", unlike, ["DOWN"] * 22, other_row),
                                           ("a row not shown", unlike, ["DOWN"] * 22, pending)):
                if "END" in keys:
                    keys = [k for k in keys if k != "END"]
                    keys = keys[:-1] + ["RIGHT"] * 150 + keys[-1:] if name == "the view right" else keys
                with self.subTest(machine=bool(machine), case=name):
                    mine, rowpos, drawn = self.scrolled(text, keys, poke=poke)
                    self.assertTrue(drawn, "drawn whole")
                    if poke is None:
                        whole, whole_rowpos, _ = self.scrolled(text, keys, whole=True)
                        self.assertEqual(mine, whole)
                        self.assertEqual(rowpos, whole_rowpos)
        self.machine = None

    def test_a_scroll_keeps_ex1(self):
        # EX1 is read at E_ENTER (E_PALETTE) and kept:
        # scrolls do not read it again. EX1 read again and its mark not found
        # (its page damaged): the next scroll draws whole, the screen right
        self.machine = TURBO_MACHINE
        text = self.unlike_text()
        self.start(text)
        self.assertEqual(self.m.x1_peek(self.esym["X_EX1HERE"]), 1)
        self.assertEqual(self.m.x1_peek(self.esym["X_SCRDMAOK"]), 1)      # (the turbo's DMA tried: good)
        for _ in range(21):
            self.ed_keys("DOWN")
        self.m.x1_prof(1)
        for _ in range(5):
            self.ed_keys("DOWN")
        self.wait_editor()
        self.assertEqual(self.m.x1_prof_at(self.esym["X_EX1"]), 0)
        self.assertEqual(self.m.x1_prof_at(self.esym["E_DRAW_ROW"]), 0)
        self.m.x1_prof(0)
        a, _, _, _, hl = self.call("EM_PAGEADDR", de=self.lay["PG_EX1"])
        mark = (a << 16 | hl) + 9
        self.m.x1_emm_poke(mark, ord("X"))
        for i in range(32):                                 # (as a program could leave it)
            self.m.x1_poke(self.lay["X_ATTRTAB"] + i, 0x55)
        self.cmd("V")                                       # the program's screen, a key: E_PALETTE
        self.ed_keys("ENTER")
        self.wait_editor()
        self.assertEqual(self.m.x1_peek(self.esym["X_EX1HERE"]), 0)
        self.assertEqual(self.m.x1_peek(self.esym["X_ATTROK"]), 0)
        self.m.x1_prof(1)
        self.ed_keys("DOWN")
        self.wait_editor()
        self.assertGreater(self.m.x1_prof_at(self.esym["E_DRAW_ROW"]), 0)
        self.m.x1_prof(0)
        for key in ("DOWN", "UP", "RIGHT", "a", "DELETE"):  # (moves and edits: the cursor's
            self.ed_keys(key)                               #  cell as the kernel's table says)
            self.wait_editor()
            self.assertEqual(self.m.x1_peek(self.esym["X_MIRRORED"]), 0)
            shown, copy = self.vram_and_copy()
            self.assertEqual(shown, copy, key)
        self.machine = None

    def test_a_scroll_with_a_bad_dma(self):
        # a DMA that moves a byte less, more, loses its
        # 100th write to the RAM (the model's faults the kernel's probe
        # rejects), loses its 1000th (past the kernel's 512), or its writes to
        # the attribute VRAM: the scroll's try finds it (X_SCRDMAOK 2) and
        # moves the copy by LDIR; the screen right after scrolls down and up.
        # One whose addresses never go down: the IDE starts (the
        # scroll up never uses the DMA), and its scrolls are right. One whose
        # addresses set to go up go down (found on 16 bytes in a free
        # place before the rows are tried), one that reads the text VRAM
        # from the attribute VRAM (the fill differs in each plane)
        text = self.unlike_text()
        for exact in (1, 2, 3, 5, 6, 7, 8, 9):
            with self.subTest(exact=exact):
                self.machine = (0x1FA2, 1, 0, exact)
                self.start(text)
                self.assertEqual(self.m.x1_peek(self.esym["X_SCRDMAOK"]), 1 if exact == 7 else 2)
                for key in ["DOWN"] * 30 + ["UP"] * 25:
                    self.ed_keys(key)
                self.wait_editor()
                shown, copy = self.vram_and_copy()
                self.assertEqual(shown, copy)
        self.machine = None

    def test_a_scroll_up_never_by_the_dma(self):
        # on the turbo the scroll down a line moves by the
        # DMA, the scroll up (the addresses going down) by LDDR
        self.machine = TURBO_MACHINE
        self.start(self.unlike_text())
        for _ in range(30):
            self.ed_keys("DOWN")
        self.wait_editor()
        x_dma = build.symbols(BUILD / "EX1.sym")["X_DMA"]  # (EX1's: not the kernel's EMM's)
        self.m.x1_prof(1)
        for _ in range(25):
            self.ed_keys("UP")
        self.wait_editor()
        self.assertEqual(self.m.x1_prof_at(x_dma), 0)
        for _ in range(26):
            self.ed_keys("DOWN")
        self.wait_editor()
        self.assertGreater(self.m.x1_prof_at(x_dma), 0)
        self.m.x1_prof(0)
        shown, copy = self.vram_and_copy()
        self.assertEqual(shown, copy)
        self.machine = None

    def test_the_dma_try_leaves_nothing_shown(self):
        # the first E_ENTER tries the scroll's moves on the copy
        # and the VRAM (rows 0-21), then shows the copy blank again: at
        # E_KEYSUP (a key still down from a start-up question) rows 0-21 are
        # spaces in white
        self.machine = TURBO_MACHINE
        X1Machine.start(self)
        self.m.x1_turbo(*TURBO_MACHINE)
        self.assertEqual(self.run_editor_to("E_KEYSUP", 40_000_000), 3)
        self.assertEqual(self.m.x1_peek(self.esym["X_SCRDMAOK"]), 1)
        for r in range(22):
            self.assertEqual(bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)), b" " * 80, r)
            self.assertEqual(bytes(self.m.x1_avram(r * 80 + c) for c in range(80)), b"\x07" * 80, r)
        self.machine = None

    def test_a_plain_x1_dma_not_tried(self):
        # a plain X1: the DMA's ports are not touched,
        # the scroll moves the copy by LDIR
        self.start(self.unlike_text())
        self.assertEqual(self.m.x1_peek(self.esym["X_SCRDMAOK"]), 2)
        self.assertEqual(self.m.x1_ctc0(6), 0)

    def held(self, flags, code, n, vsync=True):
        """KEY held from the editor's wait -> the times (ms) between the first
        N takes (E_KEY_GOT) and the work (ms) of each take after the first,
        from E_KEY_GOT to X_PRESENT's end."""
        self.m.x1_vsync(1 if vsync else 0)
        self.wait_editor()
        self.m.x1_key(flags, code)
        got, work = [], []
        got_at, done_at = self.esym["E_KEY_GOT"], self.esym["X_PRESENT_DONE"]
        try:
            while len(got) < n:
                self.assertEqual(self.run_editor_to("E_KEY_GOT", 50_000_000), 3)
                got.append(self.m.x1_cycles())
                self.m.x1_run(1)
                if len(got) > 1:
                    self.assertEqual(self.run_editor_to("X_PRESENT_DONE", 50_000_000), 3)
                    work.append((self.m.x1_cycles() - got[-1]) / 4000)
        finally:
            self.m.x1_key(NONE, 0)
        return [(b - a) / 4000 for a, b in zip(got, got[1:])], work

    def test_a_held_key_repeats(self):
        # the wait between scans is to the next vertical blank: the
        # first repeat after about 0.5 s (31 frames), then each frame, as long
        # as a step's work (to X_PRESENT's end) is under a frame (16.7 ms);
        # else at the first blank after it. At row 11, column 12, on the turbo
        # (its DMA fills E_RDB's slots): DOWN, RIGHT, LEFT each frame; UP (it
        # walks back over two lines a character at a time, the common code)
        # each two; a typed key one or two (the walk for its column grows).
        # Without the DMA a slot is read a byte at a time (about 3 ms): a
        # move may take two.
        frame = 66666 / 4000
        keys = ((DOWN, 0x1F, "DOWN", 1, 2), (DOWN, 0x1E, "UP", 2, 2), (DOWN, 0x1C, "RIGHT", 1, 2),
                (DOWN, 0x1D, "LEFT", 1, 2), (DOWN, ord("a"), "a", 2, 2))
        for machine in (TURBO_MACHINE, None):
            self.machine = machine
            for flags, code, name, on_turbo, without in keys:
                most = on_turbo if machine else without
                self.start(self.TEXT)                       # (row 11, column 12: ten steps
                for key in ["DOWN"] * 11 + ["RIGHT"] * 12:  #  stay on the screen)
                    self.ed_keys(key)
                gaps, work = self.held(flags, code, 10)
                print(f"\n[x1{'turbo' if machine else ''}] {name} held: first repeat after {gaps[0]:.0f} ms, "
                      f"then {min(gaps[1:]):.1f}-{max(gaps[1:]):.1f} ms, work {max(work):.1f} ms",
                      [round(w, 1) for w in work])
                self.assertTrue(29 * frame <= gaps[0] <= 33 * frame, gaps[0])
                for gap in gaps[2:]:                        # (the second may start mid-frame)
                    self.assertTrue(any(abs(gap - n * frame) < 0.5 for n in range(1, most + 1)), (name, gap))
                self.assertLess(max(work), most * frame, name)
                if most == 1:
                    continue
                for gap, w in zip(gaps[2:], work[1:]):      # (more than a frame: the next blank;
                    self.assertLess(gap, w + frame + 2, name)  #  the keys looked at before it, ~1 ms)

    def test_a_held_key_without_the_blank(self):
        # no vertical blank (the model's default): each wait gives
        # up after about a frame, so a step is its work and about a frame
        self.start(self.TEXT)
        for _ in range(3):
            self.ed_keys("DOWN")
        frame = 66666 / 4000
        gaps, work = self.held(DOWN, 0x1F, 8, vsync=False)
        print(f"\n[x1] DOWN held, no blank: first repeat after {gaps[0]:.0f} ms, waits",
              [round(g - w, 1) for g, w in zip(gaps[2:], work[1:])])
        self.assertTrue(25 * frame <= gaps[0] <= 36 * frame, gaps[0])   # (about 0.5 s still:
        for gap, w in zip(gaps[2:], work[1:]):                          #  the waits are not
            self.assertTrue(0.8 * frame < gap - w < frame + 2, (gap, w))  #  cut short)

    def test_a_key_let_go_in_the_wait_is_not_repeated(self):
        # a held key is scanned, then the wait (up to a frame),
        # then its repeat: let go during that wait, it is not taken again (a
        # held DELETE deletes no character after it is let go)
        self.start(self.TEXT)
        for key in ["DOWN"] * 3 + ["RIGHT"] * 20:
            self.ed_keys(key)
        self.m.x1_vsync(1)
        self.wait_editor()
        flags, code = X1KEYS["DELETE"]
        self.m.x1_key(flags, code)
        for _ in range(35):                                 # (past the first repeat)
            self.assertEqual(self.run_editor_to("E_KEY_GOT", 50_000_000), 3)
            self.m.x1_run(1)
        self.assertEqual(self.run_editor_to("E_GETKEY_HELD", 50_000_000), 3)   # (scanned: held)
        self.m.x1_key(NONE, 0)                              # let go in the wait
        self.m.x1_break_at(self.esym["E_KEY_GOT"])
        result = self.m.x1_run(4 * 66666)                   # (four frames)
        self.m.x1_break_at(65536)
        self.assertNotEqual(result, 3, "taken again after it was let go")
        self.wait_editor()

    def test_a_key_pressed_again_after_the_wait(self):
        # let go during the wait and pressed again before the
        # next scan: a new key, taken at once (not the held key's 0.5 s)
        self.start(self.TEXT)
        for key in ["DOWN"] * 3 + ["RIGHT"] * 20:
            self.ed_keys(key)
        self.m.x1_vsync(1)
        self.wait_editor()
        flags, code = X1KEYS["DELETE"]
        self.m.x1_key(flags, code)
        for _ in range(35):
            self.assertEqual(self.run_editor_to("E_KEY_GOT", 50_000_000), 3)
            self.m.x1_run(1)
        self.assertEqual(self.run_editor_to("E_GETKEY_HELD", 50_000_000), 3)
        self.m.x1_key(NONE, 0)                              # let go in the wait
        self.assertEqual(self.run_editor_to("E_PAUSE_HELD", 50_000_000), 3)   # (seen let go)
        self.m.x1_key(flags, code)                          # and pressed again
        before = self.m.x1_cycles()
        self.assertEqual(self.run_editor_to("E_KEY_GOT", 50_000_000), 3)
        self.m.x1_key(NONE, 0)
        ms = (self.m.x1_cycles() - before) / 4000
        self.assertLess(ms, 3 * 66666 / 4000, "a new press is taken in a frame or so")

    def test_a_scroll_time(self):
        # a line's scroll moves the rows (EX1's X_SCROLLGO) and draws
        # one: its work on the turbo (the DMA) under 60 ms, without the DMA
        # under 130 ms (when the editor drew every cell: 154 / 162-169 ms;
        # 113-172 ms).
        # Each step does scroll (E_TOPLINE one more).
        import random
        rand = random.Random(1)
        unlike = b"".join(bytes(rand.choice(b"ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz();=+0123456789")
                                for _ in range(rand.randint(10, 79))) + b"\r\n" for _ in range(60))
        topline = self.esym["E_TOPLINE"]
        for machine, most in ((TURBO_MACHINE, 60), (None, 130)):
            self.machine = machine
            for name, text in (("like", self.TEXT), ("unlike", unlike)):
                self.start(text)
                for _ in range(21):
                    self.ed_keys("DOWN")
                self.wait_editor()
                first = self.m.x1_peek(topline)
                gaps, work = self.held(DOWN, 0x1F, 8)
                self.wait_editor()
                print(f"\n[x1{'turbo' if machine else ''}] a scroll, rows of {name} text: work",
                      [round(w, 1) for w in work])
                self.assertLess(max(work), most, name)
                self.assertGreaterEqual(self.m.x1_peek(topline) - first, 8)   # (each take a line)
        self.machine = None

    def test_a_whole_repaint_time(self):
        # the mirror unknown (after E_ENTER, X_EX1): every row
        # by the kernel's K_PRESENT (a row at a time), then the mirror is the
        # copy: about as long as the kernel's alone (cell by cell it was
        # about 220 ms)
        self.start(self.TEXT)
        self.m.x1_poke(self.esym["X_MIRRORED"], 0)
        self.m.x1_row_writes_reset()
        before = self.m.x1_cycles()
        self.assertEqual(self.m.x1_call(self.esym["X_PRESENT"], 0, 0, 0, 0, CALL_SP, CALL_STOP,
                                        5_000_000), 3)
        ms = (self.m.x1_called_cycles() - before) / 4000
        print(f"\n[x1] the whole screen out (the mirror unknown): {ms:.1f} ms")
        self.assertLess(ms, 100)
        self.assertEqual([self.m.x1_row_writes(r) for r in range(24)], [160] * 24)   # (every row)
        self.assertEqual(self.m.x1_peek(self.esym["X_MIRRORED"]), 1)
        shown, copy = self.vram_and_copy()
        self.assertEqual(shown, copy)
        mirror = self.lay["SCR_MIRROR"]
        self.assertEqual(bytes(self.m.x1_peek(mirror + i) for i in range(3840)),
                         bytes(self.m.x1_peek(self.lay["SCR_SHADOW"] + i) for i in range(3840)))


# LSX-Dodgers 1.64's folder calls (the model's: docs/x1.md): the same tests
class X1Only164(X1Only):
    lsx_version = 0x0164


class X1Filer164(X1Filer):
    lsx_version = 0x0164


if __name__ == "__main__":
    unittest.main()
