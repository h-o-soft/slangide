"""x1 host: the kernel's entries K_SCOPY,
K_FUNLINK, K_FRENAME, the filer's as far as the IDE's folder; the model's
FCB open mode (FCB+1CH)."""
import unittest

from x1.harness_x1 import X1Machine, setup

ARGS = 0xC300                # K_SCOPY's arguments, in free memory
NAME, NAME2 = 0xC100, 0xC140
FE_NOTFOUND, FE_EXISTS, FE_MODE, FE_IO = 0xFF, 0x12, 0xFB, 0xFF


def setUpModule():
    setup()


class Scopy(X1Machine):

    def setUp(self):
        super().setUp()
        self.to_key_wait()
        self.text = self.lay["PG_TEXT"]
        for page in range(self.text, self.text + 3):
            data = bytes((page * 37 + i * 7) & 255 for i in range(0x2000))
            for at in range(0, 0x2000, 0x100):
                self.m.x1_load(0xC400, data[at:at + 0x100], 0x100)
                self.call("K_SWRITE", af=page << 8, hl=at, de=0xC400, bc=0x100)

    def page(self, page):
        out = bytearray()
        for at in range(0, 0x2000, 0x100):
            self.call("K_SREAD", af=page << 8, hl=at, de=0xC400, bc=0x100)
            out += bytes(self.m.x1_peek(0xC400 + i) for i in range(0x100))
        return bytes(out)

    def scopy(self, src, soff, dst, doff, count, back=0):
        args = bytes((src, soff & 255, soff >> 8, dst, doff & 255, doff >> 8, count & 255, count >> 8))
        self.m.x1_load(ARGS, args, 8)
        return self.call_ix("K_SCOPY", back, ARGS)

    def call_ix(self, name, a, ix):
        # IX is not one of the call's registers: a small stub sets it
        stub = bytes((0xDD, 0x21, ix & 255, ix >> 8, 0xC3)) + (self.lay["K_BASE"] + 0xA3).to_bytes(2, "little")
        self.m.x1_load(0xC200, stub, len(stub))
        self.assertEqual(self.m.x1_call(0xC200, a << 8, 0, 0, 0, 0x3F80, 0xC000, 5_000_000), 3)
        r = self.m.x1_called_reg
        return r(2) >> 8, r(2) & 1

    def test_across_pages_and_overlaps(self):
        t = self.text
        p0, p1 = self.page(t), self.page(t + 1)
        self.assertEqual(self.scopy(t, 0x1D00, t + 1, 0x0080, 0x300)[1], 0)     # 3 chunks, another page
        got = self.page(t + 1)
        self.assertEqual(got[0x80:0x380], p0[0x1D00:0x2000])
        self.assertEqual(got[:0x80] + got[0x380:], p1[:0x80] + p1[0x380:])        # nothing else
        # within one page, the destination later, from the back (as LDDR)
        p2 = self.page(t + 2)
        self.scopy(t + 2, 0x0100, t + 2, 0x0150, 0x400, back=1)
        self.assertEqual(self.page(t + 2)[0x150:0x550], p2[0x100:0x500])
        # within one page, the destination earlier, from the front (as LDIR)
        p2 = self.page(t + 2)
        self.scopy(t + 2, 0x0250, t + 2, 0x0200, 0x400)
        self.assertEqual(self.page(t + 2)[0x200:0x600], p2[0x250:0x650])
        self.assertEqual(self.page(t), p0)                                       # the source as it was

    def test_refused(self):
        t = self.text
        before = self.page(t + 1)
        self.assertEqual(self.scopy(t, 0x1F00, t + 1, 0, 0x200), (0xFD, 1))      # the source past its page
        self.assertEqual(self.scopy(t, 0, t + 1, 0x1F01, 0x100), (0xFD, 1))
        self.assertEqual(self.scopy(t, 0, self.lay["PG_USCREEN"], 0, 0x100), (0xFF, 1))
        self.assertEqual(self.page(t + 1), before)


class DeleteRename(X1Machine):

    def setUp(self):
        super().setUp()
        self.to_key_wait()

    def name(self, at, text):
        self.m.x1_load(at, text.encode() + b"\0", len(text) + 1)

    def select_other(self):
        # LSX keeps the entry 11H found (13H and 17H would act on it)
        (self.home / "OTHER.TXT").write_bytes(b"other")
        fcb = bytes([0]) + b"OTHER   TXT" + bytes(25)
        self.m.x1_load(0xC200, fcb, len(fcb))
        self.call("K_BDOSCALL", bc=0x001A, de=0xC400)
        self.assertEqual(self.call("K_BDOSCALL", bc=0x0011, de=0xC200)[0], 0)

    def test_delete(self):
        (self.home / "X.TXT").write_bytes(b"x")
        self.select_other()
        self.name(NAME, "X.TXT")
        self.assertEqual(self.call("K_FUNLINK", hl=NAME)[1], 0)
        self.assertFalse((self.home / "X.TXT").exists())
        self.assertEqual((self.home / "OTHER.TXT").read_bytes(), b"other")
        self.assertEqual(self.call("K_FUNLINK", hl=NAME)[:2], (FE_NOTFOUND, 1))
        self.name(NAME, "B:X.TXT")
        self.assertEqual(self.call("K_FUNLINK", hl=NAME)[:2], (FE_MODE, 1))

    def test_rename(self):
        (self.home / "X.TXT").write_bytes(b"x")
        (self.home / "THERE.TXT").write_bytes(b"there")
        self.select_other()
        self.name(NAME, "X.TXT")
        self.name(NAME2, "THERE.TXT")
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME2)[:2], (FE_EXISTS, 1))
        self.name(NAME2, "Y.TXT")
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME2)[1], 0)
        self.assertEqual((self.home / "Y.TXT").read_bytes(), b"x")
        self.assertFalse((self.home / "X.TXT").exists())
        self.assertEqual((self.home / "OTHER.TXT").read_bytes(), b"other")
        self.assertEqual((self.home / "THERE.TXT").read_bytes(), b"there")

    def test_the_roots_files_of_the_same_names(self):
        # the root has files of the same names: delete and rename act in the
        # IDE's folder, the root's stay. A file made where LSX searched the
        # root (the folder unreadable: rare) is closed and said (FE_IO)
        root = self.disk / "A"
        for name in ("X.TXT", "Z.TXT"):
            (self.home / name).write_bytes(b"home")
            (root / name).write_bytes(b"root")
        self.name(NAME, "X.TXT")
        self.assertEqual(self.call("K_FUNLINK", hl=NAME)[1], 0)
        self.name(NAME, "Z.TXT")
        self.name(NAME2, "W.TXT")
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME2)[1], 0)
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["SLANGIDE.DAT", "W.TXT"])
        self.assertEqual([(root / n).read_bytes() for n in ("X.TXT", "Z.TXT")], [b"root", b"root"])
        self.m.x1_bdos_root_fallback(0x16, 1, 1)
        self.name(NAME, "~SLC0.TMP")
        self.assertEqual(self.call("K_FOPEN", bc=0x0600, hl=NAME)[:2], (FE_IO, 1))
        self.assertFalse((self.home / "~SLC0.TMP").exists())

    def test_a_rename_and_its_check_both_search_the_root(self):
        # the root has not the old name; 17H and the check after it search
        # the root: nothing renamed anywhere, FE_IO
        root = self.disk / "A"
        (self.home / "Z.TXT").write_bytes(b"home")
        (root / "OTHER.TXT").write_bytes(b"root's other")
        # (the lookups before 17H as usual; 17H and every 11H after it
        # search the root)
        (self.home / "Q.TXT").write_bytes(b"q")
        self.name(NAME, "Q.TXT")
        self.name(NAME2, "R.TXT")
        before = self.m.x1_bdos_count(0x11)
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME2)[1], 0)
        lookups = self.m.x1_bdos_count(0x11) - before                    # the last: the check after
        self.name(NAME, "Z.TXT")
        self.name(NAME2, "W.TXT")
        self.m.x1_bdos_root_fallback(0x17, 1, 1)
        self.m.x1_bdos_root_fallback(0x11, lookups, 99)
        renames = self.m.x1_bdos_count(0x17)
        a, cf = self.call("K_FRENAME", hl=NAME, de=NAME2)[:2]
        self.m.x1_bdos_root_fallback(0x11, 1, 0)
        self.assertEqual(self.m.x1_bdos_count(0x17), renames + 1)       # 17H was called
        self.assertEqual((a, cf), (FE_IO, 1))
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["R.TXT", "SLANGIDE.DAT", "Z.TXT"])
        self.assertEqual(sorted(p.name for p in root.iterdir() if p.is_file()), ["OTHER.TXT"])

    def test_a_rename_whose_check_searches_the_root(self):
        # 17H done in the IDE's folder; the check after it
        # searches the root (finds nothing there): done, not failed
        root = self.disk / "A"
        (self.home / "A.TXT").write_bytes(b"a")
        self.name(NAME, "A.TXT")
        self.name(NAME2, "B.TXT")
        before = self.m.x1_bdos_count(0x11)
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME2)[1], 0)
        lookups = self.m.x1_bdos_count(0x11) - before
        self.name(NAME, "B.TXT")
        self.name(NAME2, "C.TXT")
        self.m.x1_poke(self.ksym["F_RCOK"], 0)                         # (another action: the folder kept
        before = self.m.x1_bdos_count(0x11)                              #  forgotten, as at a key)
        self.m.x1_bdos_root_fallback(0x11, lookups, 1)                 # the check after 17H
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME2)[1], 0)
        self.m.x1_bdos_root_fallback(0x11, 1, 0)
        self.assertEqual(self.m.x1_bdos_count(0x11) - before, lookups)   # (it ran)
        self.assertEqual((self.home / "C.TXT").read_bytes(), b"a")
        self.assertFalse([p for p in root.iterdir() if p.is_file()])

    def test_a_stale_handle_taken_back(self):
        # four writes whose close failed hold every handle; an
        # open takes one back (given up) even when the open then fails: a
        # close of the old handle is "not open", no BDOS call on another FCB
        handles = []
        for i in range(4):
            self.name(NAME, f"W{i}.TXT")
            a, cf = self.call("K_FOPEN", bc=0x0E00, hl=NAME)[:2]
            self.assertEqual(cf, 0)
            handles.append(a)
        self.m.x1_bdos_fail(0x10, 1, 4)
        for h in handles:
            self.assertEqual(self.call("K_FCLOSE", af=h << 8)[1], 1)
        self.name(NAME, "NOSUCH.TXT")
        self.assertEqual(self.call("K_FOPEN", bc=0x0100, hl=NAME)[:2], (0xFF, 1))
        closes = self.m.x1_bdos_count(0x10)
        self.assertEqual(self.call("K_FCLOSE", af=handles[0] << 8)[1], 1)
        self.assertEqual(self.m.x1_bdos_count(0x10), closes)
        self.assertEqual(self.call("K_FCLOSE", af=handles[1] << 8)[1], 0)   # the others: tried again

    def test_a_rename_that_cannot_be_checked(self):
        # 17H said it was done (and the root has not the old
        # name); the check after cannot read the folder: done, not failed
        (self.home / "A.TXT").write_bytes(b"a")
        self.name(NAME, "A.TXT")
        self.name(NAME2, "B.TXT")
        before = self.m.x1_bdos_count(0x11)
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME2)[1], 0)
        lookups = self.m.x1_bdos_count(0x11) - before                    # the last: the check
        self.name(NAME, "B.TXT")
        self.name(NAME2, "C.TXT")
        self.m.x1_poke(self.ksym["F_RCOK"], 0)                         # (another action: the folder kept
        before = self.m.x1_bdos_count(0x11)                              #  forgotten, as at a key)
        renames = self.m.x1_bdos_count(0x17)
        self.m.x1_bdos_fail(0x11, lookups, 9)
        self.assertEqual(self.call("K_FRENAME", hl=NAME, de=NAME2)[1], 0)
        self.m.x1_bdos_fail(0x11, 1, 0)
        self.assertEqual(self.m.x1_bdos_count(0x17), renames + 1)
        self.assertEqual(self.m.x1_bdos_count(0x11) - before, lookups)   # the failed check came after 17H
        self.assertEqual((self.home / "C.TXT").read_bytes(), b"a")


class OpenMode(X1Machine):
    """The model's FCB+1CH (LSX-Dodgers' LDFCB.TXT): FFH when opened or made,
    FEH once 26H writes; 10H of a written one puts FCB+0EH-0FH (the folder
    for the next open) to 0 and FFH back, of a read one leaves them."""

    def setUp(self):
        super().setUp()
        self.to_key_wait()

    def fcb(self, name):
        fcb = bytes([0]) + name + bytes(25)
        self.m.x1_load(0xC200, fcb, len(fcb))

    def byte(self, offset):
        return self.m.x1_peek(0xC200 + offset)

    def test_written_then_closed(self):
        self.m.x1_load(0xC400, b"ab", 2)
        self.call("K_BDOSCALL", bc=0x001A, de=0xC400)
        self.fcb(b"W       DAT")
        self.assertEqual(self.call("K_BDOSCALL", bc=0x0016, de=0xC200)[0], 0)
        self.assertEqual(self.byte(28), 0xFF)
        self.assertEqual(self.call("K_BDOSCALL", bc=0x0026, de=0xC200, hl=2)[0], 0)
        self.assertEqual((self.byte(14), self.byte(15), self.byte(28)), (1, 0, 0xFE))
        self.call("K_BDOSCALL", bc=0x0010, de=0xC200)
        self.assertEqual((self.byte(14), self.byte(15), self.byte(28)), (0, 0, 0xFF))
        self.assertEqual((self.home / "W.DAT").read_bytes(), b"ab")

    def test_read_then_closed(self):
        (self.home / "R.DAT").write_bytes(b"cd")
        self.call("K_BDOSCALL", bc=0x001A, de=0xC400)
        self.fcb(b"R       DAT")
        self.assertEqual(self.call("K_BDOSCALL", bc=0x000F, de=0xC200)[0], 0)
        self.assertEqual(self.call("K_BDOSCALL", bc=0x0027, de=0xC200, hl=2)[0], 0)
        self.assertEqual((self.byte(14), self.byte(15), self.byte(28)), (1, 0, 0xFF))
        self.call("K_BDOSCALL", bc=0x0010, de=0xC200)
        self.assertEqual((self.byte(14), self.byte(15), self.byte(28)), (1, 0, 0xFF))


class FilerEntries(X1Machine):

    def setUp(self):
        super().setUp()
        self.to_key_wait()


# LSX-Dodgers 1.64's folder calls (the model's: docs/x1.md): the same tests
class Scopy164(Scopy):
    lsx_version = 0x0164


class DeleteRename164(DeleteRename):
    lsx_version = 0x0164


class OpenMode164(OpenMode):
    lsx_version = 0x0164


class FilerEntries164(FilerEntries):
    lsx_version = 0x0164


if __name__ == "__main__":
    unittest.main()
