"""The editor's tests that do not depend on the host: the
Next's tests/test_editor.py and the X1's tests/x1/test_x1_editor.py run
them, each with its own machine. A host class gives: power_on, start(text,
name), load, cmd, answer, save, status, message, screen, ed_keys (KEYS
names or a character), ed_type, wait_editor, root (the folder the editor
saves in)."""


class LineEndsTests:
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


class LimitTests:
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


class SaveTests:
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
