"""Tests for tools/d88.py: LSX-Dodgers' X1 2D disk as a FAT12 volume.

The disks are made here in the shape of LSX-Dodgers 1.64's ldsys.d88 (1.62c's
and 1.63's have the same shape; none is in the repository). When $LDSYS_D88
names a copy of it (or the copy is at ~/.cache/ldhdd/lsx-dodgers-1.64/extract/,
as ldhdd keeps 1.62c's), the real one is read and written too.
"""
import hashlib
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import d88      # noqa: E402
import dist     # noqa: E402

WHEN = 1763000000
REAL = Path(os.environ.get("LDSYS_D88", Path.home() / ".cache/ldhdd/lsx-dodgers-1.64/extract/ldsys.d88"))


def make_disk(tracks=80, track0=None, root_files=()):
    """A 2D D88 as ldsys.d88 is laid out: track 0 R=1, R=10 (256 bytes, in
    that order), R=2..9 (512); tracks 1..79 R=1..9 (512). Sector bytes are
    the logical sector's number (FAT and root made empty); the 256-byte ones
    hold 0xA1 and 0xAA. root_files: [(name, bytes)] put in the root."""
    logical = [bytearray(bytes([n & 0xFF]) * 512) for n in range(10 * tracks)]     # (enough for any shape)
    fat = bytearray(1024)
    fat[0:3] = b"\xFD\xFF\xFF"
    root = bytearray(112 * 32)
    nxt = 2
    for i, (name, content) in enumerate(root_files):
        count = -(-len(content) // 1024)
        clusters = list(range(nxt, nxt + count))
        nxt += count
        disk = d88.Disk.__new__(d88.Disk)
        disk.fat = fat
        for a, b in zip(clusters, clusters[1:] + [0xFFF]):
            d88.Disk.set_entry(disk, a, b)
        root[i * 32:i * 32 + 32] = d88.dir_entry(name, 0x20, clusters[0] if clusters else 0, len(content), (0, 0))
        for k, c in enumerate(clusters):
            s = 11 + (c - 2) * 2
            chunk = content[k * 1024:(k + 1) * 1024].ljust(1024, b"\0")
            logical[s][:] = chunk[:512]
            logical[s + 1][:] = chunk[512:]
    for s in range(0, 4):
        logical[s][:] = fat[(s % 2) * 512:(s % 2 + 1) * 512]
    for s in range(4, 11):
        logical[s][:] = root[(s - 4) * 512:(s - 3) * 512]
    body, offsets, k = bytearray(), [], 0
    for t in range(tracks):
        offsets.append(0x2B0 + len(body))
        sectors = track0 if (t == 0 and track0) else \
            ([(1, 256), (10, 256)] + [(r, 512) for r in range(2, 10)] if t == 0 else [(r, 512) for r in range(1, 10)])
        for r, size in sectors:
            body += struct.pack("<BBBBHBBB5sH", t // 2, t % 2, r, {256: 1, 512: 2}.get(size, 3),
                                len(sectors), 0, 0, 0, bytes(5), size)
            if size == 256:
                body += bytes([0xA0 + r]) * 256
            else:
                body += logical[k][:size].ljust(size, b"\0")
                k += 1
    head = bytearray(0x2B0)
    struct.pack_into("<I", head, 0x1C, 0x2B0 + len(body))
    struct.pack_into(f"<{len(offsets)}I", head, 0x20, *offsets)
    return bytes(head + body)


def sector_at(data, track, r):
    """The bytes of (track, R) found by walking the D88 itself."""
    at = struct.unpack_from("<I", data, 0x20 + 4 * track)[0]
    count = struct.unpack_from("<H", data, at + 4)[0]
    for _ in range(count):
        size = struct.unpack_from("<H", data, at + 14)[0]
        if data[at + 2] == r:
            return data[at + 16:at + 16 + size]
        at += 16 + size
    raise KeyError((track, r))


class Shape(unittest.TestCase):
    def test_logical_sectors(self):
        """Logical 0..7 are track 0's R=2..9, logical 8 is track 1's R=1 (R's
        order, not the order in the file: R=10 comes second on track 0)."""
        data = make_disk()
        disk = d88.Disk(data)
        self.assertEqual(len(disk.logical), 719)
        disk.write(7, b"\x77" * 512)
        disk.write(8, b"\x88" * 512)
        out = bytes(disk.data)
        self.assertEqual(sector_at(out, 0, 9), b"\x77" * 512)
        self.assertEqual(sector_at(out, 1, 1), b"\x88" * 512)
        self.assertEqual(sector_at(out, 0, 10), b"\xAA" * 256)

    def test_refused_shapes(self):
        for what, data in (("tracks", make_disk(tracks=79)),
                           ("track 0", make_disk(track0=[(1, 256)] + [(r, 512) for r in range(2, 11)])),
                           ("a sector size", make_disk(track0=[(1, 256), (10, 256)] + [(r, 512) for r in range(2, 9)]
                                                       + [(9, 1024)])),
                           ("its size", make_disk()[:-1]),
                           ("media", make_disk()[:0x1B] + b"\x10" + make_disk()[0x1C:])):
            with self.subTest(what), self.assertRaises(d88.D88Error):
                d88.Disk(data)

    def test_refused_fats(self):
        disk = d88.Disk(make_disk(root_files=[("A.BIN", b"x" * 2000)]))
        disk.set_entry(3, 2)                                    # A's chain: 2 -> 3 -> 2
        for s in (0, 2):
            disk.write(s, bytes(disk.fat))
        with self.assertRaisesRegex(d88.D88Error, "broken chain"):
            d88.Disk(bytes(disk.data))
        data = bytearray(make_disk(root_files=[("A.BIN", b"x" * 2000)]))
        disk = d88.Disk(bytes(data))
        disk.write(2, bytes(512))                               # the second FAT differs
        with self.assertRaisesRegex(d88.D88Error, "differ"):
            d88.Disk(bytes(disk.data))
        disk = d88.Disk(make_disk(root_files=[("A.BIN", b"x" * 2000), ("B.BIN", b"y" * 100)]))
        root = bytearray(disk.read(4))
        root[32 + 26:32 + 28] = struct.pack("<H", 3)            # B starts in A's chain
        disk.write(4, bytes(root))
        with self.assertRaisesRegex(d88.D88Error, "cluster 3"):
            d88.Disk(bytes(disk.data))


class Add(unittest.TestCase):
    def setUp(self):
        self.data = make_disk(root_files=[("LD.BIN", bytes(range(256)) * 38)])
        self.files = [("EMPTY.TXT", b""), ("ONE.BIN", b"1" * 512), ("TWO.BIN", b"2" * 1024),
                      ("OVER.BIN", bytes(range(256)) * 4 + b"!"), ("BIG.DAT", bytes(i * 7 & 0xFF for i in range(9000)))]

    def test_read_back(self):
        out = d88.add(self.data, "SLANGIDE", self.files, WHEN)
        disk = d88.Disk(out)
        for name, content in self.files:
            self.assertEqual(disk.read_file("SLANGIDE", name), content, name)
        self.assertEqual(disk.read_file(None, "LD.BIN"), bytes(range(256)) * 38)
        self.assertEqual([n for n, _, _ in disk.listing("SLANGIDE")], [n for n, _ in self.files])
        self.assertEqual(sector_at(out, 0, 1), b"\xA1" * 256)
        self.assertEqual(sector_at(out, 0, 10), b"\xAA" * 256)
        self.assertEqual(out[:0x2B0], self.data[:0x2B0])
        self.assertEqual(len(out), len(self.data))

    def test_same_bytes(self):
        self.assertEqual(d88.add(self.data, "SLANGIDE", self.files, WHEN),
                         d88.add(self.data, "SLANGIDE", self.files, WHEN))
        self.assertNotEqual(d88.add(self.data, "SLANGIDE", self.files, WHEN),
                            d88.add(self.data, "SLANGIDE", self.files, WHEN + 86400))

    def test_a_folder_there_is_refused(self):
        once = d88.add(self.data, "SLANGIDE", [("A.SL", b"1")], WHEN)
        with self.assertRaisesRegex(d88.D88Error, "SLANGIDE: there already"):
            d88.add(once, "SLANGIDE", [("B.SL", b"2")], WHEN)

    def test_a_full_folder(self):
        """30 files fill the folder's first cluster with . and ..; one more
        takes a second (a cluster for the end too)."""
        for count in (29, 30, 31):
            with self.subTest(count):
                files = [(f"F{i}.TXT", bytes([i])) for i in range(count)]
                disk = d88.Disk(d88.add(self.data, "SLANGIDE", files, WHEN))
                self.assertEqual([n for n, _, _ in disk.listing("SLANGIDE")], [n for n, _ in files])
                start = disk.find(None, "SLANGIDE", folder=True)[3]
                self.assertEqual(len(disk.chain(start)), 1 if count < 30 else 2)

    def test_stale_entries_stay_hidden(self):
        """The root's end marker is taken for the folder: the next slot ends
        the root, so old bytes after the marker do not become entries. A
        deleted slot before it is used first."""
        disk = d88.Disk(self.data)
        root = bytearray(disk.read(4))
        root[64:96] = d88.dir_entry("OLD.TXT", 0x20, 0, 0, (0, 0))   # after the end (slot 1 is 0)
        disk.write(4, bytes(root))
        out = d88.add(bytes(disk.data), "SLANGIDE", [("A.SL", b"1")], WHEN)
        self.assertEqual([n for n, _, _ in d88.Disk(out).listing()], ["LD.BIN", "SLANGIDE"])
        root[32] = 0xE5                                          # slot 1 deleted, the end at 3
        root[64] = 0xE5
        disk.write(4, bytes(root))
        out = d88.add(bytes(disk.data), "SLANGIDE", [("A.SL", b"1")], WHEN)
        self.assertEqual(d88.Disk(out).read(4)[32:43], b"SLANGIDE   ")

    def test_refused(self):
        free = len(d88.Disk(self.data).free())
        for what, folder, files in (
                ("a name", "SLANGIDE", [("lower.sl", b"")]),
                ("a long name", "SLANGIDE", [("TOOLONGNAME.SL", b"")]),
                ("a folder name", "SLANG/IDE", [("A.SL", b"")]),
                ("twice", "SLANGIDE", [("A.SL", b""), ("A.SL", b"x")]),
                ("room", "SLANGIDE", [("BIG.DAT", bytes(free * 1024))]),
                ("a file, not a folder", "LD.BIN", [("A.SL", b"")])):
            with self.subTest(what), self.assertRaises(d88.D88Error):
                d88.add(self.data, folder, files, WHEN)

    def test_room_to_the_last_cluster(self):
        free = len(d88.Disk(self.data).free())
        out = d88.add(self.data, "SLANGIDE", [("BIG.DAT", bytes(range(256)) * 4 * (free - 1))], WHEN)
        self.assertEqual(d88.Disk(out).free(), [])


class Remove(unittest.TestCase):
    def test_remove(self):
        data = make_disk(root_files=[("LD.BIN", b"L" * 9728), ("TOOL.COM", b"T" * 3000), ("A.COM", b"a")])
        before = d88.Disk(data)
        out = d88.remove(data, ["TOOL.COM", "A.COM"])
        disk = d88.Disk(out)
        self.assertEqual([n for n, _, _ in disk.listing()], ["LD.BIN"])
        self.assertEqual(len(disk.free()), len(before.free()) + 3 + 1)   # their clusters free (both FATs: Disk checks)
        self.assertEqual(disk.read_file(None, "LD.BIN"), b"L" * 9728)
        self.assertEqual(sector_at(out, 0, 1), sector_at(data, 0, 1))
        for names in (["NONE.COM"], ["LD.BIN", "NONE.COM"]):
            with self.subTest(names), self.assertRaisesRegex(d88.D88Error, "not files in the root"):
                d88.remove(data, names)
        with_folder = d88.add(data, "SLANGIDE", [("A.SL", b"1")], WHEN)
        with self.assertRaisesRegex(d88.D88Error, "not files in the root: SLANGIDE"):
            d88.remove(with_folder, ["SLANGIDE"])
        again = d88.add(out, "SLANGIDE", [("A.SL", b"1")], WHEN)          # a deleted slot used first
        self.assertEqual([n for n, _, _ in d88.Disk(again).listing()], ["LD.BIN", "SLANGIDE"])

    def test_room_for_entries(self):
        data = make_disk(root_files=[("LD.BIN", bytes(100))])
        for entries, clusters in ((0, 1), (32, 1), (33, 2), (128, 4)):
            with self.subTest(entries):
                disk = d88.Disk(d88.add(data, "SLANGIDE", [("A.SL", b"1")], WHEN, entries))
                self.assertEqual(len(disk.chain(disk.find(None, "SLANGIDE", folder=True)[3])), clusters)
                self.assertEqual([n for n, _, _ in disk.listing("SLANGIDE")], ["A.SL"])


@unittest.skipUnless(REAL.is_file(), "LSX-Dodgers 1.64's ldsys.d88 not here ($LDSYS_D88)")
class RealDisk(unittest.TestCase):
    def test_list_and_add(self):
        data = REAL.read_bytes()
        disk = d88.Disk(data)
        names = [n for n, _, _ in disk.listing()]
        for name in ("LD.BIN", "EMM.COM", "HDD.COM", "MKDIR.COM"):
            self.assertIn(name, names)
        out = d88.add(data, "SLANGIDE", [("HELLO.SL", b"MAIN() BEGIN END;\r\n")], WHEN)
        self.assertEqual(d88.Disk(out).read_file("SLANGIDE", "HELLO.SL"), b"MAIN() BEGIN END;\r\n")
        self.assertEqual(sector_at(out, 0, 1), sector_at(data, 0, 1))
        self.assertEqual(sector_at(out, 0, 10), sector_at(data, 0, 10))



# LSX-Dodgers 1.64's release zip, when it is here ($LDSYS_ZIP; not in the repository)
REAL_LDSYS_ZIP = Path(os.environ.get("LDSYS_ZIP", Path.home() / ".cache/ldhdd/lsx-dodgers-1.64/zip/ldsys_164.zip"))


@unittest.skipUnless(REAL_LDSYS_ZIP.is_file(), "LSX-Dodgers 1.64's ldsys_164.zip not here ($LDSYS_ZIP)")
class RealLdsys(unittest.TestCase):
    def test_the_release_zip_passes(self):
        # tools/dist.py's ldsys with LDSYS_SHA256 as it is: the release's zip and the ldsys.d88 in it
        data = dist.ldsys(REAL_LDSYS_ZIP)
        self.assertEqual(hashlib.sha256(data).hexdigest(), dist.LDSYS_SHA256)
        with tempfile.TemporaryDirectory() as work:
            (Path(work) / "ldsys.d88").write_bytes(data)
            self.assertEqual(dist.ldsys(Path(work) / "ldsys.d88"), data)

if __name__ == "__main__":
    unittest.main()
