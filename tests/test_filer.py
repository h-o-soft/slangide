"""The filer (docs/filer.md, tests FL1-FL5).

The model's card has drives C: and D: (self.root is C:/SLANGIDE, where the
IDE starts; self.droot is D:). Folders and files are made from Python.
"""
import unittest

from harness import Machine, setup
from test_editor import Editor


def setUpModule():
    setup()


class Filer(Machine):
    NAME_AT = 0x7E00 - 0x180            # K_DATA - 180H: names for kernel calls

    def put_name(self, text):
        for i, byte in enumerate(text.encode("latin-1") + b"\0"):
            self.m.nx_poke(self.NAME_AT + i, byte)
        return self.NAME_AT

    def filer_page(self):
        return self.pages()[self.lay["PG_FILER"]]

    def read_dir(self, folder, mode=0x90, sort=0x08):
        """K_OPENDIR + K_READDIR into PG_FILER -> [(attribute, name, size)]."""
        a, carry = self.call("K_OPENDIR", bc=mode << 8 | sort, hl=self.put_name(folder))
        self.assertEqual(carry, 0, f"K_OPENDIR {folder}: error {a}")
        handle, entries = a, []
        while True:
            a, carry = self.call("K_READDIR", af=handle << 8, de=self.lay["PG_FILER"], hl=0x1000)
            self.assertEqual(carry, 0)
            if a == 0:
                break
            raw = self.phys_bytes(self.filer_page(), 0x1000, 300)
            end = raw.index(0, 1)
            entries.append((raw[0], raw[1:end].decode("latin-1"),
                            int.from_bytes(raw[end + 5:end + 9], "little")))
        self.assertEqual(self.call("K_FCLOSE", af=handle << 8), (0, 0))
        return entries

    def getcwd(self):
        a, carry = self.call("K_GETCWD", de=self.lay["PG_FILER"], hl=0)
        self.assertEqual(carry, 0)
        raw = self.phys_bytes(self.filer_page(), 0, 200)
        return chr(a), raw[:raw.index(0)].decode("latin-1")


class FK0Kernel(Filer):
    """The kernel's entries for the filer (docs/filer.md)."""

    def setUp(self):
        super().setUp()
        (self.root / "SUB").mkdir()
        (self.root / "SUB" / "INNER.SL").write_bytes(b"x" * 7)
        (self.root / "b.sl").write_bytes(b"12345")
        (self.root / "A.SL").write_bytes(b"1")
        (self.root / ".HIDDEN").write_bytes(b"")
        (self.root / "Zdir").mkdir()
        (self.droot / "OND.SL").write_bytes(b"dd")
        self.boot()

    def test_read_folders_then_files(self):
        dirs = self.read_dir("", sort=0x80 | 0x10 | 0x08)       # no files, no hidden
        self.assertEqual([(a, n) for a, n, _ in dirs], [(0x10, "."), (0x10, ".."), (0x10, "SUB"), (0x10, "Zdir")])
        files = self.read_dir("", sort=0x40 | 0x20 | 0x10 | 0x08)
        self.assertEqual([(n, s) for _, n, s in files], [("A.SL", 1), ("b.sl", 5), ("SLANGIDE.NEX", 117248)])

    def test_unsorted_and_hidden(self):
        names = {n for _, n, _ in self.read_dir("", mode=0x10, sort=0)}
        self.assertIn(".HIDDEN", names)

    def test_current_folder_and_drive(self):
        self.assertEqual(self.getcwd(), ("C", "/SLANGIDE"))
        self.assertEqual(self.call("K_CHDIR", hl=self.put_name("SUB")), (0, 0))
        self.assertEqual(self.getcwd(), ("C", "/SLANGIDE/SUB"))
        self.assertEqual([n for _, n, _ in self.read_dir("", sort=0x20 | 0x08)], ["INNER.SL"])
        self.assertEqual(self.call("K_CHDIR", hl=self.put_name("..")), (0, 0))
        self.assertEqual(self.getcwd(), ("C", "/SLANGIDE"))

    def test_chdir_with_a_drive_selects_it(self):
        # F_CHDIR alone changes that drive's folder; K_CHDIR also selects it
        self.assertEqual(self.call("K_CHDIR", hl=self.put_name("D:/")), (0, 0))
        self.assertEqual(self.getcwd()[0], "D")
        self.assertEqual([n for _, n, _ in self.read_dir("", sort=0x20 | 0x08)], ["OND.SL"])
        self.assertEqual(self.call("K_CHDIR", hl=self.put_name("C:/SLANGIDE")), (0, 0))
        self.assertEqual(self.getcwd(), ("C", "/SLANGIDE"))

    def test_errors(self):
        a, carry = self.call("K_CHDIR", hl=self.put_name("NOPE"))
        self.assertEqual(carry, 1)
        self.assertEqual(self.getcwd(), ("C", "/SLANGIDE"))
        a, carry = self.call("K_OPENDIR", bc=0x9008, hl=self.put_name("NOPE"))
        self.assertEqual(carry, 1)


class Ui(Editor):
    """The filer through the editor's keys."""

    def open_filer(self):
        self.cmd("L")
        self.wait_editor()

    def rows(self):
        self.wait_editor()
        return [row.rstrip() for row in self.screen()[:22]]

    def entries(self):
        """The names on the screen (folders end with '/')."""
        return [row[:64].rstrip() for row in self.rows() if row.strip()]

    def folder(self):
        self.wait_editor()
        return self.screen()[22].split()[1]

    def select(self, name):
        """Move the bar to NAME (from the top)."""
        names = self.entries()
        for _ in range(len(names) + 2):
            self.ed_keys("UP")
        for _ in range(names.index(name)):
            self.ed_keys("DOWN")

    def go(self, path):
        self.ed_keys(":")
        self.answer(path)

    def op(self, key, name, answer=None, confirm=None):
        self.select(name)
        self.ed_keys(key)
        if answer is not None:
            self.answer(answer)
        if confirm is not None:
            self.wait_editor()
            self.ed_keys(confirm)
        return self.message()

    def file_name(self):
        """The editor's file name (its status row)."""
        self.wait_editor()
        return self.screen()[22].split()[0].rstrip("*")


class FLIncludePool(Ui):
    def test_list_after_a_compile_in_its_page(self):
        # the #INCLUDE pool's last page is the filer's: a compile
        # that fills it, then the filer reads its list again
        from test_language import big_include, INCLUDE_POOL
        (self.root / "BIG.SL").write_bytes(big_include(INCLUDE_POOL))
        (self.root / "A.SL").write_bytes(b"one\r\n")
        self.start(b'#INCLUDE "BIG.SL"\r\nMAIN() BEGIN PRINT(F()); END;\r\n')
        self.cmd("C")
        self.wait_editor(400_000_000)
        self.assertIn("Compiled", self.screen()[23])
        self.open_filer()
        self.assertEqual(self.entries()[:3], ["../", "A.SL", "BIG.SL"])


class FL1List(Ui):
    def setUp(self):
        super().setUp()
        (self.root / "SUB").mkdir()
        (self.root / "SUB" / "INNER.SL").write_bytes(b"MAIN() BEGIN END;\r\n")
        (self.root / "b.sl").write_bytes(b"12345")
        (self.root / "A.SL").write_bytes(b"one\r\n")
        (self.root / ".HIDDEN").write_bytes(b"")
        (self.root / "Zdir").mkdir()
        (self.root / "!DIR").mkdir()                        # sorts before '.'
        (self.droot / "OND.SL").write_bytes(b"on d\r\n")

    def test_folders_first_sorted(self):
        self.start()
        self.open_filer()
        self.assertEqual(self.folder(), "C:/SLANGIDE")
        # '..' first even before a name such as !DIR
        self.assertEqual(self.entries(), ["../", "!DIR/", "SUB/", "Zdir/", "A.SL", "b.sl", "SLANGIDE.NEX"])
        self.assertEqual(self.rows()[4][66:].strip(), "5")                 # A.SL's size
        self.assertEqual(self.rows()[6][66:].strip(), "114K")             # the NEX

    def test_enter_open_and_save_there(self):
        self.start()
        self.open_filer()
        self.select("SUB/")
        self.ed_keys("ENTER")
        self.assertEqual(self.folder(), "C:/SLANGIDE/SUB")
        self.assertEqual(self.entries(), ["../", "INNER.SL"])
        self.select("INNER.SL")
        self.ed_keys("ENTER")
        self.assertEqual(self.file_name(), "INNER.SL")
        self.ed_type("X")
        self.cmd("S")
        self.wait_editor()
        self.assertEqual((self.root / "SUB" / "INNER.SL").read_bytes(), b"XMAIN() BEGIN END;\r\n")

    def test_include_from_the_files_folder(self):
        (self.root / "SUB" / "LIB.SL").write_bytes(b"VAR K;\r\n")
        (self.root / "SUB" / "INNER.SL").write_bytes(b'#INCLUDE "LIB.SL"\r\nMAIN() BEGIN K = 3; END;\r\n')
        self.start()
        self.open_filer()
        self.go("SUB/INNER.SL")
        self.cmd("C")                                       # compile only
        self.wait_editor(400_000_000)
        self.assertIn("Compiled. No errors.", self.message())

    def test_break_goes_back(self):
        self.start(b"top\r\n", "A.SL")
        self.open_filer()
        self.select("SUB/")
        self.ed_keys("ENTER")
        self.ed_keys("BREAK")
        self.assertEqual(self.file_name(), "A.SL")
        self.cmd("S")
        self.wait_editor()
        self.assertEqual((self.root / "A.SL").read_bytes(), b"top\r\n")
        self.assertFalse((self.root / "SUB" / "A.SL").exists())

    def test_other_drive(self):
        # D: becomes the current drive; BREAK comes back to C:
        self.start()
        self.open_filer()
        self.go("D:/")
        self.assertEqual(self.folder(), "D:/")
        self.assertEqual(self.entries(), ["OND.SL"])
        self.ed_keys("BREAK")
        self.open_filer()
        self.assertEqual(self.folder(), "C:/SLANGIDE")
        self.go("D:/OND.SL")
        self.assertEqual(self.file_name(), "OND.SL")
        self.ed_type("Q")
        self.cmd("S")
        self.wait_editor()
        self.assertEqual((self.droot / "OND.SL").read_bytes(), b"Qon d\r\n")

    def test_edit_goes_up(self):
        # EDIT (CAPS 1) as in the NextZXOS Browser; the bar starts at the top
        self.start()
        self.open_filer()
        self.select("SUB/")
        self.ed_keys("ENTER")
        self.ed_keys("EDIT")
        self.assertEqual(self.folder(), "C:/SLANGIDE")
        self.assertEqual(self.entries()[0], "../")

    def test_names_and_paths_too_long(self):
        long_name = "N" * 35 + ".SL"
        (self.root / long_name).write_bytes(b"x")
        deep = self.root / ("D" * 30) / ("E" * 30)
        deep.mkdir(parents=True)
        self.start()
        self.open_filer()
        self.select(long_name)
        self.ed_keys("ENTER")
        self.assertIn("Name too long for the editor", self.message())
        self.select("D" * 30 + "/")
        self.ed_keys("ENTER")
        self.select("E" * 30 + "/")
        self.ed_keys("ENTER")
        self.assertIn("Path too long", self.message())
        self.assertEqual(self.folder(), "C:/SLANGIDE/" + "D" * 30)

    def test_unsaved_text_is_asked(self):
        self.start(b"keep\r\n", "A.SL")
        self.ed_type("Z")
        self.open_filer()
        self.select("b.sl")
        self.ed_keys("ENTER")
        self.assertIn("not saved", self.message())
        self.ed_keys("N")
        self.ed_keys("BREAK")
        self.assertEqual(self.file_name(), "A.SL")
        self.assertEqual(self.status()["len"], 7)

    def test_list_full(self):
        for i in range(420):
            (self.root / f"F{i:05d}.SL").write_bytes(b"")
        self.start()
        self.open_filer()
        self.assertIn("List full", self.screen()[22])


class FL1NoDots(Ui):
    """A card whose folders list no '.' and '..' (seen on a KS2): EDIT goes up."""

    def setUp(self):
        super().setUp()
        self.m.nx_no_dots(1)
        other = self.card / "C" / "OTHER"
        other.mkdir()
        (other / "LIB.SL").write_bytes(b"VAR K;\r\n")
        (other / "P.SL").write_bytes(b'#INCLUDE "LIB.SL"\r\nMAIN() BEGIN K = 3; END;\r\n')

    def test_up_into_another_folder_open_and_compile(self):
        self.start()
        self.open_filer()
        self.assertNotIn("../", self.entries())
        self.ed_keys("EDIT")
        self.assertEqual(self.folder(), "C:/")
        self.assertEqual(self.entries(), ["OTHER/", "SLANGIDE/"])
        self.ed_keys("EDIT")                                # a drive's root stays
        self.assertEqual(self.folder(), "C:/")
        self.select("OTHER/")
        self.ed_keys("ENTER")
        self.assertEqual(self.entries(), ["LIB.SL", "P.SL"])
        self.select("P.SL")
        self.ed_keys("ENTER")
        self.assertEqual(self.file_name(), "P.SL")
        self.cmd("C")                                       # compile only
        self.wait_editor(400_000_000)
        self.assertIn("Compiled. No errors.", self.message())


class FL1Folders(Ui):
    def test_the_files_folder_gone_after_a_run(self):
        # back in the editor, the file's folder cannot be
        # entered: the IDE's folder, and no name (EXTEND S asks for one)
        (self.root / "SUB").mkdir()
        (self.root / "SUB" / "P.SL").write_bytes(b"MAIN() BEGIN END;\r\n")
        self.start()
        self.open_filer()
        self.go("SUB/P.SL")
        self.assertEqual(self.file_name(), "P.SL")
        (self.root / "SUB" / "P.SL").unlink()
        (self.root / "SUB").rmdir()
        self.cmd("R")
        self.wait_editor(400_000_000)
        self.cmd("S")
        self.wait_editor()
        self.assertIn("Save as", self.message())

    def test_break_when_the_files_folder_is_gone(self):
        # BREAK falls back to the IDE's folder: no name
        (self.root / "SUB").mkdir()
        (self.root / "SUB" / "P.SL").write_bytes(b"x\r\n")
        self.start()
        self.open_filer()
        self.go("SUB/P.SL")
        self.assertEqual(self.file_name(), "P.SL")
        (self.root / "SUB" / "P.SL").unlink()
        (self.root / "SUB").rmdir()
        self.open_filer()
        self.ed_keys("BREAK")
        self.assertIn("folder is gone", self.message())
        self.cmd("S")
        self.wait_editor()
        self.assertIn("Save as", self.message())

    def test_save_as_takes_a_name_only(self):
        # no paths in EXTEND A
        (self.root / "SUB").mkdir()
        self.start(b"x\r\n", "A.SL")
        self.cmd("A")
        self.answer("SUB/B.SL")
        self.assertIn("A name only", self.message())
        self.assertFalse((self.root / "SUB" / "B.SL").exists())

    def test_big_sizes(self):
        # 16M shown as 16384K (here a sparse file)
        with open(self.root / "BIG.BIN", "wb") as f:
            f.truncate(16 * 1024 * 1024)
        self.start()
        self.open_filer()
        row = [r for r in self.rows() if r.startswith("BIG.BIN")][0]
        self.assertEqual(row[66:].strip(), "16384K")

    def test_a_start_folder_too_deep(self):
        # a start folder longer than 63 characters: no
        # saving there; the filer starts at C:/
        self.m.nx_set_cwd(b"/" + b"D" * 70)
        (self.card / "C" / ("D" * 70)).mkdir()
        self.start()
        self.cmd("S")
        self.wait_editor()
        self.assertIn("No folder for saving", self.message())
        self.open_filer()
        self.assertEqual(self.folder(), "C:/")

    def test_no_folder_to_fall_back_to(self):
        # the file's folder and the IDE's are both out of reach
        (self.root / "SUB").mkdir()
        (self.root / "SUB" / "P.SL").write_bytes(b"x\r\n")
        self.start()
        self.open_filer()
        self.go("SUB/P.SL")
        self.assertEqual(self.file_name(), "P.SL")
        (self.root / "SUB" / "P.SL").unlink()
        (self.root / "SUB").rmdir()
        self.m.nx_slangide_folder(0)                        # C:/SLANGIDE/... fails
        self.open_filer()
        self.ed_keys("BREAK")
        self.cmd("A")
        self.answer("Q.SL")
        self.assertIn("No folder for saving", self.message())


class FL2DeleteRename(Ui):
    def setUp(self):
        super().setUp()
        (self.root / "A.SL").write_bytes(b"aaa\r\n")
        (self.root / "B.SL").write_bytes(b"bbb\r\n")
        (self.root / "SUB").mkdir()

    def test_delete_asks(self):
        self.start()
        self.open_filer()
        self.op("D", "B.SL", confirm="N")
        self.assertTrue((self.root / "B.SL").exists())
        self.assertIn("Deleted", self.op("D", "B.SL", confirm="Y"))
        self.assertFalse((self.root / "B.SL").exists())
        self.assertIn("Not for folders", self.op("D", "SUB/"))
        self.assertIn("Used by the IDE", self.op("D", "SLANGIDE.NEX"))

    def test_rename(self):
        self.start()
        self.open_filer()
        self.op("R", "B.SL", answer="C.SL")
        self.assertEqual((self.root / "C.SL").read_bytes(), b"bbb\r\n")
        self.assertIn("Rename failed", self.op("R", "A.SL", answer="C.SL"))   # taken
        self.assertTrue((self.root / "A.SL").exists())
        self.op("R", "SUB/", answer="SUB2")                                   # a folder
        self.assertTrue((self.root / "SUB2").is_dir())
        self.assertIn("A name only", self.op("R", "A.SL", answer="SUB2/A.SL"))

    def test_the_edited_file(self):
        # 34 characters at most for the edited file's new name
        self.start(b"aaa\r\n", "A.SL")
        self.open_filer()
        self.assertIn("too long for the editor", self.op("R", "A.SL", answer="X" * 32 + ".SL"))
        self.assertTrue((self.root / "A.SL").exists())
        self.op("R", "A.SL", answer="Y" * 31 + ".SL")
        self.ed_keys("BREAK")
        self.assertEqual(self.file_name(), "Y" * 31 + ".SL")
        self.open_filer()
        self.op("D", "Y" * 31 + ".SL", confirm="Y")
        self.ed_keys("BREAK")
        self.assertTrue(self.status()["dirty"])                 # the text stays, to be saved

    def test_same_name_elsewhere_is_not_the_edited_file(self):
        # /SUB/A.SL is not C:/SLANGIDE/A.SL
        (self.root / "SUB" / "A.SL").write_bytes(b"sub\r\n")
        self.start(b"aaa\r\n", "A.SL")
        self.open_filer()
        self.select("SUB/")
        self.ed_keys("ENTER")
        self.op("R", "A.SL", answer="Z.SL")
        self.ed_keys("BREAK")
        self.assertEqual(self.file_name(), "A.SL")
        self.cmd("S")
        self.wait_editor()
        self.assertEqual((self.root / "A.SL").read_bytes(), b"aaa\r\n")

    def test_protected_folders(self):
        # C:/SLANGIDE, the IDE's folder and the edited file's
        self.start(b"x\r\n", "A.SL")
        self.open_filer()
        self.go("C:/")
        self.assertIn("Used by the IDE", self.op("R", "SLANGIDE/", answer="OTHER"))
        self.assertIn("Used by the IDE", self.op("M", "SLANGIDE/", answer="D:/"))
        self.assertTrue((self.card / "C" / "SLANGIDE").is_dir())

    def test_protected_destinations(self):
        # whatever way the path is written
        (self.root / "SUB" / "X.SL").write_bytes(b"x")
        self.start()
        self.open_filer()
        self.select("SUB/")
        self.ed_keys("ENTER")
        for target in ("C:/SLANGIDE/AUTO0.SL", "/SLANGIDE/auto0.sl", "../AUTO0.SL", "../SESS1.DAT"):
            with self.subTest(target):
                self.assertIn("Used by the IDE", self.op("C", "X.SL", answer=target))
                self.assertIn("Used by the IDE", self.op("M", "X.SL", answer=target))
        self.assertTrue((self.root / "SUB" / "X.SL").exists())
        self.assertNotEqual((self.root / "AUTO0.SL").read_bytes() if (self.root / "AUTO0.SL").exists() else b"", b"x")


class FL3Copy(Ui):
    def setUp(self):
        super().setUp()
        (self.root / "SRC.SL").write_bytes(bytes(range(256)) * 40)      # 10K: three chunks
        (self.root / "OLD.SL").write_bytes(b"old")

    def leftovers(self):
        return sorted(p.name for p in self.root.iterdir() if p.name.startswith("~"))

    def test_copy_and_overwrite(self):
        self.start()
        self.open_filer()
        self.assertIn("Done", self.op("C", "SRC.SL", answer="NEW.SL"))
        self.assertEqual((self.root / "NEW.SL").read_bytes(), (self.root / "SRC.SL").read_bytes())
        self.op("C", "SRC.SL", answer="OLD.SL", confirm="N")              # FL5
        self.assertEqual((self.root / "OLD.SL").read_bytes(), b"old")
        self.op("C", "SRC.SL", answer="OLD.SL", confirm="Y")
        self.assertEqual((self.root / "OLD.SL").read_bytes(), (self.root / "SRC.SL").read_bytes())
        self.assertEqual(self.leftovers(), [])

    def test_card_full(self):
        self.start()
        self.open_filer()
        self.m.nx_fail_hook(0x9E, 2, 1)                     # the 2nd write: half the bytes
        self.assertIn("Write failed", self.op("C", "SRC.SL", answer="OLD.SL", confirm="Y"))
        self.assertEqual((self.root / "OLD.SL").read_bytes(), b"old")
        self.assertEqual(self.leftovers(), [])

    def test_read_fails(self):
        self.start()
        self.open_filer()
        self.m.nx_fail_hook(0x9D, 2, 0)
        self.assertIn("Read failed", self.op("C", "SRC.SL", answer="NEW.SL"))
        self.assertFalse((self.root / "NEW.SL").exists())
        self.assertEqual(self.leftovers(), [])

    def test_putting_in_place_fails(self):
        # W -> D fails: D comes back from ~SLB0.TMP, W goes
        self.start()
        self.open_filer()
        self.m.nx_fail_hook(0xB0, 2, 0)
        self.assertIn("Could not put", self.op("C", "SRC.SL", answer="OLD.SL", confirm="Y"))
        self.assertEqual((self.root / "OLD.SL").read_bytes(), b"old")
        self.assertEqual(self.leftovers(), [])

    def test_both_kept_when_nothing_can_be_put_back(self):
        self.start()
        self.open_filer()
        self.m.nx_fail_hook_n(0xB0, 2, 0, 2)
        message = self.op("C", "SRC.SL", answer="OLD.SL", confirm="Y")
        self.assertIn("Kept:", message)
        self.assertIn("~SLB0.TMP", message)
        self.assertEqual(self.leftovers(), ["~SLB0.TMP", "~SLC0.TMP"])
        self.assertEqual((self.root / "~SLB0.TMP").read_bytes(), b"old")

    def test_work_names_are_never_reused(self):
        # an existing ~SLC0.TMP is not touched; a source with that name
        # is not cut
        (self.root / "~SLC0.TMP").write_bytes(b"theirs")
        self.start()
        self.open_filer()
        self.op("C", "SRC.SL", answer="NEW.SL")
        self.assertEqual((self.root / "~SLC0.TMP").read_bytes(), b"theirs")
        self.assertEqual((self.root / "NEW.SL").read_bytes(), (self.root / "SRC.SL").read_bytes())
        self.op("C", "~SLC0.TMP", answer="COPY.TMP")
        self.assertEqual((self.root / "~SLC0.TMP").read_bytes(), b"theirs")
        self.assertEqual((self.root / "COPY.TMP").read_bytes(), b"theirs")


class FL4Move(Ui):
    def setUp(self):
        super().setUp()
        (self.root / "M.SL").write_bytes(b"move me" * 1000)
        (self.root / "SUB").mkdir()

    def test_same_drive_is_a_rename(self):
        self.start()
        self.open_filer()
        writes = self.m.nx_api_hook(0x9E)
        self.op("M", "M.SL", answer="SUB")
        self.assertTrue((self.root / "SUB" / "M.SL").exists())
        self.assertFalse((self.root / "M.SL").exists())
        self.assertEqual(self.m.nx_api_hook(0x9E), writes)          # no copy

    def test_other_drive_copies_verifies_deletes(self):
        data = (self.root / "M.SL").read_bytes()
        self.start()
        self.open_filer()
        self.op("M", "M.SL", answer="D:/")
        self.assertEqual((self.droot / "M.SL").read_bytes(), data)
        self.assertFalse((self.root / "M.SL").exists())

    def test_verify_fails(self):
        data = (self.root / "M.SL").read_bytes()
        self.start()
        self.open_filer()
        self.m.nx_fail_hook(0x9D, 4, 2)                      # the work file read back changed
        self.assertIn("Verify failed", self.op("M", "M.SL", answer="D:/"))
        self.assertEqual((self.root / "M.SL").read_bytes(), data)
        self.assertFalse((self.droot / "M.SL").exists())
        self.assertEqual([p.name for p in self.droot.iterdir()], [])

    def test_moving_the_edited_file_away(self):
        self.start(b"ed\r\n", "M.SL")
        self.open_filer()
        self.assertIn("save it again", self.op("M", "M.SL", answer="SUB"))
        self.ed_keys("BREAK")
        self.assertTrue((self.root / "SUB" / "M.SL").exists())
        self.cmd("S")                                       # no name: EXTEND S asks for one
        self.wait_editor()
        self.assertIn("Save as", self.message())


if __name__ == "__main__":
    unittest.main()
