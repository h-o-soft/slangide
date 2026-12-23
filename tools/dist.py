#!/usr/bin/env python3
"""Make the release package SLANGIDE-<version>.zip. Standard library only.

Usage: python3 tools/dist.py [--output DIR] [--runtime DIR] [--assembler PATH] [--allow-dirty]
       python3 tools/dist.py --host x1 --ldsys ldsys_164.zip --ldhdd ldhdd.py [--include DIR] ...
       python3 tools/dist.py --host msx ...      (SLANGIDE-MSX-<version>.zip)
       python3 tools/dist.py --host mz2500 --slash DIR --mzd88 PATH ...   (SLANGIDE-MZ2500-<version>.zip)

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
import os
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
# SLANG.D88 (docs/x1cli.md, "配布"): the same system files, and in \SLANGIDE the command-line
# compiler (SLANG.COM, SLANG.DAT), the .LIB files and the samples but these (the three largest:
# manual-x1 names them), so that X1_CLI_D88_ROOM is left for what a compile writes there
X1_CLI_D88_LEFT_OUT = ("CHIPTEST.SL", "TILETEST.SL", "TILSPR.SL")
X1_CLI_D88_ROOM = 32 * 1024    # free on SLANG.D88 at least (NAME.COM, NAME.MAP)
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


def gather_x1(root, com, dat, cli, include, ver, system, make_vhd, when):
    """{path in the package: bytes} of the X1 package: the documents, the
    SLANGIDE folder (COM, DAT, the command-line compiler: cli = {"com":
    SLANG.COM, "dat": SLANG.DAT}, the .LIB files the DAT was built from, the
    samples and X1_SAMPLE_DATA), the Next manual (the X1 one sends readers there), SLANGIDE.D88
    (system: ldsys.d88 with only X1_D88_SYSTEM in its root, and the folder
    without the command-line compiler, X1_D88_SAMPLES only), SLANG.D88 (the
    same system, the folder without the IDE, all samples but
    X1_CLI_D88_LEFT_OUT) and SLANGIDE.VHD (make_vhd(the folder's files) ->
    bytes). Raises DistError."""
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

    for name, data in (("SLANGIDE.DAT", dat), ("SLANG.DAT", cli["dat"])):
        if data[4:12] != ver.encode()[:8].ljust(8, b"\0"):
            raise DistError(f"{name} is not of version {ver}")
    ide = {"SLANGIDE.COM": com, "SLANGIDE.DAT": dat}
    command = {"SLANG.COM": cli["com"], "SLANG.DAT": cli["dat"]}
    folder = dict(ide, **command)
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
    for what, names in (("X1_D88_SAMPLES", X1_D88_SAMPLES), ("X1_CLI_D88_LEFT_OUT", X1_CLI_D88_LEFT_OUT)):
        missing = [name for name in names if name not in folder]
        if missing:
            raise DistError(f"{what}: not in samples-x1/: {', '.join(missing)}")
    files.update({f"SLANGIDE/{name}": data for name, data in folder.items()})
    check_notices(root, "dist/x1/notices.txt", files, ("README.md", "THIRD_PARTY_NOTICES.md"))
    files.update(manual_files(root, [readme]))

    try:
        disk = d88.Disk(system)
        root = [name for name, attr, _ in disk.listing() if not attr & 0x10]
        missing = [name for name in X1_D88_SYSTEM if name not in root]
        if missing:
            raise DistError(f"the system disk: no {', '.join(missing)}")
        slim = d88.remove(system, [name for name in root if name not in X1_D88_SYSTEM])
    except d88.D88Error as error:
        raise DistError(f"the system disk: {error}") from None
    for image, keep in (("SLANGIDE.D88", lambda name: name not in command and (
                            not name.endswith(".SL") or name in X1_D88_SAMPLES)),
                        ("SLANG.D88", lambda name: name not in ide and name not in X1_CLI_D88_LEFT_OUT)):
        on_disk = [(name, data) for name, data in folder.items() if keep(name)]
        try:
            files[image] = d88.add(slim, "SLANGIDE", on_disk, when, X1_D88_FOLDER_ENTRIES)
        except d88.D88Error as error:
            raise DistError(f"{image}: {error}") from None
    free = len(d88.Disk(files["SLANG.D88"]).free()) * d88.CLUSTER * d88.SECTOR
    if free < X1_CLI_D88_ROOM:
        raise DistError(f"SLANG.D88: {free} bytes free, less than X1_CLI_D88_ROOM ({X1_CLI_D88_ROOM})")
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


# ---- the MZ-2500 package (docs/development.md, "MZ-2500 用配布 ZIP") ----

# slc uses one file from slash (issaUt/slash-mz2500): src/sdk/native/MZ_GUARD.INC, the code
# that guards IOCS calls. It goes into slc and into the programs that use #MODULE
# (MODLOAD.ASM). Its SHA-256 below is the file of slash v0.31 (abb61f2); 98c6e8b, the
# checkout slc is built from, has the same file. slash's LICENSE is dist/LICENSE-slash.txt
# (tests/test_dist.py checks it against $SLASH_HOME/LICENSE).
SLASH_MZ_GUARD_SHA256 = "9990c1374908d1b904f0eb9ead7c708113e9e489b3451f0038c6b90367503db7"
MZ_SLC_SIZE = 49152           # the slash4000 image tools/build_mz2500.py writes
MZ_LICENSES = {"LICENSE.txt": "LICENSE", "LICENSE-SLANG.txt": "dist/LICENSE-SLANG.txt",
               "LICENSE-APACHE-2.0.txt": "dist/LICENSE-APACHE-2.0.txt",
               "LICENSE-slash.txt": "dist/LICENSE-slash.txt"}
# the libraries' sources and licences (the samples' #INCLUDEs carry their code into the OBJ)
MZ_SAMPLE_DATA = ("NOTICE.TXT",)
# a name mzd88 takes (16 bytes at most), in capitals as the samples are; slc is the only
# lower-case name on the disk
MZ_NAME = re.compile(r"(?=.{1,16}$)[A-Z0-9_-]+(\.[A-Z0-9_-]+)?")
# The D88 (2DD, a slash data disk) is made by mzd88 of issaUt/mz2500-tools (be756e3 or later:
# --date gives every entry the same time, so the same files give the same bytes)
MZ_D88 = "SLANG.D88"
MZ_D88_TITLE = "SLANG"


def gather_mz2500(root, slc, ver, make_d88):
    """{path in the package: bytes} of the MZ-2500 package: the documents
    (README.md is manual-mz2500/README.md, SAMPLES.md samples-mz2500/README.md),
    the licences, the SLANGIDE folder (slc, the samples, what they #INCLUDE,
    MZ_SAMPLE_DATA), MZ_D88 (make_d88(the folder) -> bytes) and the Next
    manual (the MZ-2500 one sends readers there for the language). slc has
    no version of its own: the package's name and CHANGES.md carry it.
    Raises DistError."""
    files = {}
    readme = read_text(root / "manual-mz2500/README.md")
    no_repository_links("manual-mz2500/README.md", readme)
    files["README.md"] = readme.encode("utf-8")
    samples_readme = read_text(root / "samples-mz2500/README.md")
    no_repository_links("samples-mz2500/README.md", samples_readme)
    files["SAMPLES.md"] = samples_readme.encode("utf-8")
    changes = read_text(root / "dist/CHANGES.md")
    if not re.search(rf"^## {re.escape(ver)}$", changes, re.M):
        raise DistError(f"dist/CHANGES.md: no section ## {ver}")
    files["CHANGES.md"] = changes.encode("utf-8")
    files["THIRD_PARTY_NOTICES.md"] = read_text(root / "dist/mz2500/THIRD_PARTY_NOTICES.md").encode("utf-8")
    for name, source in MZ_LICENSES.items():
        if not (root / source).is_file():
            raise DistError(f"missing: {root / source}")
        files[name] = (root / source).read_bytes()

    if len(slc) != MZ_SLC_SIZE or slc[:1] != b"\xC3":
        raise DistError(f"slc: not a slash4000 slc ({MZ_SLC_SIZE} bytes from a JP)")
    folder = {"slc": slc}
    samples = root / "samples-mz2500"
    programs = sorted(samples.glob("*.SL"))
    if not programs:
        raise DistError("samples-mz2500/: no .SL")
    wanted = {path.name: path.name for path in programs}
    for path in programs:
        for name in INCLUDE_LINE.findall(path.read_text(encoding="ascii", errors="replace")):
            wanted.setdefault(name.strip('"'), f"{path.name}'s #INCLUDE")
    for path in sorted(samples.glob("*.LIB")):
        for name in INCLUDE_LINE.findall(path.read_text(encoding="ascii", errors="replace")):
            wanted.setdefault(name.strip('"'), f"{path.name}'s #INCLUDE")
    for name in MZ_SAMPLE_DATA:
        wanted.setdefault(name, "the libraries' notice")
    for name, why in sorted(wanted.items()):
        if not (samples / name).is_file():
            raise DistError(f"samples-mz2500/{name}: missing ({why})")
    for path in sorted(samples.iterdir()):
        if path.name == "README.md":
            continue
        if path.name not in wanted:
            raise DistError(f"samples-mz2500/{path.name}: not a sample, nor read by one")
        if not MZ_NAME.fullmatch(path.name):
            raise DistError(f"samples-mz2500/{path.name}: not a name for the MZ-2500 disk (16 bytes, capitals)")
        folder[path.name] = path.read_bytes()
    files.update({f"SLANGIDE/{name}": data for name, data in folder.items()})
    check_notices(root, "dist/mz2500/notices.txt", files, ("README.md", "THIRD_PARTY_NOTICES.md"))
    files.update(manual_files(root, [readme]))
    files[MZ_D88] = make_d88(folder)
    return files


def mz_date(when):
    """when (seconds since 1970) as mzd88's --date: the time in Japan, to the minute."""
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(when + 9 * 3600))


def mzd88_d88(mzd88, when):
    """make_d88 for gather_mz2500: mzd88 -blank, then -add slc (OBJ, load
    and run at 4000H) and the rest (BSD) in the order of their names, each
    under its own name and dated when (mz_date)."""
    import tempfile

    mzd88 = Path(mzd88).resolve()

    def run(*args):
        done = subprocess.run([str(mzd88), *args], capture_output=True, text=True)
        if done.returncode:
            raise DistError(f"mzd88 {args[0]}: {(done.stderr or done.stdout).strip()}")
        return done.stdout

    def make(folder):
        date = mz_date(when)
        with tempfile.TemporaryDirectory(prefix="slangide-d88-") as work:
            work = Path(work)
            image = work / MZ_D88
            run("-blank", str(image), "--title", MZ_D88_TITLE)
            for name in ["slc"] + sorted(n for n in folder if n != "slc"):
                (work / name).write_bytes(folder[name])
                mode = (["--mode", "obj", "--load-addr", "0x4000", "--exec-addr", "0x4000"]
                        if name == "slc" else ["--mode", "bsd"])
                run("-add", str(image), str(work / name), "--name", name, *mode, "--date", date)
            listing = run("-list", str(image))
            missing = [name for name in folder if not re.search(rf"\s{re.escape(name)}\s", listing)]
            if missing:
                raise DistError(f"{MZ_D88}: mzd88 did not list {', '.join(missing)}")
            return image.read_bytes()
    return make


def check_mzd88(mzd88):
    """mzd88 is there and takes --date (mz2500-tools be756e3 or later)."""
    if not mzd88 or not Path(mzd88).is_file():
        raise DistError("--host mz2500 needs --mzd88 (mzd88 of issaUt/mz2500-tools, be756e3 or later)")
    # (as a path: a bare name would be looked for on PATH, not here)
    done = subprocess.run([str(Path(mzd88).resolve())], capture_output=True, text=True)
    if "--date" not in done.stdout + done.stderr:
        raise DistError(f"--mzd88 {mzd88}: takes no --date (mz2500-tools be756e3 or later)")


def check_slash(slash, root):
    """slash (a tree of issaUt/slash-mz2500) has the MZ_GUARD.INC of v0.31
    and the LICENSE of dist/LICENSE-slash.txt."""
    if not slash:
        raise DistError("--host mz2500 needs --slash or SLASH_HOME (slash v0.31, or 98c6e8b)")
    guard = Path(slash) / "src/sdk/native/MZ_GUARD.INC"
    if not guard.is_file() or sha256(guard.read_bytes()) != SLASH_MZ_GUARD_SHA256:
        raise DistError(f"{guard}: not slash v0.31's MZ_GUARD.INC (its SHA-256)")
    license = Path(slash) / "LICENSE"
    if not license.is_file() or license.read_bytes() != (root / "dist/LICENSE-slash.txt").read_bytes():
        raise DistError(f"{license}: not dist/LICENSE-slash.txt")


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


def make(root, output, nex, when, suffix="", x1=None, msx=None, mz2500=None):
    """Gather, check and write; returns the zip path. x1, msx and mz2500:
    None for the Next package, else gather_x1's arguments after root and ver
    (the X1 package), gather_msx's com and dat (the MSX package), or
    gather_mz2500's slc and make_d88 (the MZ-2500 package)."""
    ver = version(root)
    if x1 is not None:
        files = gather_x1(root, ver=ver, when=when, **x1)
        folder = f"SLANGIDE-X1-{ver}{suffix}"
    elif msx is not None:
        files = gather_msx(root, ver=ver, **msx)
        folder = f"SLANGIDE-MSX-{ver}{suffix}"
    elif mz2500 is not None:
        files = gather_mz2500(root, ver=ver, **mz2500)
        folder = f"SLANGIDE-MZ2500-{ver}{suffix}"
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
    parser.add_argument("--host", choices=("zxn", "x1", "msx", "mz2500"), default="zxn",
                        help="zxn: SLANGIDE-<version>.zip; x1: SLANGIDE-X1-<version>.zip; "
                             "msx: SLANGIDE-MSX-<version>.zip; mz2500: SLANGIDE-MZ2500-<version>.zip")
    parser.add_argument("--include", type=Path, help="x1: SLANG's include/ (as tools/build.py)")
    parser.add_argument("--ldsys", type=Path, help="x1: ldsys_164.zip or its ldsys.d88 (LSX-Dodgers 1.64)")
    parser.add_argument("--ldhdd", type=Path, help="x1: LD-hdd's ldhdd.py (makes the VHD)")
    parser.add_argument("--slash", type=Path, default=os.environ.get("SLASH_HOME"),
                        help="mz2500: slash's tree (v0.31 or 98c6e8b); default $SLASH_HOME")
    parser.add_argument("--mzd88", type=Path, help="mz2500: mzd88 of mz2500-tools be756e3 or later (makes the D88)")
    args = parser.parse_args(argv)
    output = Path(args.output).resolve()
    runtime = (args.runtime or libpack.runtime_dir()).resolve()
    try:
        suffix = ""
        if args.host == "x1":
            if not args.ldsys or not args.ldhdd or not args.ldhdd.is_file():
                raise DistError("--host x1 needs --ldsys (ldsys_164.zip) and --ldhdd (ldhdd.py)")
            system = ldsys(args.ldsys)
        if args.host == "mz2500":
            # (from here on, as absolute paths: the build runs in ROOT, not in the caller's folder)
            args.slash = Path(args.slash).resolve() if args.slash else None
            args.mzd88 = Path(args.mzd88).resolve() if args.mzd88 else None
            check_slash(args.slash, ROOT)
            check_mzd88(args.mzd88)
        if dirty(ROOT):
            if not args.allow_dirty:
                raise DistError("uncommitted changes (commit them, or --allow-dirty)")
            suffix = "-dirty"
        built = output / {"zxn": "build", "x1": "build-x1", "msx": "build-msx", "mz2500": "build-mz2500"}[args.host]
        hosts = [(args.host, built)] + ([("x1cli", output / "build-x1cli")] if args.host == "x1" else [])
        if args.host == "mz2500":
            build = [sys.executable, "-B", str(ROOT / "tools/build_mz2500.py"), "--output", str(built),
                     "--slash", str(args.slash), "--runtime", str(runtime)]
            if args.assembler:
                build += ["--assembler", args.assembler]
            subprocess.run(build, check=True, cwd=ROOT)
            hosts = []
        for host, into in hosts:
            build = [sys.executable, "-B", str(ROOT / "tools/build.py"), "--host", host,
                     "--output", str(into), "--runtime", str(runtime)]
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
        elif args.host == "mz2500":
            mz2500 = {"slc": (built / "slc").read_bytes(), "make_d88": mzd88_d88(args.mzd88, when)}
            package = make(ROOT, output, None, when, suffix, mz2500=mz2500)
        else:
            sys.path.insert(0, str(ROOT / "tools"))
            import build as build_tool
            cli = output / "build-x1cli"
            x1 = {"com": (built / "SLANGIDE.COM").read_bytes(), "dat": (built / "SLANGIDE.DAT").read_bytes(),
                  "cli": {"com": (cli / "SLANG.COM").read_bytes(), "dat": (cli / "SLANG.DAT").read_bytes()},
                  "include": build_tool.x1_include(runtime, args.include), "system": system,
                  "make_vhd": ldhdd_vhd(args.ldhdd.resolve(), system, when)}
            package = make(ROOT, output, None, when, suffix, x1=x1)
    except DistError as error:
        sys.exit(f"dist: {error}")
    print(f"Wrote {package}")


if __name__ == "__main__":
    main()
