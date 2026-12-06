#!/usr/bin/env python3
"""LSX-Dodgers' X1 system disk (a 2D D88) as a FAT12 volume. Standard library only.

Usage: python3 tools/d88.py ls DISK [FOLDER]
       python3 tools/d88.py add DISK OUTPUT FOLDER FILE...

The disk is the shape of LSX-Dodgers 1.64's ldsys.d88 (1.62c's and 1.63's too; docs/x1.md, "配布"):
80 tracks (track t: C = t / 2, H = t % 2). Track 0 holds R=1 and R=10 of 256
bytes (the X1's IPL: never read or written here) and R=2..9 of 512 bytes;
tracks 1..79 hold R=1..9 of 512 bytes. The 512-byte sectors, track by track
and in R's order within a track, are the volume's logical sectors 0..718:
FAT12 with media FDH, two FATs of 2 sectors (0-1, 2-3), a root of 112
entries (4-10), clusters of 2 sectors from sector 11 (clusters 2..355).
A disk of another shape is refused.

remove (a function: tools/dist.py) deletes root files. add writes a new disk: a new FOLDER (one level under the root; one there
already is refused) with the files, 8.3 names in capitals. Everything is checked first (the
disk's FATs and chains, the names, the room); nothing is written when a
check fails. The result is read back and compared. The same input and
time give the same bytes.
"""

import argparse
from pathlib import Path
import re
import struct
import sys
import time

HEADER = 0x2B0
TRACKS = 80
SECTOR = 512
FAT_SECTORS = 2
ROOT_AT, ROOT_ENTRIES = 4, 112
DATA_AT = 11
CLUSTER = 2                                    # sectors
FIRST, LAST = 2, 355                           # data clusters
EOC = 0xFFF
NAME = re.compile(r"^[A-Z0-9!#$%&'()\-@^_`{}~]{1,8}(?:\.[A-Z0-9!#$%&'()\-@^_`{}~]{1,3})?$")


class D88Error(Exception):
    pass


def fat_time(when):
    """FAT's (time, date) of a Unix time (UTC), 1980 at the earliest."""
    t = time.gmtime(max(when, 315532800))
    return (t.tm_hour << 11 | t.tm_min << 5 | t.tm_sec // 2,
            (t.tm_year - 1980) << 9 | t.tm_mon << 5 | t.tm_mday)


class Disk:
    def __init__(self, data):
        self.data = bytearray(data)
        if len(data) < HEADER or struct.unpack_from("<I", data, 0x1C)[0] != len(data) or data[0x1B] != 0x00:
            raise D88Error("not a 2D D88 (its size or media)")
        offsets = struct.unpack_from("<164I", data, 0x20)
        if not all(offsets[:TRACKS]) or any(offsets[TRACKS:]):
            raise D88Error(f"not {TRACKS} tracks")
        self.logical = []                          # logical sector -> its bytes' place in data
        for t, at in enumerate(offsets[:TRACKS]):
            sectors = {}
            count = struct.unpack_from("<H", data, at + 4)[0] if at + 16 <= len(data) else 0
            for _ in range(count):
                if at + 16 > len(data):
                    raise D88Error(f"track {t}: cut short")
                c, h, r, n, _, _, _, _, _, size = struct.unpack_from("<BBBBHBBB5sH", data, at)
                if (c, h) != (t // 2, t % 2) or r in sectors or at + 16 + size > len(data) or size != 128 << n:
                    raise D88Error(f"track {t}: sector R={r} not in its place")
                sectors[r] = (at + 16, size)
                at += 16 + size
            want = ({1: 256, 10: 256} | {r: SECTOR for r in range(2, 10)}) if t == 0 else \
                {r: SECTOR for r in range(1, 10)}
            if {r: size for r, (_, size) in sectors.items()} != want:
                raise D88Error(f"track {t}: not the sectors of LSX-Dodgers' 2D disk")
            self.logical += [sectors[r][0] for r in sorted(want) if want[r] == SECTOR]
        fats = [self.read(s, FAT_SECTORS) for s in (0, FAT_SECTORS)]
        if fats[0][:3] != b"\xFD\xFF\xFF" or fats[0] != fats[1]:
            raise D88Error("the FATs: not media FDH, or the two differ")
        self.fat = bytearray(fats[0])
        self.check()

    def read(self, sector, count=1):
        return b"".join(bytes(self.data[self.logical[s]:self.logical[s] + SECTOR])
                        for s in range(sector, sector + count))

    def write(self, sector, data):
        for k in range(0, len(data), SECTOR):
            at = self.logical[sector + k // SECTOR]
            self.data[at:at + SECTOR] = data[k:k + SECTOR].ljust(SECTOR, b"\0")

    def entry(self, n):
        v = self.fat[n * 3 // 2] | self.fat[n * 3 // 2 + 1] << 8
        return v >> 4 if n & 1 else v & 0xFFF

    def set_entry(self, n, value):
        at = n * 3 // 2
        v = self.fat[at] | self.fat[at + 1] << 8
        v = (v & 0x000F) | value << 4 if n & 1 else (v & 0xF000) | value
        self.fat[at], self.fat[at + 1] = v & 0xFF, v >> 8

    def chain(self, start):
        """The clusters of a chain from start (refused: out of range, a loop)."""
        clusters, seen = [], set()
        n = start
        while True:
            if not FIRST <= n <= LAST or n in seen:
                raise D88Error(f"a broken chain from cluster {start}")
            clusters.append(n)
            seen.add(n)
            n = self.entry(n)
            if n >= 0xFF8:
                return clusters

    def cluster_sector(self, n):
        return DATA_AT + (n - FIRST) * CLUSTER

    def folder(self, start):
        """(entries bytes, places) of the root (start None) or a folder's chain."""
        if start is None:
            return self.read(ROOT_AT, ROOT_ENTRIES * 32 // SECTOR), None
        clusters = self.chain(start)
        return b"".join(self.read(self.cluster_sector(c), CLUSTER) for c in clusters), clusters

    @staticmethod
    def entries(raw):
        """[(index, name, attr, start, size)] of a folder's used entries (no
        volume label, no long names, no "." or "..")."""
        out = []
        for i in range(len(raw) // 32):
            e = raw[i * 32:i * 32 + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5 or e[11] & 0x08 or e[0] == 0x2E:
                continue
            base, ext = e[:8].decode("latin-1").rstrip(), e[8:11].decode("latin-1").rstrip()
            out.append((i, base + ("." + ext if ext else ""), e[11],
                        struct.unpack_from("<H", e, 26)[0], struct.unpack_from("<I", e, 28)[0]))
        return out

    def check(self):
        """Every file's and folder's chain in range, no loop, no cluster twice."""
        owner = {}

        def walk(start, path):
            raw, _ = self.folder(start)
            for _, name, attr, first, size in self.entries(raw):
                if first == 0:
                    if attr & 0x10 or size:
                        raise D88Error(f"{path}{name}: no clusters")
                    continue
                for c in self.chain(first):
                    if c in owner:
                        raise D88Error(f"cluster {c}: in {owner[c]} and {path}{name}")
                    owner[c] = path + name
                if attr & 0x10:
                    walk(first, f"{path}{name}/")
                elif -(-size // (CLUSTER * SECTOR)) != len(self.chain(first)):
                    raise D88Error(f"{path}{name}: its size and its chain differ")
        walk(None, "/")
        return owner

    def free(self):
        return [n for n in range(FIRST, LAST + 1) if self.entry(n) == 0]

    def listing(self, folder=None):
        start = None
        if folder:
            start = self.find(None, folder, folder=True)[3]
        raw, _ = self.folder(start)
        return [(name, attr, size) for _, name, attr, _, size in self.entries(raw)]

    def find(self, start, name, folder=False):
        raw, _ = self.folder(start)
        for found in self.entries(raw):
            if found[1] == name and bool(found[2] & 0x10) == folder:
                return found
        raise D88Error(f"{name}: not there")

    def read_file(self, folder, name):
        start = self.find(None, folder, folder=True)[3] if folder else None
        _, _, _, first, size = self.find(start, name)
        data = b"".join(self.read(self.cluster_sector(c), CLUSTER) for c in self.chain(first)) if first else b""
        return data[:size]


def dir_entry(name, attr, start, size, stamp):
    """32 bytes; name "NAME.EXT", or "." / ".." as they are."""
    base, _, ext = name.partition(".") if name not in (".", "..") else (name, "", "")
    return (base.ljust(8) + ext.ljust(3)).encode("ascii") + bytes((attr,)) + bytes(10) + \
        struct.pack("<HHHI", stamp[0], stamp[1], start, size)


def add(data, folder, files, when, entries=0):
    """A new disk: data with a new folder FOLDER in the root holding files
    [(name, bytes)], its clusters room for entries entries at least (LSX-
    Dodgers 1.62c loses a file when it makes a folder longer itself; 1.63
    and 1.64 do not, and the room is kept: docs/x1.md, "配布").
    A FOLDER there already is refused (the release makes
    it once, on LSX-Dodgers' disk as it comes)."""
    disk = Disk(data)
    names = [folder] + [name for name, _ in files]
    bad = [n for n in names if not NAME.match(n)]
    if bad:
        raise D88Error(f"not 8.3 names in capitals: {', '.join(bad)}")
    if len(set(n for n, _ in files)) != len(files):
        raise D88Error("a name twice")
    stamp = fat_time(when)
    root = bytearray(disk.folder(None)[0])
    if folder in {e[1] for e in disk.entries(root)}:
        raise D88Error(f"{folder}: there already")
    # the root's slot: a deleted one, else the end marker (the next slot then
    # becomes the end: what lies after the marker is not entries)
    slots = [i for i in range(ROOT_ENTRIES) if root[i * 32] == 0xE5]
    end = next((i for i in range(ROOT_ENTRIES) if root[i * 32] == 0), None)
    if end is not None:
        slots = [i for i in slots if i < end] + [end]
    if not slots:
        raise D88Error("the root is full")
    per = CLUSTER * SECTOR
    folder_clusters = -(-max(2 + len(files) + 1, entries) * 32 // per)  # ., .., the files, an end
    want = sum(-(-len(d) // per) for _, d in files) + folder_clusters
    free = disk.free()
    if want > len(free):
        raise D88Error(f"not enough room: {want} clusters wanted, {len(free)} free")
    free = iter(free)

    def take(count):
        got = [next(free) for _ in range(count)]
        for a, b in zip(got, got[1:] + [EOC]):
            disk.set_entry(a, b)
        return got

    chain = take(folder_clusters)
    raw = bytearray(folder_clusters * per)
    raw[0:32] = dir_entry(".", 0x10, chain[0], 0, stamp)
    raw[32:64] = dir_entry("..", 0x10, 0, 0, stamp)                   # (the root: 0)
    slot = slots[0]
    root[slot * 32:slot * 32 + 32] = dir_entry(folder, 0x10, chain[0], 0, stamp)
    if slot == end and slot + 1 < ROOT_ENTRIES:
        root[(slot + 1) * 32] = 0
    disk.write(ROOT_AT, bytes(root))
    for index, (name, content) in enumerate(files, 2):
        clusters = take(-(-len(content) // per)) if content else []
        for k, c in enumerate(clusters):
            disk.write(disk.cluster_sector(c), content[k * per:(k + 1) * per])
        raw[index * 32:index * 32 + 32] = dir_entry(name, 0x20, clusters[0] if clusters else 0, len(content), stamp)
    for k, c in enumerate(chain):
        disk.write(disk.cluster_sector(c), bytes(raw[k * per:(k + 1) * per]))
    for s in (0, FAT_SECTORS):
        disk.write(s, bytes(disk.fat))
    out = bytes(disk.data)
    again = Disk(out)                                  # read back: the shape, the FATs, the chains
    listed = [n for n, _, _ in again.listing(folder)]
    if listed != [n for n, _ in files]:
        raise D88Error(f"{folder}: not the files written")
    for name, content in files:
        if again.read_file(folder, name) != content:
            raise D88Error(f"{name}: not as written")
    return out


def remove(data, names):
    """A new disk: data with the root's files names deleted (their entries
    marked E5H, their clusters free in both FATs; the bytes stay). Each must
    be a file in the root."""
    disk = Disk(data)
    root = bytearray(disk.folder(None)[0])
    found = {e[1]: e for e in disk.entries(root) if not e[2] & 0x10}
    missing = [n for n in names if n not in found]
    if missing:
        raise D88Error(f"not files in the root: {', '.join(missing)}")
    for name in names:
        index, _, _, first, _ = found[name]
        for c in (disk.chain(first) if first else []):
            disk.set_entry(c, 0)
        root[index * 32] = 0xE5
    disk.write(ROOT_AT, bytes(root))
    for s in (0, FAT_SECTORS):
        disk.write(s, bytes(disk.fat))
    out = bytes(disk.data)
    left = [n for n, _, _ in Disk(out).listing()]                 # read back
    if set(left) & set(names):
        raise D88Error("not removed")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    ls = sub.add_parser("ls")
    ls.add_argument("disk", type=Path)
    ls.add_argument("folder", nargs="?")
    put = sub.add_parser("add")
    put.add_argument("disk", type=Path)
    put.add_argument("output", type=Path)
    put.add_argument("folder")
    put.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "ls":
            disk = Disk(args.disk.read_bytes())
            for name, attr, size in disk.listing(args.folder):
                print(f"{name:12} {'<DIR>' if attr & 0x10 else size:>8}")
            print(f"free: {len(disk.free())} clusters ({len(disk.free()) * CLUSTER * SECTOR} bytes)")
        else:
            out = add(args.disk.read_bytes(), args.folder,
                      [(p.name, p.read_bytes()) for p in args.files], int(time.time()))
            try:
                with open(args.output, "xb") as written:          # (never over a file)
                    written.write(out)
            except FileExistsError:
                raise D88Error(f"{args.output}: there already") from None
            print(f"Wrote {args.output}")
    except D88Error as error:
        sys.exit(f"d88: {error}")


if __name__ == "__main__":
    main()
