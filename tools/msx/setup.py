#!/usr/bin/env python3
"""Fetch what the MSX tests run on: a C-BIOS MSX2+/turbo R with Nextor for
openMSX, and Nextor's DOS files. Nothing from a real machine's ROM.

Usage: python3 tools/msx/setup.py [--dir DIR]

The files go to DIR (default $SLANGIDE_MSX_HOME, else ~/.cache/slangide/msx),
outside the repository; they are never committed or shipped. Each download is
checked against the SHA-256 below before anything is unpacked, and only the
files named here are taken out of the archives. docs/msx-emulator.md has what
each one is and its licence. Standard library only.

DIR afterwards:
  home/share/machines/   the C-BIOS machines and their ROMs (openMSX's user
                         share folder: OPENMSX_HOME=DIR/home finds them)
  home/share/systemroms/ the free Kanji ROM image the JP machines use
  dos/                   NEXTOR.SYS and COMMAND2.COM for the boot disk
  licenses/              the licence texts that come with them
  READY                  written last; the tests look for it
"""

import argparse
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import urllib.request
import zipfile

VERSION = "1"       # bump when the downloads change; READY holds it
CBIOS_NEXTOR = ("https://github.com/Hesoten/cbios-nextor_FDD-and-turboR/releases/download/"
                "v1.0.1/cbios-nextor-fdd-openMSX.zip",
                "7cad1859f00c9e1f3dfefbeac34442b1e5e264088d063f77e5fac2a4fc6be472")
NEXTOR_SYS = ("https://github.com/Konamiman/Nextor/releases/download/v2.1.3/NEXTOR.SYS",
              "3db8c8094bd5d3df4197b2f6606d4e28fb5a2462086f72ce8b6664d12a94bde7")
# COMMAND2.COM is not released on its own: it is in Nextor 2.1.0's tools.zip.
NEXTOR_TOOLS = ("https://github.com/Konamiman/Nextor/releases/download/v2.1.0/tools.zip",
                "5792ff3fe7ab684b8afd405cdd898e25f6efdb84ca1f2cb9ac1428cc848d924e")
COMMAND2_SHA256 = "1bb7860631cd6257fefdbd996640bd345d7eab931758e7dc2725cdb02072067c"
LICENSES = ("LICENSE-Nextor.md", "LICENSE-KANJI.txt", "LICENSE-TC8566AF.txt", "cbios.txt")


def default_dir():
    return Path(os.environ.get("SLANGIDE_MSX_HOME") or Path.home() / ".cache/slangide/msx")


def fetch(url, sha256):
    """The bytes at url, refused unless they are the ones pinned here."""
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    got = hashlib.sha256(data).hexdigest()
    if got != sha256:
        raise SystemExit(f"{url}: SHA-256 {got}, expected {sha256}")
    return data


def unpack_cbios(data, home, licenses):
    """share/machines/*, share/systemroms/KANJI.rom and the licences: flat
    names only, nothing else from the archive."""
    count = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            path = PurePosixPath(info.filename)
            if info.is_dir() or ".." in path.parts or path.is_absolute():
                continue
            if len(path.parts) == 3 and path.parts[:2] == ("share", "machines") \
                    and path.suffix.lower() in (".xml", ".rom"):
                target = home / "share/machines" / path.name
            elif path.parts == ("share", "systemroms", "KANJI.rom"):
                target = home / "share/systemroms" / path.name
            elif len(path.parts) == 1 and path.name in LICENSES:
                target = licenses / path.name
            else:
                continue
            target.write_bytes(archive.read(info))
            count += 1
    return count


def setup(target):
    work = target.with_name(target.name + ".new")
    if work.exists():
        shutil.rmtree(work)
    home, dos, licenses = work / "home", work / "dos", work / "licenses"
    for folder in (home / "share/machines", home / "share/systemroms", dos, licenses):
        folder.mkdir(parents=True)
    if unpack_cbios(fetch(*CBIOS_NEXTOR), home, licenses) < 3:
        raise SystemExit("cbios-nextor: the archive did not have the expected files")
    (dos / "NEXTOR.SYS").write_bytes(fetch(*NEXTOR_SYS))
    with zipfile.ZipFile(io.BytesIO(fetch(*NEXTOR_TOOLS))) as archive:
        command2 = archive.read("COMMAND2.COM")
    if hashlib.sha256(command2).hexdigest() != COMMAND2_SHA256:
        raise SystemExit("COMMAND2.COM in Nextor's tools.zip is not the expected one")
    (dos / "COMMAND2.COM").write_bytes(command2)
    (work / "READY").write_text(VERSION + "\n")
    if target.exists():
        shutil.rmtree(target)
    work.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, default=None, help="where to put the files")
    args = parser.parse_args()
    target = (args.dir or default_dir()).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    setup(target)
    print(f"MSX test files ready in {target}")
    if not shutil.which("openmsx") and not os.environ.get("OPENMSX"):
        print("openMSX is not on PATH: install it (Ubuntu: sudo apt install openmsx) "
              "or set OPENMSX to its path", file=sys.stderr)


if __name__ == "__main__":
    main()
