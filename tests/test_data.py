"""//#PAGE data files in the user's pages and the NEX (tests DA1-DA8)."""
import unittest

from harness import setup
from test_nex import NexBase, source
from test_editor import STEPS


def setUpModule():
    setup()


# The first 4 bytes of page 40 to C000H (seen in U6 after the run).
READ40 = b"  ZXN_SET_BANK_8K(2, 40);\r\n" \
         b"  MEM[$C000] = MEM[$4000]; MEM[$C001] = MEM[$4001]; MEM[$C002] = MEM[$4002]; MEM[$C003] = MEM[$4003];\r\n" \
         b"  ZXN_SET_BANK_8K(2, 10);"


def with_pages(*lines):
    return b"".join(b"//#PAGE " + line + b"\r\n" for line in lines) + source(READ40)


class Data(NexBase):
    def phys_page(self, page, offset=0, n=1):
        return bytes(self.m.nx_phys(page, offset + i) for i in range(n))

    def fill(self, page, value):
        for i in range(8192):
            self.m.nx_phys_poke(page, i, value)

    def run_source(self, text):
        self.start(text)
        self.run_text()
        return self.screen()[23]

    def u6(self, n=4):
        return bytes(self.m.nx_phys(self.pages()[self.lay["PG_U6"]], i) for i in range(n))

    def bank(self, data, bank):
        """The 16K of BANK in a NEX image."""
        order = [b for b in (5, 2, 0, 1, 3, 4, 6, 7) + tuple(range(8, 112)) if data[18 + b]]
        i = order.index(bank)
        return data[512 + i * 16384:512 + (i + 1) * 16384]

    def test_run_reads_the_page(self):
        # DA1
        (self.root / "D.BIN").write_bytes(b"\x01\x02\x03")
        self.assertIn("Run ended: END", self.run_source(with_pages(b"40 D.BIN")))
        self.assertEqual(self.u6(), b"\x01\x02\x03\x00")
        self.assertEqual(self.phys_page(40, 3, 8189), bytes(8189))

    def test_a_file_on_two_pages(self):
        # DA2
        data = bytes(range(256)) * 36                    # 9K
        (self.root / "D.BIN").write_bytes(data)
        self.assertIn("Run ended: END", self.run_source(with_pages(b"40 D.BIN")))
        self.assertEqual(self.phys_page(40, 0, 8192) + self.phys_page(41, 0, 1024), data)
        self.assertEqual(self.phys_page(41, 1024, 7168), bytes(7168))

    def test_the_nex_has_the_bank(self):
        # DA3
        (self.root / "D.BIN").write_bytes(b"\x07\x08\x09")
        self.assertEqual(self.write(with_pages(b"40 D.BIN")), "Wrote HELLO.NEX (3 banks of 16K).")
        data = self.nex()
        self.assertEqual(data[9], 3)
        self.assertEqual([b for b in range(112) if data[18 + b]], [0, 2, 20])
        self.assertEqual(self.bank(data, 20)[:4], b"\x07\x08\x09\x00")
        for i in range(16384):                            # the loader puts it in place
            self.m.nx_phys_poke(40 + i // 8192, i % 8192, 0)
        self.boot_nex(data)
        self.assertEqual(self.phys_page(0, 0, 4), b"\x07\x08\x09\x00")

    def test_both_halves_of_a_bank(self):
        # DA4
        (self.root / "A.BIN").write_bytes(b"\x11" * 8192)
        (self.root / "B.BIN").write_bytes(b"\x22" * 8192)
        self.assertIn("Wrote", self.write(with_pages(b"40 A.BIN", b"41 B.BIN")))
        bank = self.bank(self.nex(), 20)
        self.assertEqual(bank, b"\x11" * 8192 + b"\x22" * 8192)

    def test_the_other_half_is_zero(self):
        # DA5: even and odd pages, two files in one bank, either order
        (self.root / "D.BIN").write_bytes(b"\x05\x06\x07")
        (self.root / "E.BIN").write_bytes(b"\x0A")
        for lines, want in (((b"40 D.BIN",), b"\x05\x06\x07" + bytes(16381)),
                            ((b"41 D.BIN",), bytes(8192) + b"\x05\x06\x07" + bytes(8189)),
                            ((b"41 E.BIN", b"40 D.BIN"), b"\x05\x06\x07" + bytes(8189) + b"\x0A" + bytes(8191))):
            with self.subTest(lines=lines):
                self.power_on()
                (self.root / "HELLO.NEX").unlink(missing_ok=True)
                self.fill(40, 0xFF)
                self.fill(41, 0xFF)
                self.assertIn("Wrote", self.write(with_pages(*lines)))
                self.assertEqual(self.bank(self.nex(), 20), want)

    def test_two_banks_in_order(self):
        # DA6
        (self.root / "A.BIN").write_bytes(b"\x0A")
        (self.root / "B.BIN").write_bytes(b"\x0B")
        self.assertIn("Wrote", self.write(with_pages(b"42 B.BIN", b"38 A.BIN")))
        data = self.nex()
        self.assertEqual([b for b in range(112) if data[18 + b]], [0, 2, 19, 21])
        self.assertEqual((self.bank(data, 19)[0], self.bank(data, 21)[0]), (0x0A, 0x0B))
        self.assertEqual(len(data), 512 + 4 * 16384)

    def test_errors(self):
        # DA7 (nothing is written at page 56 and above)
        (self.root / "D.BIN").write_bytes(b"\x01")
        (self.root / "BIG.BIN").write_bytes(bytes(9216))
        cases = ((b"29 D.BIN", "//#PAGE line 1"), (b"56 D.BIN", "//#PAGE line 1"), (b"X D.BIN", "//#PAGE line 1"),
                 (b"40", "//#PAGE line 1"), (b"40 D.BIN Z", "//#PAGE line 1"),
                 (b"40 ./D.BIN", "//#PAGE line 1"), (b"40 SUB/D.BIN", "//#PAGE line 1"),
                 (b"40 C:D.BIN", "//#PAGE line 1"), (b"40 \\D.BIN", "//#PAGE line 1"),
                 (b"55 BIG.BIN", "goes past page 55"), (b"40 NONE.BIN", "cannot be read"))
        for line, message in cases:
            with self.subTest(line=line):
                self.power_on()
                self.fill(56, 0xEE)
                self.start(with_pages(line))
                self.cmd("R")
                self.assertIn(message, self.message())
                self.assertEqual(self.phys_page(56, 0, 4), b"\xEE" * 4)
        for lines in ((b"40 D.BIN", b"40 D.BIN"), (b"40 BIG.BIN", b"41 D.BIN")):
            with self.subTest(lines=lines):
                self.power_on()
                self.start(with_pages(*lines))
                self.cmd("W")
                self.assertIn("overlaps another //#PAGE", self.message())
                self.assertFalse((self.root / "HELLO.NEX").exists())

    def test_data_named_as_the_nex_files(self):
        # the work files are ~SLC0..9.TMP made new and
        # the old NEX goes aside as a free ~SLB0..9.TMP, so a data file named
        # HELLO.TMP / HELLO.BAK (or ~SLC0.TMP) is kept; HELLO.NEX is asked
        for name in ("HELLO.TMP", "HELLO.BAK", "~SLC0.TMP", "~SLB0.TMP"):
            with self.subTest(name=name):
                self.power_on()
                for p in list(self.root.iterdir()):
                    if p.name.upper().startswith(("HELLO.", "~SL")) and p.suffix.upper() != ".SL":
                        p.unlink()
                (self.root / "HELLO.NEX").write_bytes(b"OLD")
                (self.root / name).write_bytes(b"\x42")
                self.assertIn("Overwrite HELLO.NEX", self.write(with_pages(b"40 " + name.encode())))
                self.ed_keys("Y")
                self.assertIn("Wrote HELLO.NEX (3 banks of 16K).", self.message())
                self.assertEqual((self.root / name).read_bytes(), b"\x42")
                self.assertEqual(self.bank(self.nex(), 20)[0], 0x42)
                others = sorted(p.name for p in self.root.iterdir() if p.name.startswith("~SL") and p.name != name)
                self.assertEqual(others, [])
        self.power_on()
        (self.root / "HELLO.NEX").write_bytes(b"\x42")
        self.assertIn("Overwrite HELLO.NEX", self.write(with_pages(b"40 HELLO.NEX")))
        self.ed_keys("N")
        self.assertEqual(self.nex(), b"\x42")

    def test_paths_are_refused(self):
        # ./HELLO.TMP would be HELLO.TMP; names only
        (self.root / "HELLO.TMP").write_bytes(b"\x42")
        for line in (b"40 ./HELLO.TMP", b"40 C:/SLANGIDE/HELLO.TMP"):
            with self.subTest(line=line):
                self.power_on()
                self.assertIn("a name only", self.write(with_pages(line)))
                self.assertEqual((self.root / "HELLO.TMP").read_bytes(), b"\x42")
                self.assertFalse((self.root / "HELLO.NEX").exists())

    def test_no_data_lines(self):
        # DA8: the user's pages are not touched; the NEX has banks 2 and 0 only
        self.fill(40, 0xAB)
        self.assertIn("Run ended: END", self.run_source(source(b"  MEM[$C000] = 1;")))
        self.assertEqual(self.phys_page(40, 0, 4), b"\xAB" * 4)


if __name__ == "__main__":
    unittest.main()
