"""x1 host: the folder last found is kept until a key is read
(src/x1/kernel/FOLDER.ASM F_RESOLVE, F_RCOK), so one save or ESC W does not
search the same folder again and again (an FD: about 1s each: CSCP)."""
import unittest

from x1.harness_x1 import setup
from x1.test_x1_files import FileCalls

FA_READ, FA_CREATE_TRUNC = 0x01, 0x0E


def setUpModule():
    setup()


class KeptFolder(FileCalls):

    def setUp(self):
        super().setUp()
        for drive, folder in (("A", "WORK"), ("A", "OTHER"), ("B", "WORK"), ("B", "OTHER")):
            (self.disk / drive / folder).mkdir()

    def searches(self):
        return self.m.x1_bdos_count(0x11)

    def write(self, path, data):
        """K_FOPEN (create) + K_FWRITE + K_FCLOSE -> the 11H calls it made."""
        before = self.searches()
        handle, cf = self.fopen(path, FA_CREATE_TRUNC)
        self.assertEqual(cf, 0, path)
        page = self.lay["PG_DATA"]
        self.m.x1_load(0xC200, data, len(data))
        self.call("K_SWRITE", af=page << 8, hl=0, de=0xC200, bc=len(data))
        a, cf, bc, *_ = self.call("K_FWRITE", af=handle << 8, de=page, hl=0, bc=len(data))
        self.assertEqual((cf, bc), (0, len(data)))
        self.assertEqual(self.call("K_FCLOSE", af=handle << 8)[1], 0)
        return self.searches() - before

    def test_the_same_folder_again(self):
        first = self.write("A:/WORK/F.TXT", b"one")
        again = self.write("A:/WORK/G.TXT", b"two")
        self.assertLess(again, first)                           # (the folder not searched again)
        self.assertEqual((self.disk / "A" / "WORK" / "F.TXT").read_bytes(), b"one")
        self.assertEqual((self.disk / "A" / "WORK" / "G.TXT").read_bytes(), b"two")

    def test_another_folder_or_drive(self):
        # kept, then the same path on another drive (only
        # the drive differs), then another path
        # on that drive: each searched, each file its own
        first = self.write("A:/WORK/F.TXT", b"a-work")
        drive = self.write("B:/WORK/F.TXT", b"b-work")
        other = self.write("B:/OTHER/F.TXT", b"b-other")
        back = self.write("A:/OTHER/F.TXT", b"a-other")
        self.assertEqual(drive, first)
        self.assertEqual(other, first)
        self.assertEqual(back, first)
        self.assertEqual((self.disk / "A" / "WORK" / "F.TXT").read_bytes(), b"a-work")
        self.assertEqual((self.disk / "A" / "OTHER" / "F.TXT").read_bytes(), b"a-other")
        self.assertEqual((self.disk / "B" / "WORK" / "F.TXT").read_bytes(), b"b-work")
        self.assertEqual((self.disk / "B" / "OTHER" / "F.TXT").read_bytes(), b"b-other")

    def test_forgotten_at_a_key(self):
        first = self.write("A:/WORK/F.TXT", b"one")
        self.call("K_SCANKEY")                                  # (a key read: the disk may be another)
        self.assertEqual(self.m.x1_peek(self.ksym["F_RCOK"]), 0)
        self.assertEqual(self.write("A:/WORK/G.TXT", b"two"), first)

    def test_kept_over_a_files_rename(self):
        # a save renames files in its folder: that keeps it (a folder's
        # rename or delete forgets it: F_FORGETDIR)
        self.write("A:/WORK/F.TXT", b"one")
        self.name("A:/WORK/F.TXT")
        new = self.lay.get("NAME2", 0xC180)
        data = b"A:/WORK/H.TXT\0"
        self.m.x1_load(new, data, len(data))
        self.assertEqual(self.call("K_FRENAME", hl=0xC100, de=new)[1], 0)
        self.assertEqual(self.m.x1_peek(self.ksym["F_RCOK"]), 1)
        self.assertEqual((self.disk / "A" / "WORK" / "H.TXT").read_bytes(), b"one")

    def test_forgotten_after_a_listing(self):
        # a folder's list leaves LSX's copy of an entry
        # (11H / 12H): the next name call resolves again, which drops it
        # (5FH) before the open (0FH)
        self.write("A:/WORK/F.TXT", b"one")
        self.write("A:/WORK/G.TXT", b"two")
        self.name("A:/WORK")
        self.assertEqual(self.call("K_OPENDIR", hl=0xC100, bc=0x1000)[1], 0)
        page = self.lay["PG_DATA"]
        a, cf, *_ = self.call("K_READDIR", af=0xFE00, de=page, hl=0x0200)
        self.assertEqual((a, cf), (1, 0))                                # an entry given
        rec = bytes(self.call("K_SPEEK", af=page << 8, hl=0x0201 + i)[0] for i in range(12))
        self.assertIn(rec.split(b"\0")[0], (b".", b"..", b"F.TXT", b"G.TXT"))
        self.assertEqual(self.m.x1_peek(self.ksym["F_RCOK"]), 0)
        late = self.m.x1_opens_with_copy()
        handle, cf = self.fopen("A:/WORK/G.TXT", FA_READ)
        self.assertEqual(cf, 0)
        a, cf, bc, *_ = self.call("K_FREAD", af=handle << 8, de=page, hl=0x0400, bc=16)
        self.assertEqual((cf, bc), (0, 3))
        self.assertEqual(bytes(self.call("K_SPEEK", af=page << 8, hl=0x0400 + i)[0] for i in range(3)), b"two")
        self.call("K_FCLOSE", af=handle << 8)
        self.assertEqual(self.m.x1_opens_with_copy(), late)              # no 0FH before the 5FH
        self.assertEqual(self.m.x1_peek(self.ksym["F_RCOK"]), 1)      # (kept again)

    def test_another_disk_after_a_key(self):
        # the folder gone while the keys are typed (another disk): not
        # written through the kept cluster
        self.write("A:/WORK/F.TXT", b"one")
        (self.disk / "A" / "WORK" / "F.TXT").unlink()
        (self.disk / "A" / "WORK").rmdir()
        self.call("K_SCANKEY")
        before = self.searches()
        self.assertEqual(self.fopen("A:/WORK/G.TXT", FA_CREATE_TRUNC), (0xFF, 1))
        self.assertGreater(self.searches(), before)
        self.assertFalse((self.disk / "A" / "WORK").exists())

    def test_a_failed_search_not_kept(self):
        self.assertEqual(self.fopen("A:/NOPE/F.TXT", FA_CREATE_TRUNC), (0xFF, 1))
        self.assertEqual(self.m.x1_peek(self.ksym["F_RCOK"]), 0)
        before = self.searches()
        self.assertEqual(self.fopen("A:/NOPE/F.TXT", FA_CREATE_TRUNC), (0xFF, 1))
        self.assertGreater(self.searches(), before)

    def test_forgotten_at_a_folders_rename(self):
        self.write("A:/WORK/F.TXT", b"one")
        self.name("A:/WORK")
        new = self.lay.get("NAME2", 0xC180)
        data = b"A:/MOVED\0"
        self.m.x1_load(new, data, len(data))
        self.assertEqual(self.call("K_FRENAME", hl=0xC100, de=new)[1], 0)
        self.assertEqual(self.m.x1_peek(self.ksym["F_RCOK"]), 0)
        self.assertEqual(self.write("A:/MOVED/G.TXT", b"two"), self.write("A:/OTHER/G.TXT", b"x"))
        self.assertEqual((self.disk / "A" / "MOVED" / "F.TXT").read_bytes(), b"one")


if __name__ == "__main__":
    unittest.main()
