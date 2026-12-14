#!/usr/bin/env python3
"""Make the release package SLANGIDE-<version>.zip. Standard library only.

Usage: python3 tools/dist.py [--output DIR] [--runtime DIR] [--assembler PATH] [--allow-dirty]
       python3 tools/dist.py --host x1 --ldsys ldsys_164.zip --ldhdd ldhdd.py [--include DIR] ...
       python3 tools/dist.py --host msx ...      (SLANGIDE-MSX-<version>.zip)

1. The working tree must have no uncommitted changes to tracked files
   (--allow-dirty lets it through and names the package ...-dirty).
2. tools/build.py builds the NEX into <output>/build.
3. The files are gathered and checked; any missing piece stops the tool.
4. <output>/SLANGIDE-<version>.zip and .sha256 are written. The same commit
   gives the same bytes (names in order, the commit's time, fixed attributes).

The READMEs at the top of the package are made from manual/README.md and
manual/README.en.md, their links into manual/ given the "manual/" prefix. The
two must have the same structure (readme_shape). The repository's own
README.md and README.en.md are written by hand: the page for both machines.
The version is the DB "n.n.n" line of src/version.inc. LICENSE-SLANG.txt and
LICENSE-APACHE-2.0.txt are dist/'s, copies of the SLANG-compiler tree's
LICENSE and LICENSE-APACHE-2.0.txt (tests/test_dist.py checks they match).
"""

import argparse
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import libpack  # noqa: E402  (runtime_dir(), the same default as tools/build.py)

TITLE = "SLANG IDE {} for ZX Spectrum Next"
PAGE_LINE = re.compile(r"^//#PAGE\s+\d+\s+(\S+)", re.M)
LINK = re.compile(r"\]\(([^)\s]+)\)")
LOCAL_LINK = re.compile(r"\]\((?![a-z]+:|#)([^)\s]+)\)")
MANUAL_NAME = re.compile(r"manual/([\w.-]+\.md)")


class DistError(Exception):
    pass


def version(root):
    text = (root / "src/version.inc").read_text(encoding="utf-8")
    found = re.findall(r'^\s+DB\s+"(\d+\.\d+\.\d+)"\s*$', text, re.M)
    if len(found) != 1 or len(re.findall(r"^\s*[^;\s]", text, re.M)) != 1:
        raise DistError('src/version.inc: not one line DB "n.n.n"')
    return found[0]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True).stdout


def dirty(root):
    return git(root, "status", "--porcelain", "--untracked-files=no").strip() != ""


def commit_time(root):
    return int(git(root, "log", "-1", "--format=%ct").strip())


def top_readme(text):
    """manual/README.md as read from the folder above manual/."""
    return LOCAL_LINK.sub(r"](manual/\1)", text)


READMES = ("README.md", "README.en.md")
URL_MARK = "【URL 未定】"


def readme_shape(text):
    """What the Japanese and English READMEs must share: heading levels,
    table sizes, the code, link and picture ("!") targets (the language
    switch counted as one), and the URL mark."""
    code = re.findall(r"^```\n(.*?)^```$", text, re.M | re.S)
    prose = re.sub(r"^```\n.*?^```$", "", text, flags=re.M | re.S)
    headings = [len(m) for m in re.findall(r"^(#+) ", prose, re.M)]
    tables, rows = [], 0
    for line in prose.split("\n") + [""]:
        if line.startswith("|"):
            rows += 1
        elif rows:
            tables.append(rows)
            rows = 0
    links = [bang + ("README" if t in READMES else t)
             for bang, t in re.findall(r"(!?)\[[^\]]*\]\(([^)\s]+)\)", prose)]
    return {"headings": headings, "tables": tables, "code": code, "links": links,
            "URL mark": prose.count(URL_MARK)}


def read_text(path):
    if not path.is_file():
        raise DistError(f"missing: {path}")
    return path.read_text(encoding="utf-8")


def gather(root, nex, ver):
    """{path in the package: bytes} for the tree at root and the built NEX.
    Checks every rule; raises DistError."""
    files = {}
    manual = root / "manual"
    shapes = {}
    for name in READMES:
        if not (manual / name).is_file():
            raise DistError(f"manual/{name}: missing")
        text = read_text(manual / name)
        shapes[name] = readme_shape(text)
        files[name] = top_readme(text).encode("utf-8")
    for key, value in shapes["README.md"].items():
        if shapes["README.en.md"][key] != value:
            raise DistError(f"manual/README.en.md does not match manual/README.md: {key}")
    changes = read_text(root / "dist/CHANGES.md")
    if not re.search(rf"^## {re.escape(ver)}$", changes, re.M):
        raise DistError(f"dist/CHANGES.md: no section ## {ver}")
    files["CHANGES.md"] = changes.encode("utf-8")
    files["THIRD_PARTY_NOTICES.md"] = read_text(root / "dist/THIRD_PARTY_NOTICES.md").encode("utf-8")
    sources = {"LICENSE.txt": root / "LICENSE",
               "LICENSE-SLANG.txt": root / "dist/LICENSE-SLANG.txt",
               "LICENSE-APACHE-2.0.txt": root / "dist/LICENSE-APACHE-2.0.txt"}
    for name, path in sources.items():
        if not path.is_file():
            raise DistError(f"missing: {path}")
        files[name] = path.read_bytes()
    head = [line.strip() for line in files["LICENSE-APACHE-2.0.txt"].decode("utf-8").splitlines()
            if line.strip()][:2]
    if head != ["Apache License", "Version 2.0, January 2004"]:
        raise DistError(f"{sources['LICENSE-APACHE-2.0.txt']}: not the Apache License 2.0")

    check_notices(root, "dist/notices.txt", files, READMES + ("THIRD_PARTY_NOTICES.md",))

    if TITLE.format(ver).encode("ascii") not in nex:
        raise DistError(f"the NEX has no title \"{TITLE.format(ver)}\"")
    files["SLANGIDE/SLANGIDE.NEX"] = nex

    samples = root / "samples"
    data = set()
    for program in sorted(samples.glob("*.SL")):
        files[f"SLANGIDE/{program.name}"] = program.read_bytes()
        data.update(PAGE_LINE.findall(program.read_text(encoding="utf-8")))
    if not any(name.endswith(".SL") for name in files):
        raise DistError("samples/: no .SL")
    for name in sorted(data | {"ARKOS.TXT"}):
        if not (samples / name).is_file():
            raise DistError(f"samples/{name}: missing (read by //#PAGE)")
        files[f"SLANGIDE/{name}"] = (samples / name).read_bytes()
    for path in samples.iterdir():
        if f"SLANGIDE/{path.name}" not in files:
            raise DistError(f"samples/{path.name}: not a sample, nor read by one")

    files.update(manual_files(root, [files[doc].decode("utf-8")
                                     for doc in READMES + ("THIRD_PARTY_NOTICES.md", "CHANGES.md")]))
    return files


def manual_files(root, top_texts):
    """{"manual/...": bytes}: the Next manual's pages and pictures. The top
    documents (top_texts) send readers to manual/ pages; each must be there,
    and every page links on to the rest."""
    manual = root / "manual"
    files = {}
    named = set()
    for text in top_texts:
        named.update(MANUAL_NAME.findall(text))
    for name in sorted(named):
        if not (manual / name).is_file():
            raise DistError(f"manual/{name}: missing")
    # Pages may link to each other and to images/ (the pictures): nothing
    # outside manual/, nothing missing, and no picture left unused.
    images = sorted((manual / "images").glob("*")) if (manual / "images").is_dir() else []
    used = set()
    for page in sorted(manual.glob("*.md")):
        text = page.read_text(encoding="utf-8")
        for target in LINK.findall(text):
            if re.match(r"[a-z]+:", target) or target.startswith("#"):
                continue
            target = target.split("#")[0]
            if not re.fullmatch(r"(images/)?[\w.-]+", target) or not (manual / target).is_file():
                raise DistError(f"manual/{page.name}: broken link {target}")
            used.add(target)
        files[f"manual/{page.name}"] = page.read_bytes()
    for image in images:
        if f"images/{image.name}" not in used:
            raise DistError(f"manual/images/{image.name}: not used by any page")
        files[f"manual/images/{image.name}"] = image.read_bytes()
    return files


def check_notices(root, listing, files, docs):
    """Each file the listing names is in the package and named by each of docs."""
    notices = read_text(root / listing).split()
    if not notices:
        raise DistError(f"{listing} is empty")
    for name in notices:
        if name not in files:
            raise DistError(f"{listing}: {name} is not in the package")
        for doc in docs:
            if name not in files[doc].decode("utf-8"):
                raise DistError(f"{doc} does not name {name}")


# ---- the X1 package (docs/x1.md, "配布") ----

# ldsys.d88 of LSX-Dodgers 1.64 for the X1 (in ldsys_164.zip of tablacus/LSX-Dodgers' release;
# 1.63's was ldsys_163.zip, 64289b40...41c9; 1.62c's dsys_162c.zip, e748ab15...9c47). The IDE
# starts on 1.62c and later
LDSYS_SHA256 = "2053e814ca4a8e8272673900289eb09c58344b6b5bf209a44df32b353a35cd4c"
# LSX-Dodgers' files SLANGIDE.D88 keeps (the rest of the system disk's root goes, for room):
# LSX itself, HDD.COM (a hard disk or the VHD as H:), MODE.COM (the screen's width), SC.COM,
# EMM.COM (EMM 5), FORMAT.COM (FORMAT E:), FAKEFREE.COM (a large hard disk): manual-x1
X1_D88_SYSTEM = ("LD.BIN", "HDD.COM", "MODE.COM", "SC.COM", "EMM.COM", "FORMAT.COM", "FAKEFREE.COM")
X1_D88_FOLDER_ENTRIES = 128    # \SLANGIDE on the D88: room made beforehand (4 clusters), as on the VHD
# the samples SLANGIDE.D88 holds (a 2D disk: the IDE and the .LIB files leave about 21KB)
X1_D88_SAMPLES = ("MANDEL.SL", "FURUI.SL", "FMANDEL.SL", "LINE.SL", "SCREEN.SL", "SOUND.SL",
                  "INPUT.SL", "MAGICSMP.SL", "STARS_X1.SL", "SPRTEST.SL", "MUSIC.SL")
# the files samples-x1/MUSIC.SL reads (the Arkos player, the song, the effects) and the
# player's licence: in SLANGIDE/ beside the samples, and on the D88 with MUSIC.SL
X1_SAMPLE_DATA = ("PSGAKM.BIN", "BGM.AKM", "SE.AKX", "ARKOS.TXT")
X1_LICENSES = {"LICENSE.txt": "LICENSE", "LICENSE-SLANG.txt": "dist/LICENSE-SLANG.txt",
               "LICENSE-APACHE-2.0.txt": "dist/LICENSE-APACHE-2.0.txt",
               "LICENSE-GRAPH_LIB.txt": "dist/LICENSE-GRAPH_LIB.txt",
               "LICENSE-LSX-Dodgers.txt": "dist/LICENSE-LSX-Dodgers.txt",
               "LICENSE-LD-hdd.txt": "dist/LICENSE-LD-hdd.txt"}
VHD_SIZE = "32M"


def ldsys(path):
    """The bytes of ldsys.d88, given as itself or as ldsys_164.zip; its
    SHA-256 must be LDSYS_SHA256."""
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as package:
                data = package.read("ldsys.d88")
        else:
            data = Path(path).read_bytes()
    except (OSError, KeyError) as error:
        raise DistError(f"--ldsys {path}: {error}") from None
    if sha256(data) != LDSYS_SHA256:
        raise DistError(f"--ldsys {path}: not LSX-Dodgers 1.64's ldsys.d88 (its SHA-256)")
    return data


def gather_x1(root, com, dat, include, ver, system, make_vhd, when):
    """{path in the package: bytes} of the X1 package: the documents, the
    SLANGIDE folder (COM, DAT, the .LIB files the DAT was built from, the
    samples and X1_SAMPLE_DATA), the Next manual (the X1 one sends readers there), SLANGIDE.D88
    (system: ldsys.d88 with only X1_D88_SYSTEM in its root, and the folder,
    X1_D88_SAMPLES only) and SLANGIDE.VHD
    (make_vhd(the folder's files) -> bytes). Raises DistError."""
    import build
    import d88
    files = {}
    readme = read_text(root / "manual-x1/README.md")
    local = [t for t in LINK.findall(readme) if not re.match(r"[a-z]+:", t) and not t.startswith("#")]
    if local:
        raise DistError(f"manual-x1/README.md: links into the repository ({', '.join(local)})")
    files["README.md"] = readme.encode("utf-8")
    changes = read_text(root / "dist/CHANGES.md")
    if not re.search(rf"^## {re.escape(ver)}$", changes, re.M):
        raise DistError(f"dist/CHANGES.md: no section ## {ver}")
    files["CHANGES.md"] = changes.encode("utf-8")
    files["THIRD_PARTY_NOTICES.md"] = read_text(root / "dist/x1/THIRD_PARTY_NOTICES.md").encode("utf-8")
    files["SAMPLES.md"] = read_text(root / "samples-x1/README.md").encode("utf-8")
    for name, source in X1_LICENSES.items():
        if not (root / source).is_file():
            raise DistError(f"missing: {root / source}")
        files[name] = (root / source).read_bytes()

    if dat[4:12] != ver.encode()[:8].ljust(8, b"\0"):
        raise DistError(f"SLANGIDE.DAT is not of version {ver}")
    folder = {"SLANGIDE.COM": com, "SLANGIDE.DAT": dat}
    try:
        folder.update(build.x1_shipped(build.x1_dat_libraries(dat), include))
    except (ValueError, OSError) as error:
        raise DistError(f"the .LIB files: {error}") from None
    samples = sorted((root / "samples-x1").glob("*.SL"))
    if not samples:
        raise DistError("samples-x1/: no .SL")
    for path in samples:
        folder[path.name] = path.read_bytes()
    for name in X1_SAMPLE_DATA:
        if not (root / "samples-x1" / name).is_file():
            raise DistError(f"samples-x1/{name}: missing (read by MUSIC.SL)")
        folder[name] = (root / "samples-x1" / name).read_bytes()
    expected = {path.name for path in samples} | set(X1_SAMPLE_DATA) | {"README.md"}
    for path in (root / "samples-x1").iterdir():
        if path.name not in expected:
            raise DistError(f"samples-x1/{path.name}: not a sample, nor read by one")
    missing = [name for name in X1_D88_SAMPLES if name not in folder]
    if missing:
        raise DistError(f"X1_D88_SAMPLES: not in samples-x1/: {', '.join(missing)}")
    files.update({f"SLANGIDE/{name}": data for name, data in folder.items()})
    check_notices(root, "dist/x1/notices.txt", files, ("README.md", "THIRD_PARTY_NOTICES.md"))
    files.update(manual_files(root, [readme]))

    on_disk = [(name, data) for name, data in folder.items()
               if not name.endswith(".SL") or name in X1_D88_SAMPLES]
    try:
        disk = d88.Disk(system)
        root = [name for name, attr, _ in disk.listing() if not attr & 0x10]
        missing = [name for name in X1_D88_SYSTEM if name not in root]
        if missing:
            raise DistError(f"the system disk: no {', '.join(missing)}")
        slim = d88.remove(system, [name for name in root if name not in X1_D88_SYSTEM])
        files["SLANGIDE.D88"] = d88.add(slim, "SLANGIDE", on_disk, when, X1_D88_FOLDER_ENTRIES)
    except d88.D88Error as error:
        raise DistError(f"SLANGIDE.D88: {error}") from None
    files["SLANGIDE.VHD"] = make_vhd(folder)
    return files


# ---- the MSX package (docs/development.md, "MSX 用配布 ZIP") ----

# the files the samples read besides their #INCLUDEs: MSX2PIC.SL's picture (VDP_BLOAD)
MSX_SAMPLE_DATA = ("PIC.SC5",)
MSX_LICENSES = {"LICENSE.txt": "LICENSE", "LICENSE-SLANG.txt": "dist/LICENSE-SLANG.txt",
                "LICENSE-APACHE-2.0.txt": "dist/LICENSE-APACHE-2.0.txt"}
MSX_NAME = re.compile(r"[A-Z0-9_-]{1,8}(\.[A-Z0-9_-]{1,3})?")    # MSX-DOS's 8.3, as the samples are
INCLUDE_LINE = re.compile(r"^\s*#INCLUDE\s+(\S+)", re.M | re.I)


def no_repository_links(name, text):
    local = [t for t in LINK.findall(text) if not re.match(r"[a-z]+:", t) and not t.startswith("#")]
    if local:
        raise DistError(f"{name}: links into the repository ({', '.join(local)})")


def gather_msx(root, com, dat, ver):
    """{path in the package: bytes} of the MSX package: the documents
    (README.md is manual-msx/README.md, SAMPLES.md samples-msx/README.md),
    the licences, the SLANGIDE folder (SLANG.COM, SLANG.DAT, the samples, what
    they #INCLUDE, the batch files and MSX_SAMPLE_DATA) and the Next manual
    (the MSX one sends readers there for the language). Raises DistError."""
    files = {}
    readme = read_text(root / "manual-msx/README.md")
    no_repository_links("manual-msx/README.md", readme)
    files["README.md"] = readme.encode("utf-8")
    samples_readme = read_text(root / "samples-msx/README.md")
    no_repository_links("samples-msx/README.md", samples_readme)
    files["SAMPLES.md"] = samples_readme.encode("utf-8")
    changes = read_text(root / "dist/CHANGES.md")
    if not re.search(rf"^## {re.escape(ver)}$", changes, re.M):
        raise DistError(f"dist/CHANGES.md: no section ## {ver}")
    files["CHANGES.md"] = changes.encode("utf-8")
    files["THIRD_PARTY_NOTICES.md"] = read_text(root / "dist/msx/THIRD_PARTY_NOTICES.md").encode("utf-8")
    for name, source in MSX_LICENSES.items():
        if not (root / source).is_file():
            raise DistError(f"missing: {root / source}")
        files[name] = (root / source).read_bytes()

    if dat[:4] != b"SLD1":
        raise DistError("SLANG.DAT: not a SLANG.DAT (its header is not SLD1)")
    if dat[4:12] != ver.encode()[:8].ljust(8, b"\0"):
        raise DistError(f"SLANG.DAT is not of version {ver}")
    if com.count(ver.encode()[:8].ljust(8, b"\0")) != 1:
        raise DistError(f"SLANG.COM is not of version {ver}")
    folder = {"SLANG.COM": com, "SLANG.DAT": dat}
    samples = root / "samples-msx"
    programs = sorted(samples.glob("*.SL"))
    if not programs:
        raise DistError("samples-msx/: no .SL")
    wanted = {}
    for path in programs + sorted(samples.glob("*.BAT")):
        wanted[path.name] = path.name
    for path in programs:
        for name in INCLUDE_LINE.findall(path.read_text(encoding="ascii", errors="replace")):
            wanted.setdefault(name.strip('"'), f"{path.name}'s #INCLUDE")
    for name in MSX_SAMPLE_DATA:
        wanted.setdefault(name, "a sample's data")
    for name, why in sorted(wanted.items()):
        if not (samples / name).is_file():
            raise DistError(f"samples-msx/{name}: missing ({why})")
    for path in sorted(samples.iterdir()):
        if path.name == "README.md":
            continue
        if path.name not in wanted:
            raise DistError(f"samples-msx/{path.name}: not a sample, nor read by one")
        if not MSX_NAME.fullmatch(path.name) or path.name in folder:
            raise DistError(f"samples-msx/{path.name}: not a name for the MSX folder (8.3, capitals, not SLANG's)")
        folder[path.name] = path.read_bytes()
    files.update({f"SLANGIDE/{name}": data for name, data in folder.items()})
    check_notices(root, "dist/msx/notices.txt", files, ("README.md", "THIRD_PARTY_NOTICES.md"))
    files.update(manual_files(root, [readme]))
    return files


VHD_FOLDER_CLUSTERS = 4       # \SLANGIDE's directory made this long beforehand


def grow_folder(image, name, clusters):
    """image (a fixed VHD, or a raw disk: an MBR, its first partition FAT16)
    with the root's folder name given clusters for its entries, the new ones
    empty, in both FATs. LSX-Dodgers 1.62c, when it makes a folder one
    cluster longer, links 256 clusters to it (COPEN in LDFILE.ASM: LD B,1
    where WRDF counts BC); when it can, it writes the new entry in the last
    of them, where it does not read, and when the room runs out it stops with
    the clusters linked so far left (FAT16 and FAT12 alike). So the folder is
    made long enough that LSX need not (docs/x1.md, "配布"). 1.63 and 1.64 link
    one (BC = 1); the room is kept (no harm on them; it helps if the image's LSX
    is made 1.62c). It is the image's folder's only: copied files do not take it."""
    data = bytearray(image)
    if data[510:512] != b"\x55\xAA":
        raise DistError("the VHD: no MBR")
    first_sector, sectors = struct.unpack_from("<II", data, 0x1C6)
    start = first_sector * 512
    disk = len(data) - 512 if data[-512:-504] == b"conectix" else len(data)   # (a fixed VHD's footer)
    if not first_sector or not sectors or start + sectors * 512 > disk:
        raise DistError("the VHD: its partition is not within the disk")
    bps, spc, reserved, fats, roots, small, _, fat_size = struct.unpack_from("<HBHBHHBH", data, start + 11)
    total = small or struct.unpack_from("<I", data, start + 32)[0]
    if bps != 512 or not spc or fats != 2 or data[start + 54:start + 59] != b"FAT16" or not 0 < total <= sectors:
        raise DistError("the VHD: not FAT16 of 512-byte sectors and two FATs, within its partition")
    fat_at = [start + (reserved + k * fat_size) * 512 for k in range(fats)]
    root_at = start + (reserved + fats * fat_size) * 512
    data_at = root_at + roots * 32
    if not reserved or not fat_size or data_at >= start + total * 512:
        raise DistError("the VHD: its FATs and root not within its volume")
    if data[fat_at[0]:fat_at[0] + fat_size * 512] != data[fat_at[1]:fat_at[1] + fat_size * 512]:
        raise DistError("the VHD: its two FATs differ")
    size = spc * 512
    # the clusters the volume has (its sectors after the root), no more than the FAT holds:
    # never into what follows the partition (a VHD's footer)
    count = min(fat_size * 256, (start + total * 512 - data_at) // size + 2)

    def entry(n):
        return struct.unpack_from("<H", data, fat_at[0] + 2 * n)[0]

    def set_entry(n, value):
        for at in fat_at:
            struct.pack_into("<H", data, at + 2 * n, value)
    key = name.ljust(11).encode("ascii")
    first = None
    for i in range(roots):                              # (to the root's end marker)
        at = root_at + i * 32
        if data[at] == 0:
            break
        if data[at:at + 11] == key and data[at + 11] & 0x10:
            first = struct.unpack_from("<H", data, at + 26)[0]
            break
    if not first:
        raise DistError(f"the VHD: no folder {name}")
    if not 2 <= first < count:
        raise DistError(f"the VHD: {name}'s chain is broken")
    chain = [first]
    while entry(chain[-1]) < 0xFFF8:
        chain.append(entry(chain[-1]))
        if not 2 <= chain[-1] < count or chain[-1] in chain[:-1]:
            raise DistError(f"the VHD: {name}'s chain is broken")
    free = (n for n in range(2, count) if entry(n) == 0)
    for _ in range(clusters - len(chain)):
        n = next(free, None)
        if n is None:
            raise DistError("the VHD: no room")
        at = data_at + (n - 2) * size
        data[at:at + size] = bytes(size)
        set_entry(chain[-1], n)
        set_entry(n, 0xFFFF)
        chain.append(n)
    return bytes(data)


def ldhdd_vhd(ldhdd, system, when):
    """make_vhd for gather_x1: ldhdd.py new (VHD_SIZE, LSX-Dodgers from
    system), then add: the system disk's root files (LSX-Dodgers' commands)
    at the root and the SLANGIDE folder, their times when."""
    import os
    import tempfile
    import d88

    def make(folder):
        with tempfile.TemporaryDirectory(prefix="slangide-vhd-") as work:
            work = Path(work)
            (work / "ldsys.d88").write_bytes(system)
            disk = d88.Disk(system)
            places = {"SLANGIDE": folder,
                      "root": {name: disk.read_file(None, name)
                               for name, attr, _ in disk.listing() if not attr & 0x10}}
            for place, contents in places.items():
                (work / place).mkdir()
                for name, data in sorted(contents.items()):
                    (work / place / name).write_bytes(data)
                    os.utime(work / place / name, (when, when))
            vhd = work / "SLANGIDE.VHD"
            roots = [str(work / "root" / name) for name in sorted(places["root"])]
            for args in (["new", str(vhd), "--size", VHD_SIZE, "--ldsys", str(work / "ldsys.d88")],
                         ["add", "--no-backup", str(vhd), *roots, str(work / "SLANGIDE")]):
                done = subprocess.run([sys.executable, str(ldhdd), *args], capture_output=True, text=True)
                if done.returncode:
                    raise DistError(f"ldhdd.py {args[0]}: {(done.stderr or done.stdout).strip()}")
            return grow_folder(vhd.read_bytes(), "SLANGIDE", VHD_FOLDER_CLUSTERS)
    return make


def write_zip(path, folder, files, when):
    stamp = time.gmtime(max(when, 315532800))[:6]          # zip times start at 1980
    with zipfile.ZipFile(path, "w") as package:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{folder}/{name}", stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, files[name], compresslevel=9)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def make(root, output, nex, when, suffix="", x1=None, msx=None):
    """Gather, check and write; returns the zip path. x1 and msx: None for
    the Next package, else gather_x1's arguments after root and ver (the X1
    package), or gather_msx's com and dat (the MSX package)."""
    ver = version(root)
    if x1 is not None:
        files = gather_x1(root, ver=ver, when=when, **x1)
        folder = f"SLANGIDE-X1-{ver}{suffix}"
    elif msx is not None:
        files = gather_msx(root, ver=ver, **msx)
        folder = f"SLANGIDE-MSX-{ver}{suffix}"
    else:
        files = gather(root, nex, ver)
        folder = f"SLANGIDE-{ver}{suffix}"
    output.mkdir(parents=True, exist_ok=True)
    package = output / f"{folder}.zip"
    write_zip(package, folder, files, when)
    lines = [f"{sha256(package.read_bytes())}  {package.name}"]
    lines += [f"{sha256(files[name])}  {folder}/{name}" for name in sorted(files)]
    (output / f"{folder}.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return package


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(ROOT / "build/dist"))
    parser.add_argument("--runtime", type=Path,
                        help="default: $SLANG_RUNTIME, else $SLANG_HOME/runtime")
    parser.add_argument("--assembler")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--host", choices=("zxn", "x1", "msx"), default="zxn",
                        help="zxn: SLANGIDE-<version>.zip; x1: SLANGIDE-X1-<version>.zip; "
                             "msx: SLANGIDE-MSX-<version>.zip")
    parser.add_argument("--include", type=Path, help="x1: SLANG's include/ (as tools/build.py)")
    parser.add_argument("--ldsys", type=Path, help="x1: ldsys_164.zip or its ldsys.d88 (LSX-Dodgers 1.64)")
    parser.add_argument("--ldhdd", type=Path, help="x1: LD-hdd's ldhdd.py (makes the VHD)")
    args = parser.parse_args(argv)
    output = Path(args.output).resolve()
    runtime = (args.runtime or libpack.runtime_dir()).resolve()
    try:
        suffix = ""
        if args.host == "x1":
            if not args.ldsys or not args.ldhdd or not args.ldhdd.is_file():
                raise DistError("--host x1 needs --ldsys (ldsys_164.zip) and --ldhdd (ldhdd.py)")
            system = ldsys(args.ldsys)
        if dirty(ROOT):
            if not args.allow_dirty:
                raise DistError("uncommitted changes (commit them, or --allow-dirty)")
            suffix = "-dirty"
        built = output / {"zxn": "build", "x1": "build-x1", "msx": "build-msx"}[args.host]
        build = [sys.executable, "-B", str(ROOT / "tools/build.py"), "--host", args.host,
                 "--output", str(built), "--runtime", str(runtime)]
        if args.assembler:
            build += ["--assembler", args.assembler]
        if args.include:
            build += ["--include", str(args.include)]
        subprocess.run(build, check=True)
        when = commit_time(ROOT)
        if args.host == "zxn":
            nex = (built / "sd/SLANGIDE/SLANGIDE.NEX").read_bytes()
            package = make(ROOT, output, nex, when, suffix)
        elif args.host == "msx":
            msx = {"com": (built / "SLANG.COM").read_bytes(), "dat": (built / "SLANG.DAT").read_bytes()}
            package = make(ROOT, output, None, when, suffix, msx=msx)
        else:
            sys.path.insert(0, str(ROOT / "tools"))
            import build as build_tool
            x1 = {"com": (built / "SLANGIDE.COM").read_bytes(), "dat": (built / "SLANGIDE.DAT").read_bytes(),
                  "include": build_tool.x1_include(runtime, args.include), "system": system,
                  "make_vhd": ldhdd_vhd(args.ldhdd.resolve(), system, when)}
            package = make(ROOT, output, None, when, suffix, x1=x1)
    except DistError as error:
        sys.exit(f"dist: {error}")
    print(f"Wrote {package}")


if __name__ == "__main__":
    main()
